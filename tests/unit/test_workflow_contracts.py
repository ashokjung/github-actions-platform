"""Contract tests: static checks that every caller of the platform (internal
workflows, templates, samples) matches the interfaces it calls, and that every
workflow and composite action follows the platform's security conventions.

These complement actionlint/zizmor: they run in plain pytest, need no network,
and cover the cross-file contracts (inputs, secrets, permissions) that a
consumer relies on.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import pytest
import yaml
from conftest import ROOT

OWNER_REPO = r"[A-Za-z0-9-]+/github-actions-platform"
REMOTE_WORKFLOW = re.compile(rf"^{OWNER_REPO}/\.github/workflows/([a-z0-9-]+\.yml)@v1$")
LOCAL_WORKFLOW = re.compile(r"^\./\.github/workflows/([a-z0-9-]+\.yml)$")
REMOTE_ACTION = re.compile(rf"^{OWNER_REPO}/actions/([a-z0-9-]+)@v1$")
LOCAL_ACTION = re.compile(r"^\./actions/([a-z0-9-]+)$")
EXPR = re.compile(r"^\s*\$\{\{.*\}\}\s*$", re.S)
LEVEL = {"none": 0, "read": 1, "write": 2}


# --------------------------------------------------------------------------- helpers
def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def triggers(doc: dict) -> dict:
    on = doc.get(True, doc.get("on")) or {}
    if isinstance(on, str):
        return {on: None}
    if isinstance(on, list):
        return {k: None for k in on}
    return on


def platform_workflows() -> list[Path]:
    return sorted((ROOT / ".github" / "workflows").glob("*.yml"))


def consumer_workflows() -> list[Path]:
    files = sorted((ROOT / "templates").glob("*/*.yml"))
    files += sorted((ROOT / "samples").glob("*/.github/workflows/*.yml"))
    return files


def all_workflows() -> list[Path]:
    return platform_workflows() + consumer_workflows()


def composite_actions() -> list[Path]:
    return sorted((ROOT / "actions").glob("*/action.yml"))


@lru_cache(maxsize=None)
def called_workflow(name: str) -> dict:
    path = ROOT / ".github" / "workflows" / name
    assert path.is_file(), f"called workflow {name} does not exist"
    trig = triggers(load(path))
    assert "workflow_call" in trig, f"{name} is called but has no workflow_call trigger"
    return {"call": trig["workflow_call"] or {}, "doc": load(path)}


@lru_cache(maxsize=None)
def action_interface(name: str) -> dict:
    path = ROOT / "actions" / name / "action.yml"
    assert path.is_file(), f"composite action actions/{name} does not exist"
    return load(path)


def reusable_calls():
    for wf in all_workflows():
        for job_id, job in (load(wf).get("jobs") or {}).items():
            uses = job.get("uses")
            if not uses:
                continue
            m = REMOTE_WORKFLOW.match(uses) or LOCAL_WORKFLOW.match(uses)
            if m:
                yield pytest.param(wf, job_id, job, m.group(1), id=f"{wf.relative_to(ROOT)}::{job_id}")


def action_steps():
    sources = all_workflows() + composite_actions()
    for src in sources:
        doc = load(src)
        jobs = doc.get("jobs") or {}
        steps = [(jid, s) for jid, j in jobs.items() for s in (j.get("steps") or [])]
        if "runs" in doc:
            steps += [("composite", s) for s in doc["runs"].get("steps") or []]
        for jid, step in steps:
            uses = step.get("uses") or ""
            m = REMOTE_ACTION.match(uses) or LOCAL_ACTION.match(uses)
            if m:
                label = step.get("name") or step.get("id") or m.group(1)
                yield pytest.param(src, step, m.group(1), id=f"{src.relative_to(ROOT)}::{jid}::{label}")


def check_value_type(name: str, spec_type: str, value) -> str | None:
    if isinstance(value, str) and EXPR.match(value):
        return None  # expressions are typed at runtime
    if spec_type == "boolean" and not isinstance(value, bool):
        return f"input '{name}' is boolean but got {value!r} ({type(value).__name__})"
    if spec_type == "number" and (isinstance(value, bool) or not isinstance(value, (int, float))):
        return f"input '{name}' is number but got {value!r}"
    if spec_type == "string" and isinstance(value, bool):
        return f"input '{name}' is string but got YAML boolean {value!r}; quote it"
    return None


# --------------------------------------------------------------------------- reusable workflow calls
@pytest.mark.parametrize("wf,job_id,job,target", list(reusable_calls()))
def test_reusable_call_matches_interface(wf, job_id, job, target):
    iface = called_workflow(target)["call"]
    inputs = iface.get("inputs") or {}
    given = job.get("with") or {}
    problems = []
    for key, value in given.items():
        if key not in inputs:
            problems.append(f"unknown input '{key}' (valid: {', '.join(sorted(inputs))})")
            continue
        err = check_value_type(key, inputs[key].get("type", "string"), value)
        if err:
            problems.append(err)
    for key, spec in inputs.items():
        if spec.get("required") and key not in given:
            problems.append(f"required input '{key}' missing")
    secrets = job.get("secrets") or {}
    assert secrets != "inherit", "use named secrets, never 'secrets: inherit'"
    declared = iface.get("secrets") or {}
    for key in secrets:
        if key not in declared:
            problems.append(f"unknown secret '{key}' (valid: {', '.join(sorted(declared)) or 'none'})")
    assert not problems, f"{target}: " + "; ".join(problems)


@pytest.mark.parametrize("wf,job_id,job,target", list(reusable_calls()))
def test_calling_job_grants_required_permissions(wf, job_id, job, target):
    doc = called_workflow(target)["doc"]
    needed: dict[str, str] = {}
    for called_job in (doc.get("jobs") or {}).values():
        for perm, level in (called_job.get("permissions") or {}).items():
            if LEVEL.get(level, 0) > LEVEL.get(needed.get(perm, "none"), 0):
                needed[perm] = level
    granted = job.get("permissions")
    assert granted is not None, "calling job must declare permissions explicitly"
    missing = {p: lvl for p, lvl in needed.items() if LEVEL.get(granted.get(p, "none"), 0) < LEVEL[lvl]}
    assert not missing, f"{target} needs {missing}; the calling job only grants {granted}"


# --------------------------------------------------------------------------- composite action usage
@pytest.mark.parametrize("src,step,action", list(action_steps()))
def test_action_usage_matches_interface(src, step, action):
    iface = action_interface(action).get("inputs") or {}
    given = step.get("with") or {}
    unknown = sorted(set(given) - set(iface))
    assert not unknown, f"actions/{action}: unknown inputs {unknown}"
    missing = [k for k, spec in iface.items() if spec.get("required") and "default" not in spec and k not in given]
    assert not missing, f"actions/{action}: required inputs {missing} missing"


# --------------------------------------------------------------------------- workflow hygiene
@pytest.mark.parametrize("wf", all_workflows(), ids=lambda p: str(p.relative_to(ROOT)))
def test_workflow_hygiene(wf):
    doc = load(wf)
    assert doc.get("permissions") == {}, "top-level 'permissions: {}' is required"
    assert "pull_request_target" not in triggers(doc), "pull_request_target is not allowed"
    for job_id, job in (doc.get("jobs") or {}).items():
        if "uses" in job:
            continue
        assert "permissions" in job, f"job '{job_id}' must declare permissions"
        assert "timeout-minutes" in job, f"job '{job_id}' must set timeout-minutes"
        for step in job.get("steps") or []:
            if "run" in step:
                assert "${{" not in step["run"], f"job '{job_id}' step '{step.get('name')}' uses ${{{{ }}}} inside run:"
            if str(step.get("uses", "")).startswith("actions/checkout@"):
                assert str((step.get("with") or {}).get("persist-credentials")).lower() == "false", \
                    f"job '{job_id}': checkout must set persist-credentials: false"


@pytest.mark.parametrize("wf", platform_workflows(), ids=lambda p: p.name)
def test_reusable_workflow_interface_documented(wf):
    trig = triggers(load(wf))
    if "workflow_call" not in trig:
        pytest.skip("not a reusable workflow")
    call = trig["workflow_call"]
    for kind in ("inputs", "secrets", "outputs"):
        for name, spec in ((call or {}).get(kind) or {}).items():
            assert (spec or {}).get("description"), f"{kind[:-1]} '{name}' needs a description"
    for name, spec in ((call or {}).get("inputs") or {}).items():
        assert spec.get("type") in ("string", "boolean", "number"), f"input '{name}' needs a type"
        if spec.get("type") == "boolean" and "default" in spec:
            assert isinstance(spec["default"], bool), f"boolean input '{name}' has non-boolean default"


# --------------------------------------------------------------------------- composite action conventions
@pytest.mark.parametrize("action", composite_actions(), ids=lambda p: p.parent.name)
def test_composite_action_conventions(action):
    doc = load(action)
    assert doc.get("name") and doc.get("description"), "name and description are required"
    assert doc["runs"]["using"] == "composite"
    for name, spec in (doc.get("inputs") or {}).items():
        assert spec.get("description"), f"input '{name}' needs a description"
        assert not re.search(r"[A-Z_]", name), f"input '{name}' must be kebab-case"
    for name, spec in (doc.get("outputs") or {}).items():
        assert spec.get("description") and spec.get("value"), f"output '{name}' needs description and value"
    for step in doc["runs"]["steps"]:
        if "run" in step:
            assert step.get("shell") == "bash", f"step {step.get('id') or step.get('name')} must use shell: bash"
            assert "${{" not in step["run"], f"step {step.get('id') or step.get('name')} has ${{{{ }}}} inside run:"
        uses = step.get("uses", "")
        assert not REMOTE_ACTION.match(uses), "composite actions must call siblings via scripts, not @v1 references"


def test_every_action_is_documented_in_reference():
    reference = (ROOT / "docs" / "reference.md").read_text(encoding="utf-8")
    for action in composite_actions():
        assert f"actions/{action.parent.name}`" in reference


def test_every_reusable_workflow_has_a_consumer_example():
    consumers = "\n".join(p.read_text(encoding="utf-8") for p in consumer_workflows())
    for wf in platform_workflows():
        if "workflow_call" in triggers(load(wf)) and wf.name not in {
            "validate-platform.yml", "test-actions.yml"
        }:
            assert f"/.github/workflows/{wf.name}@v1" in consumers, f"no template or sample uses {wf.name}"


# --------------------------------------------------------------------------- the checks themselves catch mistakes
def test_contract_checker_detects_bad_calls():
    bad_job = {"uses": "x/github-actions-platform/.github/workflows/java-ci.yml@v1",
               "with": {"java-versoin": "21", "run-tests": "true", "coverage-threshold": "high"},
               "secrets": {"NOT_A_SECRET": "x"}, "permissions": {"contents": "read"}}
    with pytest.raises(AssertionError) as interface:
        test_reusable_call_matches_interface(None, "ci", bad_job, "java-ci.yml")
    message = str(interface.value)
    assert "unknown input 'java-versoin'" in message
    assert "input 'run-tests' is boolean" in message
    assert "input 'coverage-threshold' is number" in message
    assert "unknown secret 'NOT_A_SECRET'" in message
    with pytest.raises(AssertionError, match="security-events"):
        test_calling_job_grants_required_permissions(None, "ci", bad_job, "java-ci.yml")
