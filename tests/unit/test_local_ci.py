"""Tests for scripts/local_ci.py (the driver behind the Makefile)."""
import re

import pytest

import local_ci as lc


def test_every_self_test_job_has_a_local_runner():
    # A new job type in self-test.yml must get a runner, or `make projects`
    # would silently stop matching CI.
    jobs = lc.self_test_jobs()
    assert jobs, "self-test.yml defines no jobs"
    missing = {name: job["workflow"] for name, job in jobs.items() if job["workflow"] not in lc.RUNNERS}
    assert not missing, f"no local runner for: {missing}"


def test_inputs_merge_workflow_defaults_with_job_values():
    jobs = lc.self_test_jobs()
    inp = lc.inputs_for(jobs["sample-java"])
    assert inp["working-directory"] == "samples/java-service"
    assert inp["coverage-threshold"] == 70        # from self-test.yml
    assert inp["run-quality"] is True             # default from java-ci.yml


def test_maven_plugins_are_read_from_java_ci():
    wf = lc.load_yaml(lc.WORKFLOWS / "java-ci.yml")
    for key in ("JACOCO_PLUGIN", "CHECKSTYLE_PLUGIN", "SPOTBUGS_PLUGIN", "PMD_PLUGIN"):
        assert re.fullmatch(r"[\w.-]+:[\w.-]+:\d[\w.-]*", lc.find_key(wf, key)), key


@pytest.mark.parametrize("tool", ["trivy", "gitleaks"])
def test_scanner_versions_come_from_install_tool(tool):
    assert re.fullmatch(r"\d+\.\d+\.\d+", lc.tool_version(tool))


def test_image_jobs_name_an_existing_java_artifact():
    jobs = lc.self_test_jobs()
    produced = {j["with"].get("artifact-name") for j in jobs.values() if j["workflow"] == "java-ci.yml"}
    for name, job in jobs.items():
        artifact = job["with"].get("artifact-name")
        if job["workflow"] == "docker-build.yml" and artifact:
            assert artifact in produced, f"{name} downloads {artifact!r}, which no java-ci job uploads"


def test_unknown_job_is_rejected(capsys):
    assert lc.main(["projects", "--only", "no-such-job"]) == 2
    assert "Unknown job" in capsys.readouterr().err


def test_missing_tool_fails_unless_allowed(monkeypatch):
    jobs = {"x": {"workflow": "dotnet-ci.yml", "with": {"working-directory": "examples/dotnet-api"}}}
    monkeypatch.setattr(lc.shutil, "which", lambda _tool: None)
    assert lc.run_jobs(["x"], jobs, allow_missing=False, skip_e2e=True)[0][1] == "FAILED"
    assert lc.run_jobs(["x"], jobs, allow_missing=True, skip_e2e=True)[0][1] == "SKIPPED"


def test_actionlint_pins_match_install_tool():
    text = (lc.SCRIPTS / "install_tool.sh").read_text()
    assert lc.ACTIONLINT_VERSION == lc.tool_version("actionlint")
    block = text.split("  actionlint)", 1)[1].split(";;", 1)[0]
    linux = set(re.findall(r"sha=([0-9a-f]{64})", block))
    assert linux == {lc.ACTIONLINT_SHA256[("linux", "amd64")], lc.ACTIONLINT_SHA256[("linux", "arm64")]}
