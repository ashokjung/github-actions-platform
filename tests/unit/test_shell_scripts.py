"""Tests for the Bash helpers (run through subprocess)."""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
from pathlib import Path

import pytest
from conftest import ROOT

SCRIPTS = ROOT / "scripts"
needs_node = pytest.mark.skipif(shutil.which("node") is None or shutil.which("npm") is None, reason="node/npm not installed")


def run(cmd: list[str], cwd: Path | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, env={**os.environ, **(env or {})}, capture_output=True, text=True, timeout=120)


# ------------------------------------------------------------------ node_task.sh
@pytest.fixture
def node_project(tmp_path: Path) -> Path:
    (tmp_path / "package.json").write_text(json.dumps({
        "name": "t", "version": "1.0.0",
        "scripts": {"lint": "node -e \"console.log('LINT-RAN')\"", "fail": "node -e \"process.exit(3)\"",
                    "args": "echo ARGS:"},
    }))
    return tmp_path


@needs_node
@pytest.mark.parametrize("mode", ["auto", "required"])
def test_node_task_runs_existing_script(node_project, mode):
    res = run(["bash", str(SCRIPTS / "node_task.sh"), "Lint", "lint", mode], cwd=node_project, env={"PM": "npm"})
    assert res.returncode == 0, res.stderr
    assert "LINT-RAN" in res.stdout


@needs_node
def test_node_task_auto_skips_missing_script_with_notice(node_project):
    res = run(["bash", str(SCRIPTS / "node_task.sh"), "Type check", "typecheck", "auto"], cwd=node_project)
    assert res.returncode == 0
    assert "::notice title=Type check skipped::" in res.stdout


@needs_node
def test_node_task_required_fails_on_missing_script(node_project):
    res = run(["bash", str(SCRIPTS / "node_task.sh"), "Type check", "typecheck", "required"], cwd=node_project)
    assert res.returncode == 1
    assert "::error title=Type check not configured::" in res.stdout


def test_node_task_off_does_nothing(tmp_path):
    res = run(["bash", str(SCRIPTS / "node_task.sh"), "Lint", "lint", "off"], cwd=tmp_path)
    assert res.returncode == 0 and "disabled" in res.stdout


def test_node_task_rejects_unknown_mode(tmp_path):
    res = run(["bash", str(SCRIPTS / "node_task.sh"), "Lint", "lint", "true"], cwd=tmp_path)
    assert res.returncode == 1 and "mode must be auto, required or off" in res.stdout


@needs_node
def test_node_task_propagates_script_failure_and_args(node_project):
    assert run(["bash", str(SCRIPTS / "node_task.sh"), "Tests", "fail", "required"], cwd=node_project, env={"PM": "npm"}).returncode != 0
    res = run(["bash", str(SCRIPTS / "node_task.sh"), "Tests", "args", "auto", "--coverage", "--run"], cwd=node_project, env={"PM": "npm"})
    assert res.returncode == 0 and "ARGS: --coverage --run" in res.stdout


# ------------------------------------------------------------------ install_tool.sh
def test_install_tool_rejects_unknown_tool(tmp_path):
    res = run(["bash", str(SCRIPTS / "install_tool.sh"), "nmap"], env={"RUNNER_TOOL_CACHE": str(tmp_path)})
    assert res.returncode == 1 and "Unknown tool 'nmap'" in res.stdout


def test_install_tool_rejects_unknown_arch(tmp_path):
    res = run(["bash", str(SCRIPTS / "install_tool.sh"), "gitleaks"], env={"RUNNER_ARCH": "ARM", "RUNNER_TOOL_CACHE": str(tmp_path)})
    assert res.returncode == 1 and "Unsupported runner architecture" in res.stdout


def test_install_tool_pins_every_tool_with_both_checksums():
    text = (SCRIPTS / "install_tool.sh").read_text()
    import re
    for tool in ("gitleaks", "trivy", "syft", "actionlint"):
        block = text.split(f"  {tool})", 1)[1].split(";;", 1)[0]
        assert re.search(r"version=\d+\.\d+\.\d+", block), tool
        assert len(re.findall(r"sha=[0-9a-f]{64}", block)) == 2, f"{tool} needs amd64 and arm64 sha256"


@pytest.mark.skipif(platform.system() != "Linux", reason="install_tool.sh supports Linux runners only")
def test_install_tool_uses_cached_binary_without_network(tmp_path):
    # A previously installed binary is reused: no download, PATH/output still written.
    cache = tmp_path / "platform-bin" / "syft" / "1.58.0"
    cache.mkdir(parents=True)
    (cache / "syft").write_text("#!/bin/sh\n")
    (cache / "syft").chmod(0o755)
    gh_path, gh_out = tmp_path / "path", tmp_path / "out"
    res = run(["bash", str(SCRIPTS / "install_tool.sh"), "syft"],
              env={"RUNNER_TOOL_CACHE": str(tmp_path), "GITHUB_PATH": str(gh_path), "GITHUB_OUTPUT": str(gh_out), "RUNNER_ARCH": "X64"})
    assert res.returncode == 0, res.stdout + res.stderr
    assert "already installed" in res.stdout
    assert str(cache) in gh_path.read_text()
    assert "version=1.58.0" in gh_out.read_text()


# ------------------------------------------------------------------ bootstrap.sh
@pytest.fixture
def platform_copy(tmp_path: Path) -> Path:
    dest = tmp_path / "platform"
    shutil.copytree(ROOT, dest, ignore=shutil.ignore_patterns("node_modules", ".git", "__pycache__", ".pytest_cache"))
    return dest


def test_bootstrap_replaces_every_placeholder(platform_copy):
    res = run(["bash", "scripts/bootstrap.sh", "octo-dev"], cwd=platform_copy)
    assert res.returncode == 0, res.stderr
    leftovers = run(["grep", "-rIl", "--exclude=bootstrap.sh", "your-github-username", "."], cwd=platform_copy)
    assert leftovers.stdout == "", f"placeholders left in: {leftovers.stdout}"
    java_ci = (platform_copy / ".github/workflows/java-ci.yml").read_text()
    assert "octo-dev/github-actions-platform/actions/platform-context@v1" in java_ci
    sample = (platform_copy / "samples/java-service/.github/workflows/pipeline.yml").read_text()
    assert "octo-dev/github-actions-platform/.github/workflows/java-ci.yml@v1" in sample
    # The owner the copied repository was bootstrapped to is replaced as well.
    refs = run(["grep", "-rhoE", "[A-Za-z0-9-]+/github-actions-platform/(actions|\\.github)/",
                ".github", "actions", "templates", "samples", "docs", "README.md"], cwd=platform_copy)
    assert {r.split("/")[0] for r in refs.stdout.split()} == {"octo-dev"}
    assert '"octo-dev/*"' in (platform_copy / "zizmor.yml").read_text()
    assert "--allow-owner octo-dev" in (platform_copy / ".github/workflows/validate-platform.yml").read_text()
    assert "@octo-dev" in (platform_copy / ".github/CODEOWNERS").read_text()
    assert (platform_copy / "LICENSE").read_text() == (ROOT / "LICENSE").read_text()


def test_bootstrap_supports_custom_repo_name(platform_copy):
    assert run(["bash", "scripts/bootstrap.sh", "octo-dev", "ci-library"], cwd=platform_copy).returncode == 0
    assert "octo-dev/ci-library/actions/sbom@v1" in (platform_copy / ".github/workflows/security-scan.yml").read_text()


@pytest.mark.parametrize("bad", ["-octo", "octo_dev", "octo dev", "a" * 40, "octo/dev"])
def test_bootstrap_rejects_invalid_usernames(platform_copy, bad):
    res = run(["bash", "scripts/bootstrap.sh", bad], cwd=platform_copy)
    assert res.returncode == 1 and "not a valid GitHub username" in res.stderr
