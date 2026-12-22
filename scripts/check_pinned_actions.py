#!/usr/bin/env python3
"""Fail if any third-party `uses:` reference is not pinned to a full commit SHA.

  check_pinned_actions.py [--allow-owner your-github-username] [paths...]

Rules
  * ./local/action and docker://image@sha256:... are allowed.
  * owner/repo[/path]@<40-hex-sha> is allowed (a trailing `# vX.Y.Z` comment is recommended).
  * References to owners passed with --allow-owner may use a tag (e.g. @v1):
    these are the platform's own actions/workflows, versioned by its release process.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

USES = re.compile(r"^\s*-?\s*uses:\s*['\"]?([^\s'\"#]+)")
SHA = re.compile(r"^[0-9a-f]{40}$")


def violations(path: Path, allowed: set[str]) -> list[str]:
    found = []
    for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        m = USES.match(line)
        if not m:
            continue
        ref = m.group(1)
        if ref.startswith("./") or ref.startswith("${{"):
            continue
        if ref.startswith("docker://"):
            if "@sha256:" not in ref:
                found.append(f"{path}:{no}: docker image not pinned by digest: {ref}")
            continue
        if "@" not in ref:
            found.append(f"{path}:{no}: missing @ref: {ref}")
            continue
        target, version = ref.rsplit("@", 1)
        owner = target.split("/", 1)[0].lower()
        if owner in allowed:
            continue
        if not SHA.match(version):
            found.append(f"{path}:{no}: not pinned to a commit SHA: {ref}")
    return found


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-owner", action="append", default=[])
    ap.add_argument("paths", nargs="*", default=[".github/workflows", "actions", "templates", "examples", "samples"])
    args = ap.parse_args(argv)
    allowed = {o.lower() for o in args.allow_owner}
    files: list[Path] = []
    for p in map(Path, args.paths):
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            files += [f for f in p.rglob("*") if f.suffix in (".yml", ".yaml") and "node_modules" not in f.parts]
    problems = [v for f in sorted(files) for v in violations(f, allowed)]
    for v in problems:
        print(f"::error::{v}")
    print(f"Checked {len(files)} file(s); {len(problems)} unpinned reference(s).")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
