#!/usr/bin/env python3
"""Summarise test results from JUnit XML (Surefire, Failsafe, Gradle, pytest,
jest-junit, Vitest junit reporter, Playwright) and .NET TRX files.

  test_report.py --files "**/target/surefire-reports/*.xml" --name "Unit tests"

Writes a Markdown table and the list of failed tests to GITHUB_STEP_SUMMARY and
`total/passed/failed/skipped` to GITHUB_OUTPUT. Never fails the build by itself:
the test runner's own exit code is the source of truth. Use --require to fail
when no report is found (e.g. tests are mandatory but did not run).
"""
from __future__ import annotations

import argparse
import glob
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from safe_xml import parse_root


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_junit(root: ET.Element) -> tuple[int, int, int, list[str]]:
    total = failed = skipped = 0
    failures: list[str] = []
    for case in root.iter():
        if _local(case.tag) != "testcase":
            continue
        total += 1
        children = {_local(c.tag) for c in case}
        if children & {"failure", "error"}:
            failed += 1
            failures.append(f"{case.get('classname', '')}.{case.get('name', '')}".strip("."))
        elif "skipped" in children:
            skipped += 1
    return total, failed, skipped, failures


def parse_trx(root: ET.Element) -> tuple[int, int, int, list[str]]:
    total = failed = skipped = 0
    failures: list[str] = []
    for node in root.iter():
        if _local(node.tag) != "UnitTestResult":
            continue
        total += 1
        outcome = node.get("outcome", "")
        if outcome == "Failed":
            failed += 1
            failures.append(node.get("testName", "?"))
        elif outcome in ("NotExecuted", "Inconclusive", "Skipped"):
            skipped += 1
    return total, failed, skipped, failures


def parse(path: Path) -> tuple[int, int, int, list[str]]:
    root = parse_root(path)
    if _local(root.tag) == "TestRun":
        return parse_trx(root)
    return parse_junit(root)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--files", required=True, help="newline/comma separated globs")
    ap.add_argument("--name", default="Tests")
    ap.add_argument("--base", default=os.environ.get("GITHUB_WORKSPACE", "."))
    ap.add_argument("--require", action="store_true")
    args = ap.parse_args(argv)

    files: list[Path] = []
    for pattern in [p.strip() for chunk in args.files.splitlines() for p in chunk.split(",") if p.strip()]:
        for m in sorted(glob.glob(str(Path(args.base) / pattern), recursive=True)):
            p = Path(m)
            if p.is_file() and p not in files and "node_modules" not in p.parts:
                files.append(p)

    if not files:
        msg = f"No test reports found for {args.name}"
        print(f"::{'error' if args.require else 'notice'}::{msg}")
        return 1 if args.require else 0

    total = failed = skipped = 0
    failures: list[str] = []
    for f in files:
        try:
            t, fl, s, names = parse(f)
        except ET.ParseError as exc:
            print(f"::warning::Could not parse {f}: {exc}")
            continue
        total, failed, skipped = total + t, failed + fl, skipped + s
        failures += names
    passed = total - failed - skipped
    icon = "❌" if failed else "✅"
    md = [f"### {icon} {args.name}", "", "| Total | Passed | Failed | Skipped | Reports |", "|---:|---:|---:|---:|---:|",
          f"| {total} | {passed} | {failed} | {skipped} | {len(files)} |", ""]
    if failures:
        md += ["**Failed tests**", ""] + [f"- `{n}`" for n in failures[:50]] + [""]
    text = "\n".join(md) + "\n"
    print(text)
    for env, content in (("GITHUB_STEP_SUMMARY", text),
                         ("GITHUB_OUTPUT", f"total={total}\npassed={passed}\nfailed={failed}\nskipped={skipped}\n")):
        if os.environ.get(env):
            with open(os.environ[env], "a", encoding="utf-8") as fh:
                fh.write(content)
    return 0


if __name__ == "__main__":
    sys.exit(main())
