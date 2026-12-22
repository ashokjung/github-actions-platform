#!/usr/bin/env python3
"""Uniform security gate for every scanner used by the platform.

Each scanner writes its native report; this script normalises findings to four
severities (CRITICAL, HIGH, MEDIUM, LOW), prints a summary table, writes the
counts to GITHUB_OUTPUT / GITHUB_STEP_SUMMARY, and fails when a finding at a
blocking severity is present.

  security_gate.py --tool trivy    --input trivy.json    --fail-on CRITICAL,HIGH --warn-on MEDIUM
  security_gate.py --tool semgrep  --input semgrep.json  --fail-on CRITICAL,HIGH
  security_gate.py --tool gitleaks --input gitleaks.sarif --fail-on CRITICAL    (every leak is CRITICAL)
  security_gate.py --tool sarif    --input any.sarif     --fail-on HIGH
  security_gate.py --tool dependency-check --input dependency-check-report.json --fail-on CRITICAL,HIGH

--mode warning reports findings but never fails (use while onboarding a repo).
--fail-on none disables blocking entirely.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path

LEVELS = ["CRITICAL", "HIGH", "MEDIUM", "LOW"]


def norm(sev: str | None) -> str:
    s = (sev or "").strip().upper()
    mapping = {
        "CRITICAL": "CRITICAL", "BLOCKER": "CRITICAL",
        "HIGH": "HIGH", "ERROR": "HIGH",
        "MEDIUM": "MEDIUM", "MODERATE": "MEDIUM", "WARNING": "MEDIUM",
        "LOW": "LOW", "INFO": "LOW", "NOTE": "LOW", "NEGLIGIBLE": "LOW", "UNKNOWN": "LOW", "NONE": "LOW",
    }
    return mapping.get(s, "LOW")


def from_cvss(score: float) -> str:
    if score >= 9.0:
        return "CRITICAL"
    if score >= 7.0:
        return "HIGH"
    if score >= 4.0:
        return "MEDIUM"
    return "LOW"


def parse_trivy(data: dict) -> list[tuple[str, str]]:
    out = []
    for res in data.get("Results") or []:
        target = res.get("Target", "")
        for v in res.get("Vulnerabilities") or []:
            out.append((norm(v.get("Severity")), f"{v.get('VulnerabilityID')} {v.get('PkgName')} ({target})"))
        for m in res.get("Misconfigurations") or []:
            if (m.get("Status") or "FAIL").upper() == "FAIL":
                out.append((norm(m.get("Severity")), f"{m.get('ID')} {m.get('Title')} ({target})"))
        for s in res.get("Secrets") or []:
            out.append((norm(s.get("Severity")), f"secret {s.get('RuleID')} ({target})"))
    return out


def parse_semgrep(data: dict) -> list[tuple[str, str]]:
    out = []
    for r in data.get("results") or []:
        extra = r.get("extra") or {}
        sev = extra.get("severity")
        meta = extra.get("metadata") or {}
        # Prefer an explicit impact/likelihood-free 'confidence'-independent severity when present.
        if isinstance(meta.get("security-severity"), (int, float, str)):
            try:
                sev = from_cvss(float(meta["security-severity"]))
            except ValueError:
                pass
        out.append((norm(sev), f"{r.get('check_id')} {r.get('path')}:{(r.get('start') or {}).get('line', '?')}"))
    return out


def parse_sarif(data: dict, force: str | None = None) -> list[tuple[str, str]]:
    out = []
    for run in data.get("runs") or []:
        rules = {}
        driver = (run.get("tool") or {}).get("driver") or {}
        for rule in driver.get("rules") or []:
            rules[rule.get("id")] = rule
        for res in run.get("results") or []:
            if force:
                sev = force
            else:
                rule = rules.get(res.get("ruleId"), {})
                props = rule.get("properties") or {}
                score = props.get("security-severity")
                if score is not None:
                    try:
                        sev = from_cvss(float(score))
                    except ValueError:
                        sev = norm(res.get("level"))
                else:
                    sev = norm(res.get("level") or (rule.get("defaultConfiguration") or {}).get("level") or "warning")
            loc = ""
            locs = res.get("locations") or []
            if locs:
                phys = locs[0].get("physicalLocation") or {}
                loc = f"{(phys.get('artifactLocation') or {}).get('uri', '')}:{(phys.get('region') or {}).get('startLine', '')}"
            out.append((sev, f"{res.get('ruleId')} {loc}"))
    return out


def parse_dependency_check(data: dict) -> list[tuple[str, str]]:
    out = []
    for dep in data.get("dependencies") or []:
        for v in dep.get("vulnerabilities") or []:
            sev = v.get("severity")
            score = ((v.get("cvssv3") or {}).get("baseScore")) or ((v.get("cvssv2") or {}).get("score"))
            out.append((from_cvss(float(score)) if score else norm(sev), f"{v.get('name')} {dep.get('fileName')}"))
    return out


def load_findings(tool: str, path: Path) -> list[tuple[str, str]]:
    data = json.loads(path.read_text(encoding="utf-8") or "{}")
    if tool == "trivy":
        return parse_trivy(data)
    if tool == "semgrep":
        return parse_semgrep(data)
    if tool == "gitleaks":
        return parse_sarif(data, force="CRITICAL")
    if tool == "sarif":
        return parse_sarif(data)
    if tool == "dependency-check":
        return parse_dependency_check(data)
    raise ValueError(f"unknown tool {tool}")


def parse_levels(value: str) -> set[str]:
    if value.strip().lower() in ("", "none", "off", "false"):
        return set()
    levels = {v.strip().upper() for v in value.split(",") if v.strip()}
    bad = levels - set(LEVELS)
    if bad:
        raise SystemExit(f"::error::Unknown severity {sorted(bad)}. Use a comma list of {', '.join(LEVELS)} or 'none'.")
    return levels


def _append(env: str, text: str) -> None:
    target = os.environ.get(env)
    if target:
        with open(target, "a", encoding="utf-8") as fh:
            fh.write(text)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tool", required=True, choices=["trivy", "semgrep", "gitleaks", "sarif", "dependency-check"])
    ap.add_argument("--input", required=True)
    ap.add_argument("--name", default=None, help="label used in the summary")
    ap.add_argument("--fail-on", default="CRITICAL,HIGH")
    ap.add_argument("--warn-on", default="MEDIUM")
    ap.add_argument("--mode", default="blocking", choices=["blocking", "warning"])
    ap.add_argument("--max-list", type=int, default=15)
    args = ap.parse_args(argv)

    name = args.name or args.tool
    path = Path(args.input)
    if not path.is_file():
        print(f"::error title={name} report missing::Expected report '{path}' was not produced. "
              "The scanner did not complete, so the security gate cannot pass.")
        return 1

    findings = load_findings(args.tool, path)
    counts = Counter(sev for sev, _ in findings)
    fail_levels, warn_levels = parse_levels(args.fail_on), parse_levels(args.warn_on)
    blocking = [f for f in findings if f[0] in fail_levels]
    warning = [f for f in findings if f[0] in warn_levels and f[0] not in fail_levels]

    if blocking:
        result = "fail" if args.mode == "blocking" else "warn"
    elif warning:
        result = "warn"
    else:
        result = "pass"
    icon = {"pass": "✅", "warn": "⚠️", "fail": "❌"}[result]

    md = [f"### {icon} {name}", "", "| Critical | High | Medium | Low | Total | Gate |", "|---:|---:|---:|---:|---:|---|",
          f"| {counts['CRITICAL']} | {counts['HIGH']} | {counts['MEDIUM']} | {counts['LOW']} | {len(findings)} | "
          f"fail on {','.join(sorted(fail_levels)) or 'none'} ({args.mode}) |", ""]
    shown = sorted(findings, key=lambda f: LEVELS.index(f[0]))[: args.max_list]
    if shown:
        md += ["<details><summary>Top findings</summary>", ""]
        md += [f"- **{sev}** {desc}" for sev, desc in shown]
        md += ["", "</details>", ""]
    text = "\n".join(md) + "\n"
    print(text)
    _append("GITHUB_STEP_SUMMARY", text)
    _append("GITHUB_OUTPUT", "".join(f"{lvl.lower()}={counts[lvl]}\n" for lvl in LEVELS) + f"total={len(findings)}\nresult={result}\n")

    for sev, desc in blocking[: args.max_list]:
        level = "error" if args.mode == "blocking" else "warning"
        safe_desc = "[REDACTED] potential sensitive finding details are omitted from logs"
        print(f"::{level} title={name} {sev}::{safe_desc}")
    if blocking and args.mode == "blocking":
        print(f"::error title={name} gate failed::{len(blocking)} finding(s) at blocking severity "
              f"({','.join(sorted(fail_levels))}). Fix them, or document an accepted risk in the scanner's ignore file.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
