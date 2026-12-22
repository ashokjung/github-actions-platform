# Architecture

## Layers

```text
 CONSUMER REPOSITORY (≈15 lines)                CENTRAL LIBRARY: github-actions-platform
 ───────────────────────────────                ────────────────────────────────────────
 .github/workflows/ci.yml                        .github/workflows/          (reusable, workflow_call)
   jobs.ci.uses: .../java-ci.yml@v1  ─────────►    java-ci  dotnet-ci  python-ci  nodejs-ci  frontend-ci
   jobs.image.uses: .../docker-build.yml@v1           │         │          │          │          │ (calls nodejs-ci)
   jobs.deploy.uses: .../deploy-helm.yml@v1           └─────────┴────┬─────┴──────────┘
                                                                     ▼
                                                     security-scan (nested reusable workflow)
                                                     docker-build · release · deploy-helm
                                                                     │ steps use
                                                                     ▼
                                                  actions/           (composite, one job each)
                                                    setup-{java,python,dotnet,node}-project
                                                    secret-scan · semgrep-scan · trivy-scan · sbom
                                                    coverage-gate · test-report · job-summary
                                                    docker-build · detect-changes · validate-inputs …
                                                                     │ run
                                                                     ▼
                                                  scripts/  (Python/Bash, unit tested)   configs/ (defaults)
```

## Pipeline stages and where they live

| # | Stage | Implemented by |
|---|---|---|
| 1 | Checkout | `actions/checkout` (SHA-pinned, `persist-credentials: false`) |
| 2 | Validate | `actions/validate-inputs` → `scripts/validate_inputs.py` |
| 3 | Setup | `actions/setup-*-project` |
| 4 | Cache | inside setup actions (`setup-java`/`setup-python`/`setup-node` caches, Gradle cache, NuGet cache, Trivy DB cache, Buildx GHA cache) |
| 5 | Build | language workflow `build` job |
| 6 | Test | language workflow + `actions/test-report` |
| 7 | Quality | build tool plugins / linters + `actions/coverage-gate` + `scripts/quality_report.py` |
| 8 | Security | `security-scan.yml` (Gitleaks, Semgrep, Trivy, CodeQL, Dependency Review) |
| 9 | Package | language workflow (JAR/WAR, wheel/sdist, NuGet/publish, npm pack, static bundle) |
| 10 | Container | `docker-build.yml` + `actions/docker-build` |
| 11 | Supply chain | `actions/sbom` (Syft), `actions/attest-build-provenance` |
| 12 | Publish | `docker-build.yml` (Docker Hub by default; GHCR/custom), artifacts |
| 13 | Release | `release.yml` |
| 14 | Deploy | `deploy-helm.yml` |
| 15 | Report | `actions/job-summary` → `scripts/generate_summary.py` |

## Key design decisions

### Language-specific workflows, shared building blocks

One giant "build anything" workflow becomes unreadable and forces every
consumer to understand every language. Each language gets its own workflow
with idiomatic inputs; everything common (scanning, reporting, gates) is a
composite action or the nested `security-scan.yml`.

### How a reusable workflow finds its own actions and configs

When `java-ci.yml` runs on behalf of another repository, `./actions/...`
would resolve against the **consumer's** checkout, not the platform. The
platform therefore references its own actions with full paths pinned to the
major version (`your-github-username/github-actions-platform/actions/x@v1`).
The runner downloads the whole platform repository for each such action, so
the `platform-context` action can expose the platform root and later steps
read `configs/` and `scripts/` from it — no second checkout and no token,
which also makes private platform repositories work.

Consequences:

* Releases must keep `v1` (major tag) consistent: `release-platform.yml` moves it.
* A pull request that changes a composite action is tested by
  `test-actions.yml` (local `./actions/` paths); reusable workflow changes are
  tested by `self-test.yml` against the released `v1` actions. See
  [versioning.md](versioning.md).
* GitHub's new `uses: $/…` self-repository syntax (July 2026) would remove the
  owner/version coupling; it is not adopted yet because actionlint does not
  understand it — see [versioning.md](versioning.md#self-repository-references).

### Pinned binaries for scanners

Gitleaks, Trivy, Syft and actionlint are installed by
`scripts/install_tool.sh` from their GitHub releases with **hard-coded
sha256 checksums**. A re-tagged or compromised upstream release cannot change
what runs. It also avoids the Gitleaks action's licence requirement for
organisation accounts. Semgrep is installed from PyPI at a pinned version into
an isolated virtualenv.

### Tri-state switches

Where "the project may or may not have this tool" (Node scripts), inputs are
`auto | required | off`. `auto` runs when configured and prints a notice when
not; `required` fails with a clear error. Account-dependent features (CodeQL,
dependency review, SARIF upload, attestations) use `auto | always | never`
where `auto` means "when the repository visibility allows it".

### Uniform gates

Every scanner's native report is normalised by `scripts/security_gate.py` to
CRITICAL/HIGH/MEDIUM/LOW, so one input (`fail-on`) and one mode
(`blocking | warning`) apply to all of them, and every summary looks the same.
Coverage is gated by `scripts/coverage_check.py` for JaCoCo, Cobertura and LCOV.

### Build once, deploy the digest

CI uploads the artifact; `docker-build.yml` can download it into the build
context (`artifact-name`), scans the image before pushing, and outputs the
digest. `deploy-helm.yml` refuses to deploy without a digest.

## Trade-offs and limitations

* Scanners run on Linux runners only (`install_tool.sh`). Windows/macOS builds
  are possible for the language jobs via the `runner` input but security jobs
  must stay on Linux.
* Composite actions cannot read secrets directly; workflows map secrets to
  environment variables at job level.
* `workflow_call` permissions are static: a caller must grant
  `security-events: write` even if CodeQL is skipped. [reference.md](reference.md)
  lists the permissions each workflow needs.
* GitHub-hosted runners cannot reach private clusters; use a self-hosted runner
  (`runner: '["self-hosted","linux","deploy"]'`) for those deployments.
