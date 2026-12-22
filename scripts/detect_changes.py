#!/usr/bin/env python3
"""Monorepo change detection with dependency awareness.

Reads a JSON config (default .github/platform-monorepo.json) such as:

  {
    "projects": {
      "campaign-api":    {"path": "services/campaign-api", "type": "java",     "dependsOn": ["common-java"]},
      "customer-portal": {"path": "frontend/customer-portal", "type": "frontend"},
      "common-java":     {"path": "libraries/common-java", "type": "java"}
    },
    "globalTriggers": [".github/workflows/**", "pom.xml"]
  }

and the list of changed files (from `git diff --name-only BASE HEAD`, or from
--changed-files for tests). A project is affected when:
  * a changed file is inside its path, or matches one of its extra "triggers" globs;
  * any project it (transitively) depends on is affected;
  * a global trigger matched, or the base commit is unknown -> everything is affected.

Outputs (GITHUB_OUTPUT):
  any=true|false
  all=<JSON list of affected project names>
  matrix-<type>=<JSON {"include":[{"name":..,"path":..}, ...]}> for each type
  has-<type>=true|false

Change detection only decides which *build/test* jobs run. Repository-wide
security scanning must not be filtered by it (see docs/monorepo.md).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

ZERO_SHA = "0" * 40


@lru_cache(maxsize=None)
def _glob_regex(pattern: str) -> re.Pattern[str]:
    """Translate a glob with ** support into a regex anchored on the full path."""
    i, out = 0, []
    while i < len(pattern):
        c = pattern[i]
        if c == "*":
            if pattern[i : i + 2] == "**":
                i += 2
                if i < len(pattern) and pattern[i] == "/":
                    i += 1
                    out.append("(?:.*/)?")
                else:
                    out.append(".*")
                continue
            out.append("[^/]*")
        elif c == "?":
            out.append("[^/]")
        else:
            out.append(re.escape(c))
        i += 1
    return re.compile("^" + "".join(out) + "$")


def glob_match(path: str, pattern: str) -> bool:
    return bool(_glob_regex(pattern).match(path))


def in_dir(path: str, directory: str) -> bool:
    directory = directory.strip("/").rstrip("/")
    return directory in ("", ".") or path == directory or path.startswith(directory + "/")


def validate(config: dict) -> list[str]:
    errors = []
    projects = config.get("projects")
    if not isinstance(projects, dict) or not projects:
        return ["config must contain a non-empty 'projects' object"]
    for name, p in projects.items():
        if not re.fullmatch(r"[A-Za-z0-9._-]+", name):
            errors.append(f"project name '{name}' may only contain letters, digits, '.', '_' and '-'")
        if not isinstance(p, dict) or not p.get("path"):
            errors.append(f"project '{name}' needs a 'path'")
            continue
        if not p.get("type"):
            errors.append(f"project '{name}' needs a 'type' (e.g. java, python, dotnet, nodejs, frontend)")
        for dep in p.get("dependsOn", []):
            if dep not in projects:
                errors.append(f"project '{name}' depends on unknown project '{dep}'")
    # cycle detection
    state: dict[str, int] = {}

    def visit(n: str, stack: list[str]) -> None:
        if state.get(n) == 1:
            errors.append("dependency cycle: " + " -> ".join(stack + [n]))
            return
        if state.get(n) == 2:
            return
        state[n] = 1
        for d in projects.get(n, {}).get("dependsOn", []):
            if d in projects:
                visit(d, stack + [n])
        state[n] = 2

    for n in projects:
        visit(n, [])
    return errors


def affected_projects(config: dict, changed: list[str] | None) -> list[str]:
    projects: dict = config["projects"]
    if changed is None:  # unknown base -> everything
        return sorted(projects)
    changed = [c.strip() for c in changed if c.strip()]
    for trig in config.get("globalTriggers", []):
        if any(glob_match(f, trig) for f in changed):
            return sorted(projects)

    direct = set()
    for name, p in projects.items():
        triggers = p.get("triggers", [])
        if any(in_dir(f, p["path"]) or any(glob_match(f, t) for t in triggers) for f in changed):
            direct.add(name)

    # reverse dependency graph: dep -> dependents
    dependents: dict[str, set[str]] = {n: set() for n in projects}
    for name, p in projects.items():
        for dep in p.get("dependsOn", []):
            dependents[dep].add(name)

    result, queue = set(direct), list(direct)
    while queue:
        cur = queue.pop()
        for d in dependents.get(cur, ()):
            if d not in result:
                result.add(d)
                queue.append(d)
    return sorted(result)


def build_outputs(config: dict, affected: list[str]) -> dict[str, str]:
    projects = config["projects"]
    types = sorted({p["type"] for p in projects.values()})
    out = {"any": "true" if affected else "false", "all": json.dumps(affected)}
    for t in types:
        include = [{"name": n, "path": projects[n]["path"].strip("/"), **projects[n].get("with", {})}
                   for n in affected if projects[n]["type"] == t]
        out[f"matrix-{t}"] = json.dumps({"include": include})
        out[f"has-{t}"] = "true" if include else "false"
    return out


def git_changed(base: str, head: str) -> list[str] | None:
    if not base or base == ZERO_SHA:
        return None
    try:
        res = subprocess.run(["git", "diff", "--name-only", f"{base}...{head}"], check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError:
        try:  # no merge base (e.g. force push) -> two-dot diff
            res = subprocess.run(["git", "diff", "--name-only", base, head], check=True, capture_output=True, text=True)
        except subprocess.CalledProcessError as exc:
            print(f"::warning::git diff failed ({exc.stderr.strip()}); treating every project as affected.")
            return None
    return res.stdout.splitlines()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=".github/platform-monorepo.json")
    ap.add_argument("--base", default="")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--changed-files", help="file with one changed path per line (testing)")
    ap.add_argument("--all", action="store_true", help="force every project (e.g. scheduled/full builds)")
    args = ap.parse_args(argv)

    cfg_path = Path(args.config)
    if not cfg_path.is_file():
        print(f"::error title=Monorepo config missing::'{cfg_path}' not found.")
        return 1
    config = json.loads(cfg_path.read_text(encoding="utf-8"))
    errors = validate(config)
    if errors:
        for e in errors:
            print(f"::error title=Invalid monorepo config::{e}")
        return 1

    if args.all:
        changed = None
    elif args.changed_files:
        changed = Path(args.changed_files).read_text(encoding="utf-8").splitlines()
    else:
        changed = git_changed(args.base, args.head)

    affected = affected_projects(config, changed)
    outputs = build_outputs(config, affected)
    reason = "all projects (full build)" if changed is None else f"{len(changed)} changed file(s)"
    print(f"Affected projects ({reason}): {', '.join(affected) or 'none'}")
    for k, v in outputs.items():
        print(f"{k}={v}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as fh:
            fh.writelines(f"{k}={v}\n" for k, v in outputs.items())
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as fh:
            fh.write(f"### Affected projects\n\nBasis: {reason}\n\n" + ("".join(f"- `{a}`\n" for a in affected) or "_none_\n") + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
