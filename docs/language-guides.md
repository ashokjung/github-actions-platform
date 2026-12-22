# Language guides

Every input is documented in [reference.md](reference.md). This page explains
the behaviour and the project conventions each workflow expects.

## Java (`java-ci.yml`)

**Build tools.** Maven (`./mvnw` when present, else `mvn`) or Gradle
(`./gradlew`; set `gradle-version` only when there is no wrapper — commit the
wrapper instead). Gradle wrapper JARs are validated by `gradle/actions/setup-gradle`.

**What runs (Maven).** One reactor invocation, so multi-module builds work
without re-resolving siblings:

```text
mvn -B -ntp jacoco:prepare-agent verify jacoco:report checkstyle:check spotbugs:check [pmd:check] <build-args>
```

The plugins are invoked by coordinates (versions pinned in the workflow's
`env:`), so **your `pom.xml` needs no plugin configuration**. If you already
configure Checkstyle in the POM, set `checkstyle-config: project`.

**What runs (Gradle).** `gradle build --init-script configs/java/platform.init.gradle`.
The init script applies JaCoCo (XML report) and, with `run-quality`, Checkstyle
to every Java project. Apply SpotBugs/PMD plugins in your own build if you want
them; `build` runs everything `check` depends on.

| Need | Input |
|---|---|
| JDK 17/25, Corretto, Zulu… | `java-version`, `java-distribution` |
| Multi-module subset | `build-args: -pl service-a -am` |
| Maven profile / Gradle property | `build-args: -Pci` |
| Integration tests | `run-integration-tests: true` (Maven Failsafe `*IT` classes; Gradle `integrationTest` task) |
| Coverage gate | `coverage-threshold: 70` |
| Warnings instead of failures | `quality-mode: warning` |
| WAR / custom artifacts | `artifact-path: \| target/*.war` |
| OWASP Dependency-Check | `run-owasp-dependency-check: true` + secret `NVD_API_KEY` |
| Private Maven repo | `maven-server-id: my-repo` + secrets `PACKAGE_REGISTRY_USERNAME/TOKEN` (reference the same id in your `pom.xml` `<repositories>`) |

**Suppressions.** Checkstyle: `@SuppressWarnings("checkstyle:LineLength")`.
SpotBugs: `@SuppressFBWarnings` (spotbugs-annotations) or an exclude filter.

## .NET (`dotnet-ci.yml`)

**Conventions.** One solution (`project: MyApp.sln`) or project file; test
projects reference `coverlet.collector` and `Microsoft.NET.Test.Sdk`. Copy
`configs/dotnet/Directory.Build.props` and `.editorconfig` to your repository
root to enable NetAnalyzers (`AnalysisLevel=latest-recommended`), code-style
enforcement and deterministic builds.

**What runs.**

```text
dotnet restore → dotnet build -c Release (analyzers) → dotnet format --verify-no-changes
→ dotnet test --collect "XPlat Code Coverage" --logger trx → coverage gate (Cobertura)
→ dotnet publish <publish-project> / dotnet pack
```

| Need | Input |
|---|---|
| SDK from `global.json` | `global-json-file: global.json` |
| Fail on any warning | `treat-warnings-as-errors: true` |
| Unit vs integration split | `test-filter: Category!=Integration`, `run-integration-tests: true`, `integration-test-filter: Category=Integration` |
| Publish an API | `publish-project: src/Api/Api.csproj` |
| NuGet packages | `pack: true` |
| Private feed | `nuget-source-url:` + secrets `NUGET_USERNAME`, `NUGET_AUTH_TOKEN` |

xUnit, NUnit and MSTest all work: they all run through `dotnet test` and
produce TRX files that `test-report` summarises.

## Python (`python-ci.yml`)

**Package managers.** `pip` installs `requirements.txt` and
`requirements-dev.txt` if present, otherwise `pip install -e .` from
`pyproject.toml`. `poetry` runs `poetry install` in an in-project virtualenv;
tools run with `poetry run`. Override with `install-command`.

**Tools.** Ruff (lint + format), mypy, pytest, pytest-cov. If your project
doesn't pin them, the workflow installs the versions in
`configs/python/tool-requirements.txt`. Ruff/mypy use your project's config
when present, else `configs/python/ruff.toml` / `mypy.ini`.

| Need | Input |
|---|---|
| Black instead of Ruff format | `format-check: black` |
| No type checking yet | `run-type-check: false` |
| Coverage for one package | `coverage-source: app` |
| Skip slow tests | `test-args: -m 'not slow'` |
| Integration tests | `run-integration-tests: true`, `integration-test-command: pytest -m integration` |
| Wheel/sdist | `build-package: true` |
| Private index | secrets `PIP_INDEX_URL` / `PIP_EXTRA_INDEX_URL` (pip) or `POETRY_HTTP_BASIC_PRIVATE_*` for a Poetry source named `private` |

Django: set `DJANGO_SETTINGS_MODULE` via `pytest-django` config in
`pyproject.toml`; databases for integration tests can be started with
`services:` in a custom job or Testcontainers.

## Node.js (`nodejs-ci.yml`)

The workflow runs **your `package.json` scripts** with the detected package
manager (lockfile decides: `package-lock.json` → npm, `pnpm-lock.yaml` →
pnpm, `yarn.lock` → yarn classic/berry). A lockfile is mandatory.

| Stage | Script (input) | Fallback when the script is missing (`auto`) |
|---|---|---|
| Lint | `lint` (`lint-script`) | notice |
| Format | `format:check` (`format-script`) | `prettier --check .` if a Prettier config exists |
| Types | `typecheck` (`typecheck-script`) | `tsc --noEmit` if `tsconfig.json` exists |
| Unit tests | `test` (`test-script`, `test-args`) | notice |
| Integration | `test:integration` | off by default |
| Build | `build` | notice |

Set a stage to `required` to fail when the script is missing, `off` to skip.
Coverage: make the test script write `coverage/lcov.info` (Jest `--coverage`,
Vitest `--coverage` with `@vitest/coverage-v8`). JUnit output for the summary:
Vitest `reporters: ['default','junit']` → `reports/junit.xml`; Jest
`jest-junit` → `junit.xml`.

## Frontend (`frontend-ci.yml`)

Same stages as Node.js plus framework presets, bundle secret scanning, the
static build artifact and optional Playwright:

| Framework | Notes |
|---|---|
| React (Vite) | output `dist`; `build-env` for `VITE_*` |
| React (CRA) | set `build-output: build` |
| Vue (create-vue) | `typecheck-script: type-check`, `test-script: test:unit`, `test-args: --run --coverage` |
| Angular | **set `build-output: dist/<project>/browser`**; Karma needs `test-args: --watch=false --browsers=ChromeHeadless --code-coverage` and `coverage-file: coverage/<project>/lcov.info` |

`run-e2e: true` installs Playwright browsers (`playwright-browsers`) and runs
`test:e2e`; reports are uploaded even on failure. Configure Playwright's
`webServer` to build and serve the app (see `examples/react-app/playwright.config.ts`).

**Secrets in bundles.** Anything in `build-env` or `VITE_*`/`NG_APP_*`
variables is public. The bundle is scanned with Gitleaks; a hit fails the build.
