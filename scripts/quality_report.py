#!/usr/bin/env python3
"""Summarise Java static-analysis reports (Checkstyle, SpotBugs, PMD).

  quality_report.py --base <dir> [--mode blocking|warning]

Finds every checkstyle-result.xml, spotbugsXml.xml / spotbugs*.xml and pmd.xml
below --base, prints counts per tool and writes them to GITHUB_STEP_SUMMARY.
The build tool enforces the gate; this script only reports.
"""
from __future__ import annotations

import argparse
import glob
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from safe_xml import parse_root

PATTERNS = {
    "Checkstyle": ["**/checkstyle-result.xml", "**/reports/checkstyle/*.xml"],
    "SpotBugs": ["**/spotbugsXml.xml", "**/reports/spotbugs/*.xml"],
    "PMD": ["**/target/pmd.xml", "**/reports/pmd/*.xml"],
}


def count(tool: str, path: Path) -> int:
    root = parse_root(path)
    if tool == "Checkstyle":
        return sum(1 for e in root.iter() if e.tag.endswith("error"))
    if tool == "SpotBugs":
        return sum(1 for e in root.iter() if e.tag.endswith("BugInstance"))
    return sum(1 for e in root.iter() if e.tag.endswith("violation"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=".")
    ap.add_argument("--mode", default="blocking")
    args = ap.parse_args(argv)
    rows = ["| Tool | Findings | Reports |", "|---|---:|---:|"]
    any_report = False
    for tool, patterns in PATTERNS.items():
        files = sorted({Path(m) for p in patterns for m in glob.glob(str(Path(args.base) / p), recursive=True)})
        files = [f for f in files if f.suffix == ".xml" and "node_modules" not in f.parts]
        if not files:
            rows.append(f"| {tool} | — | 0 |")
            continue
        any_report = True
        total = 0
        for f in files:
            try:
                total += count(tool, f)
            except ET.ParseError:
                print(f"::warning::Unreadable {tool} report {f}")
        rows.append(f"| {tool} | {total} | {len(files)} |")
    text = f"### Static analysis ({args.mode} mode)\n\n" + "\n".join(rows) + "\n\n"
    if not any_report:
        text += "_No static analysis reports were produced._\n"
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as fh:
            fh.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
