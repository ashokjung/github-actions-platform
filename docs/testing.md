# How the platform is tested

## Test layers

| Layer | Workflow | Runs on | What it proves |
|---|---|---|---|
| Static | `validate-platform.yml` | every PR/push | YAML valid (yamllint), workflow semantics + embedded shell (actionlint + shellcheck), Actions security (zizmor), SHA pinning, shellcheck of scripts, Markdown lint, generated reference is current |
| Unit | `validate-platform.yml` → `tests/unit` | every PR/push | coverage parsing/merging/gating, security gate normalisation, input validation, change detection, pin checker, test/quality/summary reports |
| Contract | `tests/unit/test_workflow_contracts.py` | every PR/push | every call from workflows, templates and samples passes only declared inputs with the right types, all required inputs, only declared secrets, and grants the permissions the called workflow needs; every composite action use matches its interface; hygiene rules (`permissions: {}`, timeouts, no `${{ }}` in `run:`, `persist-credentials: false`, no `pull_request_target`, no `secrets: inherit`) |
| Shell scripts | `tests/unit/test_shell_scripts.py` | every PR/push | `node_task.sh` modes (auto/required/off, missing script, failure propagation, argument forwarding), `install_tool.sh` (unknown tool/arch, checksum pinning, cache reuse), `bootstrap.sh` (all placeholders replaced, custom repo name, invalid usernames rejected) |
| Composite actions | `test-actions.yml` | PRs touching actions/scripts/configs | each action from **this commit**, including negative tests that must fail: invalid inputs, coverage below threshold, missing report, a planted secret, a vulnerable dependency (lodash 4.17.15), a SAST finding, a missing lockfile |
| Integration | `self-test.yml` | PRs, main, weekly | every reusable workflow against real example apps: Spring Boot (Maven), Gradle library, FastAPI, ASP.NET Core, Express, React + Playwright, Docker build + scan — plus the four consumer samples in `samples/` (Java with build-once image, .NET, Python with unit + integration split, Node) |
| Dogfooding | `platform-security.yml` | PRs, main, daily | the security workflow scanning the platform itself |
| Release | `release-platform.yml` | tags | re-runs static + action tests on the tagged commit |

## Verification performed while building this version

Executed in the authoring environment (Linux, Python 3.13, Node 22, JDK 21):

| Check | Result |
|---|---|
| `yamllint --strict .` | pass |
| `actionlint` 1.7.12 (with shellcheck) on all workflows and actions | pass |
| actionlint "deep" mode: platform references rewritten to local paths and templates copied into `.github/workflows`, so every reusable-workflow call and composite-action input was type-checked | pass |
| `zizmor` 1.33.1 (offline, default persona) | no findings |
| `scripts/check_pinned_actions.py` | 0 unpinned references |
| `shellcheck scripts/*.sh` | pass |
| `pytest tests/unit` (unit + contract + shell-script tests) | 318 passed, 3 skipped (non-reusable workflows) |
| `scripts/install_tool.sh` for trivy and syft | downloaded, sha256 verified |
| Gitleaks 8.30.1: planted token detected, clean dir passes, gate exit codes | as expected |
| Semgrep 1.190.0 with fixture rules: finding blocks, gate exit code 1 | as expected |
| Syft 1.58.0 SBOM of `examples/python-fastapi` | 9 packages |
| `examples/python-fastapi`: ruff check, ruff format --check, mypy, pytest (100% coverage), `python -m build` | pass |
| `examples/nodejs-api`: eslint, prettier, vitest + coverage (100% lines) | pass |
| `samples/python-service`: ruff, mypy, pytest unit (100% coverage) and integration marker split | pass |
| `samples/node-service`: eslint, prettier, vitest + coverage (100% lines) | pass |
| `samples/java-service` Checkstyle 9.3 with platform rules | clean |
| `examples/react-app`: oxlint, prettier, `tsc -b`, vitest + coverage, `vite build` | pass |
| `configs/java/checkstyle.xml` with Checkstyle 9.3 and 10.26.1 on both Java examples (and a negative fixture) | clean / violations detected |
| `configs/java/platform.init.gradle` applied to `examples/java-gradle` (Gradle 8.14) | jacoco + checkstyle tasks registered |
| `javac` of `examples/java-gradle` sources | pass |
| Composite action run-steps executed locally (node package-manager detection incl. missing lockfile; Java build-command resolution; Maven/Gradle argument construction) | as expected |

**Not executed** (no network access to the required hosts, or requires
GitHub itself) — these are covered by `self-test.yml` / `test-actions.yml` on
the first real run and must be confirmed there:

* Maven/Gradle builds of the Java examples and `samples/java-service` (Maven Central unavailable), so
  the pinned JaCoCo/SpotBugs/PMD/Checkstyle plugin versions are unverified;
  Spring Boot 4.2.1 starter names were checked against the Spring Boot source.
* .NET restore/build/test of `examples/dotnet-api` and `samples/dotnet-service` (no .NET SDK / NuGet access).
* Trivy scans (vulnerability DB download blocked) — the JSON parser is unit
  tested with Trivy-shaped fixtures.
* Helm (`get.helm.sh` blocked) — the chart was not rendered.
* Anything that needs GitHub: workflow_call wiring at runtime, CodeQL, SARIF
  upload, GHCR push, attestations, environments, deployments.

Treat the first green `self-test.yml` run on your account as the platform's
acceptance evidence, and keep its run URL in the release notes of `v1.0.0`.

## Running the checks locally

Everything runs through the `Makefile` at the repository root:

```bash
make setup        # once: .platformvenv with pytest, PyYAML, yamllint, zizmor, shellcheck
                  # and actionlint (pinned version, sha256-verified download)
make doctor       # which toolchains (Java, .NET, Node, Docker ...) are available

make check        # before every push (~1 min): static checks + unit tests
make all          # everything that can run locally (~15 min the first time)
```

| Target | Mirrors | What it runs |
|---|---|---|
| `make check` / `make validate` | `validate-platform.yml` | yamllint, actionlint + shellcheck, zizmor, pin policy, shellcheck, generated-docs check, Markdown lint, `pytest tests/unit` (unit, contract and shell-script tests) |
| `make projects` | `self-test.yml` | every example and sample, with the inputs `self-test.yml` gives them: Maven/Gradle + JaCoCo + Checkstyle/SpotBugs, Ruff + mypy + pytest, `dotnet build/format/test`, npm lint/format/typecheck/test/build/pack, Playwright, and each coverage gate |
| `make project JOB=<name>` | one `self-test.yml` job | e.g. `JOB=sample-java`; `make list` shows the names |
| `make images` | `docker-build.yml` jobs in `self-test.yml` | image build (with the CI-built JAR for build-once images) and the Trivy gate |
| `make security` | `platform-security.yml` | Gitleaks, Semgrep (same rulesets and exclusions) and a Trivy filesystem scan of what a checkout of your working tree contains |
| `make all` | all of the above | |

The projects and scans are driven by `scripts/local_ci.py`, which reads the
jobs from `self-test.yml` and the defaults from each reusable workflow, so a
threshold or input changed there is picked up locally too. Pass options with
`ARGS`: `--skip-e2e` skips Playwright, `--allow-missing` reports a job whose
toolchain is not installed as SKIPPED instead of failing. Trivy and Gitleaks
run from their pinned Docker images when the binaries are not installed.
Reports, virtualenvs and packages go to `.local-ci/`; `make clean` removes
them and the examples' build output.

zizmor ends with `No findings to report. Good job! (1 ignored)`: the one
ignored finding is the reviewed `# zizmor: ignore[github-env]` in
`actions/platform-context`, which exports the runner-controlled
`PLATFORM_ROOT` for later steps. It is not an error.

`make install-hook` adds a git pre-push hook that runs `make check`
(`HOOK_TARGET=all` for everything; skip once with `git push --no-verify`).

Not reproducible locally: CodeQL, dependency review, SARIF upload, registry
pushes, attestations and anything else that needs GitHub itself. The local
Java and Python versions are whatever is installed, which may differ from
the versions CI pins.

## Adding tests

* New script logic → unit test in `tests/unit/` (fixtures in `tests/fixtures/`).
* New input/secret/permission → nothing to add: the contract tests check every
  caller (templates, samples, self-test) against the new interface automatically.
* New composite action → a positive and a negative case in `test-actions.yml`.
* New reusable workflow or language → an example in `examples/` and a job in
  `self-test.yml`.
