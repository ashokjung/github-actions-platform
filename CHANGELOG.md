# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/) (see [docs/versioning.md](docs/versioning.md)).

## [Unreleased]

## [1.2.2] - 2026-12-22

### Fixed

- `dotnet-ci.yml` and `nodejs-ci.yml` staged publish output and npm packages
  in dot-directories (`.platform-out/`, `.platform-pack/`), which
  `upload-artifact` skips as hidden, so the upload failed with "No files were
  found". They now use `$RUNNER_TEMP/platform-out` and `$RUNNER_TEMP/platform-pack`.
- `java-ci.yml` uploads the default JAR/WAR artifact flat. It used to keep the
  `target/` (or `build/libs/`) directory, so `docker-build.yml` downloaded
  `build-artifact/target/*.jar` and `COPY build-artifact/*.jar` failed.
- React example: the Playwright preview server binds to `127.0.0.1`
  (`localhost` can resolve to IPv6 only on Ubuntu runners, so the E2E job timed
  out waiting for it).
- Platform CI: yamllint errors in `zizmor.yml` and `setup-java-project`; the
  pin check now allows the `your-github-username` placeholder used by samples
  and templates; the coverage fixtures (hidden by the `coverage/` ignore rule)
  are committed; the Semgrep action test scans copies of its fixtures, which
  `.semgrepignore` excluded; Prettier formatting of two READMEs.

## [1.2.1] - 2026-12-22

### Fixed

- `scripts/bootstrap.sh` runs on the bash 3.2 that ships with macOS (no
  `mapfile`), and also replaces the owner the copied repository's workflows
  point at (references, CODEOWNERS, `zizmor.yml`, pin-policy allow list), not
  only the `your-github-username` placeholder. LICENSE is left unchanged.
- Unit tests: the pin-policy test accepts the owner the workflows are
  bootstrapped to; the `install_tool.sh` cache test is skipped off Linux.
- `docs/security.md` used `you/` instead of the placeholder owner.

## [1.2.0] - 2026-12-22

### Added

- `semgrep-scan`: `exclude-rules` input (space-separated rule IDs, passed as
  `--exclude-rule`); `security-scan.yml` exposes it as `semgrep-exclude-rules`.
  The platform's own scan excludes `github-actions-mutable-action-tag`, since
  its workflows call its actions at `@v1` on purpose. Third-party actions
  remain SHA-pinned.
- Dependabot `cooldown: { default-days: 7 }` in the platform and sample
  `dependabot.yml` files.

### Removed

- 63 accidental duplicate files (`* 2.*` copies) under `samples/` and
  `tests/fixtures/`.

## [1.1.4] - 2026-12-22

### Security

- Report XML (JUnit, TRX, JaCoCo, Cobertura, Checkstyle, SpotBugs, PMD) is
  parsed through the new `scripts/safe_xml.py`, which rejects entity
  declarations (XXE, entity-expansion bombs) and uses `defusedxml` when
  installed. Fixes Semgrep `use-defused-xml-parse` in `coverage_check.py`,
  `quality_report.py` and `test_report.py`.

## [1.1.3] - 2026-12-22

### Added

- `trivy-scan`: `offline-scan` input (`auto` | `true` | `false`, default
  `auto`) and `offline` output. `auto` retries once with `--offline-scan` when
  the online scan fails, e.g. on Maven Central HTTP 429 rate limits.
  `security-scan.yml` exposes it as `trivy-offline-scan`.

## [1.1.2] - 2026-12-22

### Fixed

- `scripts/validate_input.py` and `scripts/validate-workflow.sh` renamed to
  `validate_inputs.py` and `validate-workflows.sh`, the names the actions and
  docs use. `platform-context`, `validate-inputs` and the `setup-*-project`
  actions failed at `v1.1.1`.

## [1.1.1] - 2026-12-22

Includes the changes first tagged in 1.1.0.

### Changed

- **Docker Hub is now the default registry** of `docker-build.yml`
  (`registry: dockerhub`). Samples and templates pass `DOCKERHUB_USERNAME` /
  `DOCKERHUB_TOKEN`. `registry: ghcr` keeps the previous behaviour.
- Pull requests from branches of the same repository now push scanned images
  tagged `pr-<number>` and `sha-<commit>` (new input `push-pull-requests`,
  default `true`). Fork and Dependabot PRs remain build + scan only.
- The SHA tag is now `sha-<full commit sha>`.
- Registry login happens before the build (higher Docker Hub pull rate limit).
- A merge with push enabled but missing registry credentials now fails instead
  of skipping the push.

### Added

- `scripts/image_plan.py` (push/login/attestation decision) with unit tests.
- `docs/docker-hub.md` setup guide.

- `samples/`: complete consumer repositories for Java (Spring Boot, build-once
  image, Helm deploy), C# (ASP.NET Core), Python (FastAPI) and Node.js
  (Express), each with tests, Dockerfile, pipeline, nightly security scan and
  Dependabot; all four run in `self-test.yml`.
- Contract tests for every caller/interface pair and workflow hygiene rules
  (`tests/unit/test_workflow_contracts.py`).
- Tests for the Bash helpers (`tests/unit/test_shell_scripts.py`).

### Fixed

- Missing `timeout-minutes` on the security plan job and the monorepo template's
  change-detection job (found by the new contract tests).

## [1.0.0] - 2026-12-21

### Added

- Reusable workflows: `java-ci`, `dotnet-ci`, `python-ci`, `nodejs-ci`,
  `frontend-ci`, `security-scan`, `docker-build`, `release`, `deploy-helm`.
- 18 composite actions: language setup (Java, Python, Node.js, .NET), secret
  scan (Gitleaks), SAST (Semgrep), Trivy scan, SBOM (Syft), coverage gate,
  test report, pipeline summary, Docker build, change detection, input
  validation, secure checkout, pinned tool installer, platform context,
  report upload.
- Uniform security gate and coverage gate scripts with unit tests.
- Monorepo change detection with transitive dependency awareness.
- Consumer templates for Java, Python, .NET, Node.js, React, Angular, Vue,
  monorepos and scheduled security scans.
- Example applications: Spring Boot (Maven), Java library (Gradle), FastAPI,
  ASP.NET Core, Express, React + Playwright, Helm chart.
- Platform CI: validation (yamllint, actionlint, zizmor, pin policy,
  shellcheck, markdownlint, generated docs check), composite action tests
  including negative tests, integration self-test, dogfooding security scan,
  release automation that maintains the `v1` tag.
- Documentation and an AI prompt library for extending the platform.
