#!/usr/bin/env python3
"""Language-agnostic line-coverage gate.

Reads one or more coverage reports, merges them, prints the total line coverage
and enforces a minimum threshold.

Supported formats (auto-detected):
  * JaCoCo XML      (Java: Maven / Gradle)
  * Cobertura XML   (Python coverage.py / pytest-cov, .NET Coverlet, Jest/Vitest 'cobertura' reporter)
  * LCOV            (Jest / Vitest / Karma 'lcov' reporter)

Usage:
  coverage_check.py --files "<glob>[\n<glob>...]" --threshold 80 --mode blocking

Environment (optional): GITHUB_OUTPUT, GITHUB_STEP_SUMMARY, GITHUB_WORKSPACE.
"""
from __future__ import annotations

import argparse
import glob
import os
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from safe_xml import parse_root


@dataclass
class Coverage:
    covered: int = 0
    total: int = 0

    def add(self, other: "Coverage") -> None:
        self.covered += other.covered
        self.total += other.total

    @property
    def percent(self) -> float:
        return 100.0 if self.total == 0 else round(100.0 * self.covered / self.total, 2)


def detect_format(path: Path) -> str:
    head = path.read_text(encoding="utf-8", errors="replace")[:4096]
    if head.lstrip().startswith(("TN:", "SF:")) or "\nSF:" in head:
        return "lcov"
    if "<report" in head:
        return "jacoco"
    if "<coverage" in head:
        return "cobertura"
    raise ValueError(f"Cannot detect coverage format of {path}")


def parse_jacoco(path: Path) -> Coverage:
    root = parse_root(path)
    for counter in root.findall("counter"):  # report-level counters only
        if counter.get("type") == "LINE":
            missed, covered = int(counter.get("missed", 0)), int(counter.get("covered", 0))
            return Coverage(covered, missed + covered)
    return Coverage()


def parse_cobertura(path: Path) -> Coverage:
    root = parse_root(path)
    valid, covered = root.get("lines-valid"), root.get("lines-covered")
    if valid is not None and covered is not None:
        return Coverage(int(covered), int(valid))
    # Fallback: count <line> elements (some generators omit the totals).
    total = hit = 0
    for line in root.iter("line"):
        total += 1
        if int(line.get("hits", "0")) > 0:
            hit += 1
    return Coverage(hit, total)


def parse_lcov(path: Path) -> Coverage:
    cov = Coverage()
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("LF:"):
            cov.total += int(line[3:])
        elif line.startswith("LH:"):
            cov.covered += int(line[3:])
    return cov


PARSERS = {"jacoco": parse_jacoco, "cobertura": parse_cobertura, "lcov": parse_lcov}


def collect(patterns: list[str], base: Path) -> list[Path]:
    files: list[Path] = []
    for pattern in patterns:
        pattern = pattern.strip()
        if not pattern:
            continue
        for match in sorted(glob.glob(str(base / pattern), recursive=True)):
            p = Path(match)
            if p.is_file() and p not in files and "node_modules" not in p.parts:
                files.append(p)
    return files


def measure(files: list[Path], fmt: str = "auto") -> tuple[Coverage, list[tuple[Path, Coverage]]]:
    total = Coverage()
    per_file: list[tuple[Path, Coverage]] = []
    for f in files:
        kind = detect_format(f) if fmt == "auto" else fmt
        cov = PARSERS[kind](f)
        per_file.append((f, cov))
        total.add(cov)
    return total, per_file


def _append(env: str, text: str) -> None:
    target = os.environ.get(env)
    if target:
        with open(target, "a", encoding="utf-8") as fh:
            fh.write(text)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--files", required=True, help="newline or comma separated globs")
    ap.add_argument("--format", default="auto", choices=["auto", *PARSERS])
    ap.add_argument("--threshold", type=float, default=0.0)
    ap.add_argument("--mode", default="blocking", choices=["blocking", "warning"])
    ap.add_argument("--base", default=os.environ.get("GITHUB_WORKSPACE", "."))
    args = ap.parse_args(argv)

    patterns = [p for chunk in args.files.splitlines() for p in chunk.split(",")]
    files = collect(patterns, Path(args.base))

    if not files:
        msg = f"No coverage report matched: {', '.join(p.strip() for p in patterns if p.strip())}"
        if args.threshold > 0:
            print(f"::error title=Coverage report missing::{msg}. A coverage threshold of {args.threshold:g}% is configured, "
                  "so a report is mandatory. Make sure tests run with coverage enabled or set coverage-threshold to 0.")
            return 1
        print(f"::notice title=Coverage::{msg} (no threshold configured, skipping).")
        return 0

    try:
        total, per_file = measure(files, args.format)
    except (ValueError, ET.ParseError) as exc:
        print(f"::error title=Coverage report unreadable::{exc}")
        return 1

    pct = total.percent
    passed = args.threshold <= 0 or pct >= args.threshold
    status = "pass" if passed else ("below threshold (warning mode)" if args.mode == "warning" else "fail")

    lines = ["### Coverage", "", f"**Line coverage: {pct:.2f}%** ({total.covered}/{total.total} lines) — threshold {args.threshold:g}% — {status}", ""]
    if len(per_file) > 1:
        lines += ["| Report | Coverage |", "|---|---|"]
        for f, cov in per_file:
            try:
                rel = f.relative_to(args.base)
            except ValueError:
                rel = f
            lines.append(f"| `{rel}` | {cov.percent:.2f}% ({cov.covered}/{cov.total}) |")
        lines.append("")
    report = "\n".join(lines) + "\n"
    print(report)
    _append("GITHUB_STEP_SUMMARY", report)
    _append("GITHUB_OUTPUT", f"coverage={pct:.2f}\npassed={'true' if passed else 'false'}\n")

    if not passed:
        level = "warning" if args.mode == "warning" else "error"
        print(f"::{level} title=Coverage below threshold::Line coverage {pct:.2f}% is below the required {args.threshold:g}%.")
        return 0 if args.mode == "warning" else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
