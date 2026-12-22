#!/usr/bin/env python3
"""Run the platform's CI pipelines on this machine, before pushing.

The jobs are read from .github/workflows/self-test.yml, so every example and
sample is built with the same inputs (coverage thresholds, test splits, build
tool) that CI uses, and the commands mirror the reusable workflows:

  java-ci.yml     Maven/Gradle build + JaCoCo + Checkstyle/SpotBugs, coverage gate
  python-ci.yml   Ruff lint + format, mypy, pytest + coverage gate, integration tests, wheel
  dotnet-ci.yml   restore, build with analyzers, dotnet format, tests + Coverlet gate, publish
  nodejs-ci.yml   lint, format, typecheck, tests + coverage gate, build, npm pack
  frontend-ci.yml nodejs-ci.yml plus Playwright end-to-end tests
  docker-build.yml  image build (with the CI artifact for "build once" images) + Trivy gate

`security` mirrors platform-security.yml: Gitleaks, Semgrep and a Trivy
filesystem scan of the repository, each through scripts/security_gate.py.

  python3 scripts/local_ci.py list
  python3 scripts/local_ci.py projects [--only java-maven,sample-node] [--skip-e2e]
  python3 scripts/local_ci.py images
  python3 scripts/local_ci.py security
  python3 scripts/local_ci.py doctor
  python3 scripts/local_ci.py install-actionlint   (used by make setup)

Output (reports, virtualenvs, packages) goes to .local-ci/. Exit status is 1
if any job failed. A missing tool fails its job unless --allow-missing is
given, in which case the job is reported as SKIPPED.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Union

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
OUT = ROOT / ".local-ci"
SCRIPTS = ROOT / "scripts"
PY = sys.executable

Arg = Union[str, "os.PathLike[str]"]  # a command-line argument: text or a path
Jobs = dict[str, dict[str, Any]]

# Workflow files the local runners mirror.
SELF_TEST = "self-test.yml"
JAVA_CI = "java-ci.yml"
PYTHON_CI = "python-ci.yml"
DOTNET_CI = "dotnet-ci.yml"
NODEJS_CI = "nodejs-ci.yml"
FRONTEND_CI = "frontend-ci.yml"
DOCKER_BUILD = "docker-build.yml"
SECURITY_SCAN = "security-scan.yml"
PLATFORM_SECURITY = "platform-security.yml"

FORMAT_CHECK = "Format check"
DEFAULT_FAIL_ON = "CRITICAL,HIGH"
TRIVY_CACHE = "local-ci-trivy-cache:/root/.cache"


class Missing(Exception):
    """A required tool is not installed."""


class Failed(Exception):
    """A pipeline step failed."""


@dataclass
class Job:
    """One self-test.yml job, with the reusable workflow's defaults merged in."""
    name: str
    workflow: str
    inputs: dict[str, Any]
    jobs: Jobs = field(default_factory=dict)
    skip_e2e: bool = False

    def get(self, key: str, default: Any = None) -> Any:
        value = self.inputs.get(key)
        return default if value is None or value == "" else value

    @property
    def wd(self) -> Path:
        return ROOT / self.inputs["working-directory"]


Runner = Callable[[Job], None]
RUNNERS: dict[str, Runner] = {}  # workflow file name -> runner, filled by @runner


def runner(*workflows: str) -> Callable[[Runner], Runner]:
    def register(fn: Runner) -> Runner:
        for wf in workflows:
            RUNNERS[wf] = fn
        return fn
    return register


# ------------------------------------------------------------------ helpers
def load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def self_test_jobs() -> Jobs:
    """name -> {"workflow": "java-ci.yml", "with": {...}} for every self-test job."""
    jobs: Jobs = {}
    for name, job in load_yaml(WORKFLOWS / SELF_TEST)["jobs"].items():
        uses = job.get("uses", "")
        if uses.startswith("./.github/workflows/"):
            jobs[name] = {"workflow": uses.rsplit("/", 1)[1], "with": job.get("with") or {}}
    return jobs


def workflow_defaults(workflow: str) -> dict[str, Any]:
    on = load_yaml(WORKFLOWS / workflow).get(True) or {}  # type: ignore[call-overload]  # PyYAML reads "on:" as True
    inputs = (on.get("workflow_call") or {}).get("inputs") or {}
    return {k: v.get("default") for k, v in inputs.items()}


def inputs_for(job: dict[str, Any]) -> dict[str, Any]:
    merged = workflow_defaults(job["workflow"])
    merged.update(job["with"])
    return merged


def find_key(node: Any, key: str) -> Any:
    """First value of `key` anywhere in a parsed YAML document."""
    if isinstance(node, dict):
        if key in node:
            return node[key]
        children = list(node.values())
    elif isinstance(node, list):
        children = node
    else:
        return None
    for child in children:
        found = find_key(child, key)
        if found is not None:
            return found
    return None


def tool_version(tool: str) -> str:
    """Version pinned in scripts/install_tool.sh, so local scans match CI."""
    text = (SCRIPTS / "install_tool.sh").read_text(encoding="utf-8")
    match = re.search(rf"^\s*{re.escape(tool)}\)\s*\n\s*version=([0-9.]+)", text, re.M)
    if not match:
        raise RuntimeError(f"no pinned version for {tool} in install_tool.sh")
    return match.group(1)


def need(*tools: str) -> None:
    missing = [t for t in tools if shutil.which(t) is None]
    if missing:
        raise Missing(", ".join(missing))


def _where(cwd: Path) -> str:
    if cwd == ROOT:
        return "."
    return str(cwd.relative_to(ROOT)) if cwd.is_relative_to(ROOT) else str(cwd)


def run(cmd: Sequence[Arg], cwd: Path = ROOT, env: dict[str, str] | None = None, label: str | None = None,
        stdout_to: Path | None = None) -> None:
    """Run a step; raise Failed on a non-zero exit. stdout_to saves stdout to a
    file (used for scanner JSON, so Docker runs need no writable bind mount)."""
    args = [os.fspath(c) for c in cmd]
    shown = " ".join(shlex.quote(a) for a in args)
    print(f"\n--- {label or 'run'} ({_where(cwd)})\n+ {shown}" + (f" > {stdout_to}" if stdout_to else ""), flush=True)
    full_env = {**os.environ, **(env or {})}
    if stdout_to is None:
        code = subprocess.run(args, cwd=cwd, env=full_env).returncode
    else:
        stdout_to.parent.mkdir(parents=True, exist_ok=True)
        with open(stdout_to, "wb") as fh:
            code = subprocess.run(args, cwd=cwd, env=full_env, stdout=fh).returncode
    if code != 0:
        raise Failed(label or shown)


def coverage_gate(files: list[str], threshold: Any) -> None:
    run([PY, SCRIPTS / "coverage_check.py", "--files", "\n".join(files),
         "--threshold", str(threshold or 0), "--base", str(ROOT)], label="Coverage gate")


def security_gate(tool: str, report: Path, name: str, fail_on: str, mode: str = "blocking") -> None:
    run([PY, SCRIPTS / "security_gate.py", "--tool", tool, "--input", report, "--name", name,
         "--fail-on", fail_on, "--mode", mode], label=f"{name} gate")


def snapshot() -> Path:
    """Tracked + untracked-but-not-ignored files: what a CI checkout of your
    working tree would contain (no node_modules, target/, venvs ...)."""
    dest = OUT / "snapshot"
    shutil.rmtree(dest, ignore_errors=True)
    files = subprocess.run(["git", "ls-files", "-z", "-co", "--exclude-standard"], cwd=ROOT,
                           capture_output=True, check=True).stdout.decode().split("\0")
    for rel in filter(None, files):
        src = ROOT / rel
        if src.is_file():
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest / rel)
    return dest


def trivy_command(*mounts: str) -> list[str]:
    """Local trivy, or the version install_tool.sh pins, run from Docker."""
    if shutil.which("trivy"):
        return ["trivy"]
    if shutil.which("docker"):
        volumes = [a for m in (TRIVY_CACHE, *mounts) for a in ("-v", m)]
        return ["docker", "run", "--rm", *volumes, f"aquasec/trivy:{tool_version('trivy')}"]
    raise Missing("trivy or docker")


# ------------------------------------------------------------------ java-ci.yml
def _maven_command(job: Job, checkstyle: Path | None, fail: str) -> list[Arg]:
    java_wf = load_yaml(WORKFLOWS / JAVA_CI)
    jacoco = find_key(java_wf, "JACOCO_PLUGIN")
    tests = job.get("run-tests", True)
    args: list[Arg] = ["-B", "-ntp"]
    goals: list[Arg] = [f"{jacoco}:prepare-agent", "verify", f"{jacoco}:report"] if tests else ["verify"]
    if not tests:
        args.append("-DskipTests")
    if not job.get("run-integration-tests"):
        args.append("-DskipITs")
    if job.get("run-quality", True):
        quality_args, quality_goals = _maven_quality(job, java_wf, checkstyle, fail)
        args += quality_args
        goals += quality_goals
    cmd = "./mvnw" if (job.wd / "mvnw").exists() else "mvn"
    if cmd == "mvn":
        need("mvn")
    return [cmd, *args, *goals, *shlex.split(job.get("build-args", ""))]


def _maven_quality(job: Job, java_wf: dict[str, Any], checkstyle: Path | None, fail: str) -> tuple[list[Arg], list[Arg]]:
    args: list[Arg] = [f"-Dcheckstyle.failOnViolation={fail}", "-Dcheckstyle.consoleOutput=true",
                       "-Dcheckstyle.violationSeverity=error"]
    goals: list[Arg] = [f"{find_key(java_wf, 'CHECKSTYLE_PLUGIN')}:check"]
    if checkstyle:
        args.append(f"-Dcheckstyle.config.location={checkstyle}")
    if job.get("run-spotbugs", True):
        goals.append(f"{find_key(java_wf, 'SPOTBUGS_PLUGIN')}:check")
        args += [f"-Dspotbugs.failOnError={fail}", "-Dspotbugs.xmlOutput=true",
                 f"-Dspotbugs.excludeFilterFile={ROOT / 'configs/java/spotbugs-exclude.xml'}"]
    if job.get("run-pmd"):
        goals.append(f"{find_key(java_wf, 'PMD_PLUGIN')}:check")
        args += [f"-Dpmd.failOnViolation={fail}", "-Dpmd.printFailingErrors=true"]
    return args, goals


def _gradle_command(job: Job, checkstyle: Path | None, fail: str) -> list[Arg]:
    if not (job.wd / "gradlew").exists():
        raise Failed("no gradlew wrapper (CI requires one or gradle-version)")
    args: list[Arg] = ["--no-daemon", "--stacktrace", "--init-script", ROOT / "configs/java/platform.init.gradle"]
    tasks = ["build"]
    if not job.get("run-tests", True):
        args += ["-x", "test"]
    if job.get("run-integration-tests"):
        tasks.append("integrationTest")
    if job.get("run-quality", True):
        ignore = "false" if fail == "true" else "true"
        args += ["-Pplatform.quality=true", f"-Pplatform.quality.ignoreFailures={ignore}"]
        if checkstyle:
            args.append(f"-Pplatform.checkstyle.config={checkstyle}")
    return ["./gradlew", *args, *tasks, *shlex.split(job.get("build-args", ""))]


@runner(JAVA_CI)
def java(job: Job) -> None:
    need("java")
    fail = "false" if job.get("quality-mode") == "warning" else "true"
    checkstyle = ROOT / "configs/java/checkstyle.xml" if job.get("checkstyle-config", "platform") == "platform" else None
    if job.get("build-tool", "maven") == "maven":
        run(_maven_command(job, checkstyle, fail), cwd=job.wd, label="Build, test & analyse (Maven)")
    else:
        run(_gradle_command(job, checkstyle, fail), cwd=job.wd, label="Build, test & analyse (Gradle)")
    if job.get("run-tests", True):
        rel = job.inputs["working-directory"].rstrip("/")
        coverage_gate([f"{rel}/**/target/site/jacoco/jacoco.xml", f"{rel}/**/build/reports/jacoco/test/jacocoTestReport.xml"],
                      job.get("coverage-threshold"))
    if job.get("run-quality", True):
        run([PY, SCRIPTS / "quality_report.py", "--base", job.wd, "--mode", job.get("quality-mode", "blocking")],
            label="Static analysis summary")


# ------------------------------------------------------------------ python-ci.yml
PY_TOOL_MODULES = {"ruff": "ruff", "mypy": "mypy", "pytest": "pytest", "pytest-cov": "pytest_cov", "build": "build"}


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def _python_venv(job: Job) -> tuple[Path, dict[str, str]]:
    interpreter = os.environ.get("LOCAL_CI_PYTHON", "python3")
    need(interpreter)
    venv = OUT / "venvs" / job.name
    if not (venv / "bin" / "python").exists():
        run([interpreter, "-m", "venv", venv], label="Create virtualenv")
    env = {"PATH": f"{venv / 'bin'}{os.pathsep}{os.environ['PATH']}", "VIRTUAL_ENV": str(venv)}
    return venv / "bin" / "python", env


def _python_install(job: Job, vpy: Path) -> None:
    run([vpy, "-m", "pip", "install", "-q", "--upgrade", "pip"], label="Upgrade pip")
    for req in job.get("requirements-files", "").split():
        if (job.wd / req).exists():
            run([vpy, "-m", "pip", "install", "-q", "-r", req], cwd=job.wd, label=f"Install {req}")
    pins = {line.split("==")[0]: line.strip()
            for line in (ROOT / "configs/python/tool-requirements.txt").read_text().splitlines()
            if "==" in line and not line.startswith("#")}
    wanted = ["ruff", "mypy", "pytest", "pytest-cov"] + (["build"] if job.get("build-package") else [])
    missing = [pins[t] for t in wanted
               if subprocess.run([vpy, "-c", f"import {PY_TOOL_MODULES[t]}"], capture_output=True).returncode != 0]
    if missing:
        run([vpy, "-m", "pip", "install", "-q", *missing], label="Install platform tools")


def _python_configs(wd: Path) -> tuple[list[Arg], list[Arg]]:
    """Platform ruff/mypy configs, used only when the project has none."""
    pyproject = _read(wd / "pyproject.toml")
    has_ruff = (wd / "ruff.toml").exists() or (wd / ".ruff.toml").exists() or "[tool.ruff" in pyproject
    has_mypy = any((wd / f).exists() for f in ("mypy.ini", ".mypy.ini")) or "[tool.mypy" in pyproject \
        or "[mypy" in _read(wd / "setup.cfg")
    ruff: list[Arg] = [] if has_ruff else ["--config", ROOT / "configs/python/ruff.toml"]
    mypy: list[Arg] = [] if has_mypy else ["--config-file", ROOT / "configs/python/mypy.ini"]
    return ruff, mypy


def _python_quality(job: Job, vpy: Path, env: dict[str, str]) -> None:
    ruff_cfg, mypy_cfg = _python_configs(job.wd)
    if job.get("run-lint", True):
        run([vpy, "-m", "ruff", "check", *ruff_cfg, "."], cwd=job.wd, env=env, label="Lint (Ruff)")
    formatter = job.get("format-check", "ruff")
    if formatter == "ruff":
        run([vpy, "-m", "ruff", "format", "--check", "--diff", *ruff_cfg, "."], cwd=job.wd, env=env, label=FORMAT_CHECK)
    elif formatter == "black":
        run([vpy, "-m", "black", "--check", "--diff", "."], cwd=job.wd, env=env, label=FORMAT_CHECK)
    if job.get("run-type-check", True):
        run([vpy, "-m", "mypy", *mypy_cfg, *job.get("mypy-targets", ".").split()], cwd=job.wd, env=env, label="Type check (mypy)")


def _python_tests(job: Job, vpy: Path, env: dict[str, str]) -> None:
    if job.get("run-tests", True):
        (job.wd / "reports").mkdir(exist_ok=True)
        run([vpy, "-m", "pytest", *job.get("test-path", "tests").split(), *shlex.split(job.get("test-args", "")),
             "--junitxml=reports/junit.xml", f"--cov={job.get('coverage-source', '.')}",
             "--cov-report=xml:reports/coverage.xml", "--cov-report=term-missing"], cwd=job.wd, env=env, label="Unit tests (pytest)")
    if job.get("run-integration-tests"):
        run(["bash", "-c", job.get("integration-test-command", "pytest -m integration")], cwd=job.wd, env=env,
            label="Integration tests")
    if job.get("run-tests", True):
        coverage_gate([f"{job.inputs['working-directory']}/reports/coverage.xml"], job.get("coverage-threshold"))


@runner(PYTHON_CI)
def python(job: Job) -> None:
    vpy, env = _python_venv(job)
    _python_install(job, vpy)
    _python_quality(job, vpy, env)
    _python_tests(job, vpy, env)
    if job.get("build-package"):
        run([vpy, "-m", "build", "--outdir", OUT / "dist" / job.name, "."], cwd=job.wd, env=env, label="Build wheel and sdist")


# ------------------------------------------------------------------ dotnet-ci.yml
def _dotnet_tests(job: Job, target: list[str], conf: str) -> None:
    results = OUT / "dotnet" / job.name / "TestResults"
    shutil.rmtree(results, ignore_errors=True)
    test: list[Arg] = ["dotnet", "test", *target, "-c", conf, "--no-build", "--logger", "trx", "--results-directory", results,
                       "--collect", "XPlat Code Coverage"]
    if job.get("test-filter"):
        test += ["--filter", job.get("test-filter")]
    run(test, cwd=job.wd, label="Unit tests")
    if job.get("run-integration-tests"):
        run(["dotnet", "test", *target, "-c", conf, "--no-build", "--logger", "trx", "--results-directory", results / "integration",
             "--filter", job.get("integration-test-filter", "Category=Integration")], cwd=job.wd, label="Integration tests")
    coverage_gate([str(results / "**" / "coverage.cobertura.xml")], job.get("coverage-threshold"))


@runner(DOTNET_CI)
def dotnet(job: Job) -> None:
    need("dotnet")
    target = [job.get("project")] if job.get("project") else []
    conf = job.get("configuration", "Release")
    run(["dotnet", "restore", *target], cwd=job.wd, label="Restore")
    build = ["dotnet", "build", *target, "-c", conf, "--no-restore", "-p:ContinuousIntegrationBuild=true", "-p:EnableNETAnalyzers=true"]
    if job.get("treat-warnings-as-errors"):
        build.append("-warnaserror")
    run(build, cwd=job.wd, label="Build (analyzers enabled)")
    if job.get("format-check", True):
        run(["dotnet", "format", *target, "--verify-no-changes", "--no-restore", "--verbosity", "minimal"], cwd=job.wd,
            label=f"{FORMAT_CHECK} (dotnet format)")
    if job.get("run-tests", True):
        _dotnet_tests(job, target, conf)
    if job.get("publish-project"):
        run(["dotnet", "publish", job.get("publish-project"), "-c", conf, "--no-build", "-o", OUT / "dotnet" / job.name / "publish"],
            cwd=job.wd, label="Publish")


# ------------------------------------------------------------------ nodejs-ci.yml / frontend-ci.yml
NODE_INSTALL = {"npm": ["npm", "ci", "--no-audit", "--no-fund"], "pnpm": ["pnpm", "install", "--frozen-lockfile"],
                "yarn": ["yarn", "install", "--immutable"]}


def _package_manager(job: Job) -> str:
    pm = job.get("package-manager", "auto")
    if pm != "auto":
        return pm
    if (job.wd / "pnpm-lock.yaml").exists():
        return "pnpm"
    if (job.wd / "yarn.lock").exists():
        return "yarn"
    return "npm"


def node_task(job: Job, pm: str, label: str, script: str, mode: str, *extra: str) -> None:
    run(["bash", SCRIPTS / "node_task.sh", label, script, mode, *extra], cwd=job.wd, env={"PM": pm}, label=label)


def _node_e2e(job: Job, pm: str) -> None:
    if job.skip_e2e:
        print("\n--- E2E tests: skipped (--skip-e2e)")
        return
    run(["npx", "--no-install", "playwright", "install", *job.get("playwright-browsers", "chromium").split()], cwd=job.wd,
        label="Install Playwright browsers")
    run(["bash", SCRIPTS / "node_task.sh", "E2E tests", job.get("e2e-script", "test:e2e"), "required"], cwd=job.wd,
        env={"PM": pm, "CI": "true"}, label="E2E tests")


@runner(NODEJS_CI, FRONTEND_CI)
def node(job: Job) -> None:
    frontend = job.workflow == FRONTEND_CI
    pm = _package_manager(job)
    need("node", pm)
    run(NODE_INSTALL[pm], cwd=job.wd, label="Install dependencies")
    node_task(job, pm, "Lint", job.get("lint-script", "lint"), job.get("lint", "auto"))
    node_task(job, pm, FORMAT_CHECK, job.get("format-script", "format:check"), job.get("format-check", "auto"))
    node_task(job, pm, "Type check", job.get("typecheck-script", "typecheck"), job.get("typecheck", "auto"))
    node_task(job, pm, "Unit tests", job.get("test-script", "test"), job.get("test", "auto"), *shlex.split(job.get("test-args", "")))
    coverage_gate([f"{job.inputs['working-directory']}/{job.get('coverage-file', 'coverage/lcov.info')}"], job.get("coverage-threshold"))
    node_task(job, pm, "Build", job.get("build-script", "build"), "required" if frontend else job.get("build", "auto"))
    if job.get("npm-pack"):
        dest = OUT / "packages" / job.name
        dest.mkdir(parents=True, exist_ok=True)
        run(["npm", "pack", "--pack-destination", dest], cwd=job.wd, label="npm pack")
    if frontend and job.get("run-e2e"):
        _node_e2e(job, pm)


# ------------------------------------------------------------------ docker-build.yml
def _build_args(job: Job) -> list[str]:
    out = [a for line in job.get("build-args", "").splitlines() if line.strip() for a in ("--build-arg", line.strip())]
    if job.get("target"):
        out += ["--target", job.get("target")]
    return out


def _java_artifacts(wd: Path, dest: Path) -> list[Path]:
    patterns = ("**/target/*.jar", "**/target/*.war", "**/build/libs/*.jar", "**/build/libs/*.war")
    skip = re.compile(r"(-sources|-javadoc|-plain)\.jar$|^original-")
    return [p for pattern in patterns for p in wd.glob(pattern) if not skip.search(p.name) and dest not in p.parents]


def stage_java_artifact(artifact: str, dest: Path, jobs: Jobs) -> None:
    """Recreate what docker-build.yml downloads: the producing java-ci job's
    JAR/WAR files, flat, in artifact-path."""
    producer = next((n for n, j in jobs.items() if j["with"].get("artifact-name") == artifact and j["workflow"] == JAVA_CI), None)
    if producer is None:
        raise Failed(f"no java-ci job in self-test.yml produces artifact {artifact!r}")
    wd = ROOT / jobs[producer]["with"]["working-directory"]
    jars = _java_artifacts(wd, dest)
    if not jars:
        print(f"\n--- {artifact}: no JAR yet, running {producer} first")
        java(Job(producer, JAVA_CI, inputs_for(jobs[producer]), jobs))
        jars = _java_artifacts(wd, dest)
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    for jar in jars:
        shutil.copy2(jar, dest / jar.name)
        print(f"Staged {jar.relative_to(ROOT)} -> {dest.relative_to(ROOT)}/")


@runner(DOCKER_BUILD)
def image(job: Job) -> None:
    need("docker")
    context = ROOT / job.inputs["context"]
    dockerfile = ROOT / job.get("dockerfile") if job.get("dockerfile") else context / "Dockerfile"
    if job.get("artifact-name"):
        stage_java_artifact(job.get("artifact-name"), ROOT / job.get("artifact-path", "build-artifact"), job.jobs)
    tag = f"local-ci/{job.name}:latest"
    run(["docker", "build", "-t", tag, "-f", dockerfile, *_build_args(job), context], label="Build image")
    if not job.get("scan", True):
        return
    report = OUT / "reports" / f"trivy-image-{job.name}.json"
    args = ["image", "--quiet", "--scanners", "vuln", "--format", "json", "--exit-code", "0"]
    if job.get("ignore-unfixed", True):
        args.append("--ignore-unfixed")
    run([*trivy_command("/var/run/docker.sock:/var/run/docker.sock"), *args, tag], label="Scan image (Trivy)", stdout_to=report)
    security_gate("trivy", report, f"Trivy image ({job.name})", job.get("fail-on", DEFAULT_FAIL_ON))


# ------------------------------------------------------------------ security (platform-security.yml)
def _gitleaks(reports: Path, mode: str) -> None:
    sarif = reports / "gitleaks.sarif"
    args = ["git", "--redact", "--no-banner", "--report-format", "sarif", "--exit-code", "0", "--config", ".gitleaks.toml"]
    if shutil.which("gitleaks"):
        cmd = ["gitleaks", *args, "--report-path", str(sarif), "."]
    elif shutil.which("docker"):
        cmd = ["docker", "run", "--rm", "-v", f"{ROOT}:/repo", "-w", "/repo",
               "-e", "GIT_CONFIG_COUNT=1", "-e", "GIT_CONFIG_KEY_0=safe.directory", "-e", "GIT_CONFIG_VALUE_0=*",
               f"zricethezav/gitleaks:v{tool_version('gitleaks')}", *args, "--report-path", f"/repo/{sarif.relative_to(ROOT)}", "."]
    else:
        raise Missing("gitleaks or docker")
    run(cmd, label="Secrets (Gitleaks)")
    security_gate("gitleaks", sarif, "Secrets (Gitleaks)", "CRITICAL", mode)


def _semgrep_binary() -> Path:
    """The Semgrep version semgrep-scan pins, in its own virtualenv."""
    spec = find_key(load_yaml(ROOT / "actions/semgrep-scan/action.yml"), "semgrep-version") or {}
    version = str(spec.get("default", ""))
    venv = OUT / "venvs" / "semgrep"
    semgrep = venv / "bin" / "semgrep"
    installed = subprocess.run([semgrep, "--version"], capture_output=True, text=True).stdout.strip() if semgrep.exists() else ""
    if not version or installed != version:
        run([os.environ.get("LOCAL_CI_PYTHON", "python3"), "-m", "venv", venv], label="Create Semgrep virtualenv")
        run([venv / "bin" / "pip", "install", "-q", f"semgrep=={version}" if version else "semgrep"], label=f"Install Semgrep {version}")
    return semgrep


def _semgrep(inp: dict[str, Any], reports: Path, fail_on: str, mode: str) -> None:
    args = [a for c in (inp.get("semgrep-config") or "p/default").split() for a in ("--config", c)]
    args += [a for r in (inp.get("semgrep-exclude-rules") or "").split() for a in ("--exclude-rule", r)]
    out = reports / "semgrep.json"
    run([_semgrep_binary(), "scan", *args, "--metrics=off", "--disable-version-check", "--quiet", f"--json-output={out}",
         inp.get("working-directory") or "."], label="SAST (Semgrep)")
    security_gate("semgrep", out, "SAST (Semgrep)", fail_on, mode)


def _trivy_fs(inp: dict[str, Any], reports: Path, fail_on: str, mode: str) -> None:
    src = snapshot()
    out = reports / "trivy-fs.json"
    args = ["fs", "--quiet", "--scanners", "vuln,misconfig", "--ignore-unfixed", "--format", "json", "--exit-code", "0"]
    if inp.get("trivy-skip-dirs"):
        args += ["--skip-dirs", inp["trivy-skip-dirs"]]
    if shutil.which("trivy"):
        base, target = ["trivy", *args], str(src)
    else:
        # Share the local Maven cache so parent POMs/BOMs resolve without Maven
        # Central (which rate-limits with HTTP 429); a local trivy reads ~/.m2 itself.
        m2 = Path.home() / ".m2"
        mounts = [f"{src}:/src:ro", *([f"{m2}:/root/.m2:ro"] if m2.is_dir() else [])]
        base, target = [*trivy_command(*mounts), *args], "/src"
    offline = inp.get("trivy-offline-scan") or "auto"
    try:
        run([*base, *(["--offline-scan"] if offline == "true" else []), target], cwd=src, label="Dependencies & IaC (Trivy)",
            stdout_to=out)
    except Failed:
        if offline != "auto":
            raise
        print("::warning::Online Trivy scan failed; retrying offline (dependencies only declared in remote parents may be missed).")
        run([*base, "--offline-scan", target], cwd=src, label="Dependencies & IaC (Trivy, offline)", stdout_to=out)
    security_gate("trivy", out, "Trivy (fs)", fail_on, mode)


def security() -> None:
    """platform-security.yml -> security-scan.yml: Gitleaks, Semgrep, Trivy fs."""
    inp = workflow_defaults(SECURITY_SCAN)
    inp.update(load_yaml(WORKFLOWS / PLATFORM_SECURITY)["jobs"]["scan"].get("with") or {})
    reports = OUT / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    mode = inp.get("mode") or "blocking"
    fail_on = inp.get("fail-on") or DEFAULT_FAIL_ON
    if inp.get("gitleaks", True):
        _gitleaks(reports, mode)
    if inp.get("semgrep", True):
        _semgrep(inp, reports, fail_on, mode)
    if inp.get("trivy-fs", True):
        _trivy_fs(inp, reports, fail_on, mode)
    print("\n--- CodeQL and dependency review run on GitHub only (not available locally).")


# ------------------------------------------------------------------ actionlint
# install_tool.sh pins actionlint for Linux runners; these add macOS so
# `make setup` can install the same version on a laptop. Keep the version and
# Linux hashes equal to install_tool.sh (tests/unit/test_local_ci.py checks it).
ACTIONLINT_VERSION = "1.7.12"
ACTIONLINT_SHA256 = {
    ("darwin", "amd64"): "5b44c3bc2255115c9b69e30efc0fecdf498fdb63c5d58e17084fd5f16324c644",
    ("darwin", "arm64"): "aba9ced2dee8d27fecca3dc7feb1a7f9a52caefa1eb46f3271ea66b6e0e6953f",
    ("linux", "amd64"): "8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8",
    ("linux", "arm64"): "325e971b6ba9bfa504672e29be93c24981eeb1c07576d730e9f7c8805afff0c6",
}
ARCH_NAMES = {"x86_64": "amd64", "amd64": "amd64", "arm64": "arm64", "aarch64": "arm64"}


def _download(url: str) -> bytes:
    print(f"Downloading {url}")
    if shutil.which("curl"):
        # curl uses the OS certificate store (python.org builds on macOS may not).
        return subprocess.run(["curl", "-fsSL", "--retry", "3", url], capture_output=True, check=True).stdout
    with urllib.request.urlopen(url, timeout=60) as resp:  # noqa: S310 - fixed https URL
        return resp.read()


def install_actionlint(dest_dir: Path) -> int:
    """Download the pinned actionlint for this OS/CPU, verify its SHA-256 and
    install it into dest_dir (the project venv's bin/)."""
    system = platform.system().lower()
    arch = ARCH_NAMES.get(platform.machine().lower(), platform.machine().lower())
    sha = ACTIONLINT_SHA256.get((system, arch))
    if sha is None:
        print(f"No pinned actionlint build for {system}/{arch}; install it yourself "
              "(go install github.com/rhysd/actionlint/cmd/actionlint@latest).", file=sys.stderr)
        return 1
    target = dest_dir / "actionlint"
    if target.exists():
        current = subprocess.run([target, "-version"], capture_output=True, text=True).stdout.split()
        if current and current[0] == ACTIONLINT_VERSION:
            print(f"actionlint {ACTIONLINT_VERSION} already installed: {target}")
            return 0
    name = f"actionlint_{ACTIONLINT_VERSION}_{system}_{arch}.tar.gz"
    data = _download(f"https://github.com/rhysd/actionlint/releases/download/v{ACTIONLINT_VERSION}/{name}")
    digest = hashlib.sha256(data).hexdigest()
    if digest != sha:
        print(f"Checksum mismatch for {name}: expected {sha}, got {digest}. Not installed.", file=sys.stderr)
        return 1
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        binary = tar.extractfile(tar.getmember("actionlint"))
        if binary is None:
            print(f"{name} has no actionlint binary. Not installed.", file=sys.stderr)
            return 1
        dest_dir.mkdir(parents=True, exist_ok=True)
        target.write_bytes(binary.read())
    target.chmod(0o755)
    print(f"Installed actionlint {ACTIONLINT_VERSION} (sha256 verified) -> {target}")
    return 0


# ------------------------------------------------------------------ doctor
DOCTOR_TOOLS = {
    "static checks": ["yamllint", "actionlint", "zizmor", "shellcheck", "npx"],
    "Java examples": ["java", "mvn"],
    "Python examples": [os.environ.get("LOCAL_CI_PYTHON", "python3")],
    ".NET examples": ["dotnet"],
    "Node/React examples": ["node", "npm"],
    "images + scans": ["docker", "trivy", "gitleaks"],
}
DOCKER_FALLBACK = {"trivy", "gitleaks"}


def _tool_status(tool: str) -> str:
    path = shutil.which(tool)
    if path:
        return path
    if tool in DOCKER_FALLBACK and shutil.which("docker"):
        return "via docker"
    return "MISSING"


def doctor() -> int:
    worst = 0
    for area, names in DOCTOR_TOOLS.items():
        print(f"{area}:")
        for name in names:
            status = _tool_status(name)
            worst = 1 if status == "MISSING" else worst
            print(f"  {name:<12} {status}")
    try:
        import pytest  # noqa: F401
        print("python modules:\n  pytest, pyyaml  ok")
    except ImportError:
        print("python modules:\n  pytest         MISSING (make setup)")
        worst = 1
    return worst


# ------------------------------------------------------------------ main
Result = tuple[str, str, str]


def run_jobs(selected: list[str], jobs: Jobs, allow_missing: bool, skip_e2e: bool) -> list[Result]:
    results: list[Result] = []
    for name in selected:
        spec = jobs[name]
        print(f"\n{'=' * 72}\n{name}  ({spec['workflow']})\n{'=' * 72}", flush=True)
        fn = RUNNERS.get(spec["workflow"])
        if fn is None:
            results.append((name, "FAILED", f"no local runner for {spec['workflow']}"))
            continue
        results.append(_run_one(name, fn, Job(name, spec["workflow"], inputs_for(spec), jobs, skip_e2e), allow_missing))
    return results


def _run_one(name: str, fn: Callable[[Job], None], job: Job, allow_missing: bool) -> Result:
    try:
        fn(job)
        return (name, "PASSED", "")
    except Missing as exc:
        return (name, "SKIPPED" if allow_missing else "FAILED", f"missing tool: {exc}")
    except Failed as exc:
        return (name, "FAILED", f"step failed: {exc}")


def report(results: list[Result]) -> int:
    print(f"\n{'=' * 72}\nLocal CI summary\n{'=' * 72}")
    for name, status, detail in results:
        print(f"  {status:<8} {name:<22} {detail}")
    failed = [r for r in results if r[1] == "FAILED"]
    print(f"\n{len(results) - len(failed)} of {len(results)} job(s) passed or skipped.")
    return 1 if failed else 0


def _cmd_list(jobs: Jobs) -> int:
    for name, job in jobs.items():
        print(f"  {name:<22} {job['workflow']:<18} {job['with'].get('working-directory') or job['with'].get('context', '')}")
    return 0


def _cmd_security(allow_missing: bool) -> int:
    def scan(_job: Job) -> None:
        security()
    return report([_run_one("platform-security", scan, Job("platform-security", PLATFORM_SECURITY, {}), allow_missing)])


def _select(command: str, only: str, jobs: Jobs) -> list[str]:
    """Jobs to run; raises KeyError naming unknown --only entries."""
    if only:
        names = [n.strip() for n in only.split(",") if n.strip()]
        unknown = [n for n in names if n not in jobs]
        if unknown:
            raise KeyError(", ".join(unknown))
        return names
    want_images = command == "images"
    return [n for n, j in jobs.items() if (j["workflow"] == DOCKER_BUILD) == want_images]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["list", "projects", "images", "security", "doctor", "install-actionlint"])
    ap.add_argument("--only", default="", help="comma separated self-test job names")
    ap.add_argument("--skip-e2e", action="store_true", help="skip Playwright end-to-end tests")
    ap.add_argument("--allow-missing", action="store_true", help="report jobs whose tools are missing as SKIPPED, not FAILED")
    args = ap.parse_args(argv)

    simple: dict[str, Callable[[], int]] = {
        "install-actionlint": lambda: install_actionlint(Path(sys.executable).parent),
        "doctor": doctor,
        "list": lambda: _cmd_list(self_test_jobs()),
        "security": lambda: _cmd_security(args.allow_missing),
    }
    if args.command in simple:
        return simple[args.command]()
    jobs = self_test_jobs()
    try:
        selected = _select(args.command, args.only, jobs)
    except KeyError as exc:
        print(f"Unknown job(s): {exc.args[0]}. Run: python3 scripts/local_ci.py list", file=sys.stderr)
        return 2
    return report(run_jobs(selected, jobs, args.allow_missing, args.skip_e2e))


if __name__ == "__main__":
    sys.exit(main())
