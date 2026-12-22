#!/usr/bin/env python3
"""Validate reusable-workflow inputs before any build work starts.

Checks are read from the PLATFORM_CHECKS environment variable (never from the
command line) so that consumer-supplied values never pass through a shell.
One check per line, fields separated by '|':

    choice|<name>|<value>|<allowed,comma,separated>
    path|<name>|<value>[|file|dir|any]        relative, inside workspace, must exist
    optional-path|<name>|<value>[|file|dir]   same, but empty is allowed
    number|<name>|<value>|<min>|<max>
    version|<name>|<value>                    e.g. 21, 3.12, 8.0.x, 22, lts/*
    pattern|<name>|<value>|<python regex>
    nonempty|<name>|<value>

Exit code 1 with GitHub '::error::' annotations when any check fails.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

VERSION_RE = re.compile(r"^(lts/\*|lts/[a-z]+|latest|[0-9]+(\.[0-9x*]+){0,3}(-[A-Za-z0-9.]+)?)$")


def _inside(base: Path, candidate: Path) -> bool:
    try:
        candidate.resolve().relative_to(base.resolve())
        return True
    except ValueError:
        return False


def check_line(line: str, workspace: Path) -> list[str]:
    parts = line.split("|")
    kind = parts[0].strip()
    if len(parts) < 3:
        return [f"Malformed check line: {line!r}"]
    name, value = parts[1].strip(), parts[2].strip()
    errors: list[str] = []

    if kind == "choice":
        allowed = [a.strip() for a in parts[3].split(",")] if len(parts) > 3 else []
        if value not in allowed:
            errors.append(f"Input '{name}' is '{value}'. Allowed values: {', '.join(allowed)}.")
    elif kind in ("path", "optional-path"):
        if not value:
            if kind == "path":
                errors.append(f"Input '{name}' must not be empty.")
            return errors
        expect = parts[3].strip() if len(parts) > 3 and parts[3].strip() else "any"
        p = Path(value)
        if p.is_absolute():
            errors.append(f"Input '{name}' must be a path relative to the repository root, got '{value}'.")
        elif not _inside(workspace, workspace / p):
            errors.append(f"Input '{name}' ('{value}') points outside the repository.")
        else:
            full = workspace / p
            if expect == "dir" and not full.is_dir():
                errors.append(f"Input '{name}': directory '{value}' does not exist.")
            elif expect == "file" and not full.is_file():
                errors.append(f"Input '{name}': file '{value}' does not exist.")
            elif expect == "any" and not full.exists():
                errors.append(f"Input '{name}': path '{value}' does not exist.")
    elif kind == "number":
        lo = float(parts[3]) if len(parts) > 3 and parts[3] else float("-inf")
        hi = float(parts[4]) if len(parts) > 4 and parts[4] else float("inf")
        try:
            num = float(value)
        except ValueError:
            errors.append(f"Input '{name}' must be a number, got '{value}'.")
        else:
            if not lo <= num <= hi:
                errors.append(f"Input '{name}' must be between {lo:g} and {hi:g}, got {num:g}.")
    elif kind == "version":
        if not VERSION_RE.match(value):
            errors.append(f"Input '{name}' ('{value}') is not a valid version string (examples: 21, 3.12, 8.0.x, lts/*).")
    elif kind == "pattern":
        regex = "|".join(parts[3:])
        if not re.fullmatch(regex, value):
            errors.append(f"Input '{name}' ('{value}') does not match the required format {regex}.")
    elif kind == "nonempty":
        if not value:
            errors.append(f"Input '{name}' must not be empty.")
    else:
        errors.append(f"Unknown check type '{kind}' in line {line!r}.")
    return errors


def main() -> int:
    checks = os.environ.get("PLATFORM_CHECKS", "")
    workspace = Path(os.environ.get("GITHUB_WORKSPACE", os.getcwd()))
    all_errors: list[str] = []
    count = 0
    for raw in checks.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        count += 1
        all_errors.extend(check_line(line, workspace))
    for err in all_errors:
        print(f"::error title=Invalid workflow input::{err}")
    if all_errors:
        print(f"{len(all_errors)} input validation error(s).", file=sys.stderr)
        return 1
    print(f"All {count} input checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
