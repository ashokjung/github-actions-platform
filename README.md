# github-actions-platform

A reusable, enterprise-style CI/CD library for GitHub Actions that runs on a
**personal GitHub account**, uses **only free and open-source tooling** (no
SonarQube/SonarCloud, no paid scanners) and covers **Java, C#/.NET, Python,
Node.js and React/Angular/Vue** builds, quality gates, security scanning,
containers, releases and Kubernetes deployments.

A consumer repository needs ~15 lines of YAML:

```yaml
# .github/workflows/ci.yml in any Java repository
name: CI
on: { push: { branches: [main] }, pull_request: {} }
permissions: {}
jobs:
  ci:
    permissions: { contents: read, security-events: write, actions: read }
    uses: ashokjung/github-actions-platform/.github/workflows/java-ci.yml@v1
    with:
      java-version: "21"
      build-tool: maven
      coverage-threshold: 70
```

and gets: compile → unit/integration tests → JaCoCo coverage gate →
Checkstyle/SpotBugs/PMD → JAR artifact → Gitleaks + Semgrep + Trivy + CodeQL +
Dependency Review → SBOM → one consolidated job summary.

## What is in the box

| Reusable workflow | Purpose |
|---|---|
| [`java-ci.yml`](.github/workflows/java-ci.yml) | Maven/Gradle (wrapper-aware), JDK 17/21/25, JaCoCo, Checkstyle, SpotBugs, PMD, OWASP Dependency-Check, JAR/WAR artifacts |
| [`dotnet-ci.yml`](.github/workflows/dotnet-ci.yml) | restore/build with Roslyn + NetAnalyzers, `dotnet format`, xUnit/NUnit/MSTest + Coverlet, publish, NuGet pack, private feeds |
| [`python-ci.yml`](.github/workflows/python-ci.yml) | pip or Poetry, Ruff lint + format (or Black), mypy, pytest + pytest-cov, wheel/sdist, private indexes |
| [`nodejs-ci.yml`](.github/workflows/nodejs-ci.yml) | npm/pnpm/yarn (auto-detected), ESLint, Prettier, `tsc`, Jest/Vitest + coverage, build, `npm pack` |
| [`frontend-ci.yml`](.github/workflows/frontend-ci.yml) | React/Angular/Vue presets, bundle secret scan, Playwright E2E, static artifact |
| [`security-scan.yml`](.github/workflows/security-scan.yml) | Gitleaks, Semgrep, Trivy (deps + IaC), CodeQL, Dependency Review, Syft SBOM, one severity gate |
| [`docker-build.yml`](.github/workflows/docker-build.yml) | Buildx (multi-arch, cached) → Trivy image scan **before** push → **Docker Hub** (default; GHCR/custom optional) on merges and same-repo PRs → SBOM → provenance → digest output |
| [`release.yml`](.github/workflows/release.yml) | semver tag validation, artifacts + SHA256SUMS, GitHub Release with generated notes |
| [`deploy-helm.yml`](.github/workflows/deploy-helm.yml) | Helm deploy by **digest**, GitHub Environments approvals, kubeconfig or AWS OIDC, auto-rollback, health check |

Plus 18 composite actions in [`actions/`](actions) (setup per language,
scanners, coverage/test reporting, SBOM, Docker build, change detection for
monorepos …), default configs in [`configs/`](configs), tested helper scripts
in [`scripts/`](scripts), copy-paste caller workflows in
[`templates/`](templates) and runnable example apps in [`examples/`](examples).

## Quick start (10 minutes)

1. **Create** a repository named `github-actions-platform` under your account
   (public is simplest — see [docs/personal-account.md](docs/personal-account.md)
   for private).
2. **Copy** this folder into it and set your username everywhere:

   ```bash
   ./scripts/bootstrap.sh <your-github-username>
   git add -A && git commit -m "Bootstrap platform" && git push
   ```

3. **Release v1** (internal references use `@v1`, so this must exist before
   consumers or the self-test can run):

   ```bash
   git tag v1.0.0 && git push origin v1.0.0   # release-platform.yml validates, releases, creates the v1 tag
   ```

4. **Onboard a repository**: start from a complete sample in
   [`samples/`](samples) (Java, C#, Python, Node — code, tests and pipeline),
   or copy the matching file from
   [`templates/`](templates) to `.github/workflows/ci.yml` in that repository.
   Full walkthrough: [docs/getting-started.md](docs/getting-started.md).

## Documentation

| Doc | Read it for |
|---|---|
| [samples/README.md](samples/README.md) | complete Java, C#, Python and Node projects using the platform |
| [docker-hub.md](docs/docker-hub.md) | publishing images to Docker Hub on every PR and merge |
| [getting-started.md](docs/getting-started.md) | setup, first release, onboarding a repo, first image + deployment |
| [architecture.md](docs/architecture.md) | how the pieces fit, design decisions and trade-offs |
| [reference.md](docs/reference.md) | every input, secret, output and required permission (generated from YAML) |
| [language-guides.md](docs/language-guides.md) | Java, .NET, Python, Node.js and frontend specifics |
| [security.md](docs/security.md) | threat model, controls, scanner coverage and limits, PR safety |
| [personal-account.md](docs/personal-account.md) | what works on Free/Pro, public vs private repos |
| [deployment.md](docs/deployment.md) | environments, Helm, OIDC, promotion, rollback |
| [monorepo.md](docs/monorepo.md) | change detection with shared-library awareness |
| [versioning.md](docs/versioning.md) | semver, `@v1`, release flow, deprecation |
| [governance.md](docs/governance.md) | engineering standards, action policy, onboarding checklist |
| [testing.md](docs/testing.md) | how the platform is tested, and `make check` / `make all` to run it locally |
| [troubleshooting.md](docs/troubleshooting.md) | common failures and fixes |
| [prompts/PROMPT-LIBRARY.md](prompts/PROMPT-LIBRARY.md) | prompts to extend and harden this codebase with an AI coding agent |

## Design principles

* Reusable workflows orchestrate; composite actions do one thing; scripts hold
  logic that deserves unit tests.
* Every third-party action is pinned to a full commit SHA (Dependabot keeps them
  fresh); scanners are pinned binaries with checksum verification.
* Least privilege: `permissions: {}` at the top of every workflow, explicit
  per-job grants, `persist-credentials: false` on every checkout.
* No `${{ }}` inside shell scripts — all values flow through `env:`.
* Enabled controls never skip silently: a missing coverage report, lint script,
  lockfile or scanner report fails with an explicit message.
* Pull requests never deploy. Images are pushed only after a passing scan, and
  only from branches of your own repository (`pr-<n>` tags); fork and
  Dependabot PRs are built and scanned without secrets.
* Deployments use immutable image digests, never tags.

## Repository layout

```text
.github/workflows/   reusable workflows (must live at this level) + the platform's own CI
actions/             composite actions (one folder each, action.yml)
configs/             default lint/scanner configs (java, python, dotnet, nodejs, frontend, security)
scripts/             tested helpers: input validation, coverage/security gates, summaries, change detection
templates/           caller workflows to copy into consumer repositories
samples/             complete consumer repositories (java-service, dotnet-service, python-service, node-service)
examples/            runnable sample apps used by the self-test (Spring Boot, Gradle lib, FastAPI, .NET, Express, React, Helm chart, monorepo)
tests/               unit tests for scripts + fixtures for action tests
docs/                documentation
prompts/             AI prompt library for extending the platform
```

## License

MIT — see [LICENSE](LICENSE).
