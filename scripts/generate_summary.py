#!/usr/bin/env python3
"""Render a pipeline summary from the `needs` context of a final job.

Usage inside a workflow (the JSON is passed through an env var, never inline):

    env:
      NEEDS_JSON: ${{ toJSON(needs) }}
      SUMMARY_TITLE: Java CI
    run: python3 "$PLATFORM_ROOT/scripts/generate_summary.py" --fail-on-failure

Writes a Markdown table to GITHUB_STEP_SUMMARY and `result=success|failure`
to GITHUB_OUTPUT. With --fail-on-failure the step exits 1 when any job failed
or was cancelled, so a single "summary" check can be made a required status
check in branch protection.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

ICONS = {"success": "✅", "failure": "❌", "cancelled": "🚫", "skipped": "⏭️"}


def summarise(needs: dict) -> tuple[str, list[str]]:
    rows = ["| Stage | Result | Key outputs |", "|---|---|---|"]
    failed = []
    for job, data in needs.items():
        result = (data or {}).get("result", "unknown")
        outputs = (data or {}).get("outputs") or {}
        shown = ", ".join(f"`{k}`={v}" for k, v in sorted(outputs.items()) if v not in ("", None))[:300]
        rows.append(f"| {job} | {ICONS.get(result, '❔')} {result} | {shown} |")
        if result in ("failure", "cancelled"):
            failed.append(job)
    return "\n".join(rows), failed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fail-on-failure", action="store_true")
    args = ap.parse_args(argv)

    title = os.environ.get("SUMMARY_TITLE", "Pipeline summary")
    try:
        needs = json.loads(os.environ.get("NEEDS_JSON") or "{}")
    except json.JSONDecodeError as exc:
        print(f"::error::NEEDS_JSON is not valid JSON: {exc}")
        return 1

    table, failed = summarise(needs)
    overall = "failure" if failed else "success"
    ctx = []
    for key, label in (("GITHUB_REPOSITORY", "Repository"), ("GITHUB_REF_NAME", "Ref"), ("GITHUB_SHA", "Commit"), ("GITHUB_EVENT_NAME", "Event")):
        if os.environ.get(key):
            val = os.environ[key][:12] if key == "GITHUB_SHA" else os.environ[key]
            ctx.append(f"{label}: `{val}`")
    text = f"## {ICONS.get(overall)} {title}\n\n{' · '.join(ctx)}\n\n{table}\n"
    extra = os.environ.get("SUMMARY_EXTRA")
    if extra:
        text += f"\n{extra}\n"
    print(text)
    for env, content in (("GITHUB_STEP_SUMMARY", text), ("GITHUB_OUTPUT", f"result={overall}\n")):
        if os.environ.get(env):
            with open(os.environ[env], "a", encoding="utf-8") as fh:
                fh.write(content)
    if failed and args.fail_on_failure:
        print(f"::error title=Pipeline failed::Failed or cancelled stages: {', '.join(failed)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
