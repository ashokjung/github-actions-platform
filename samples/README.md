# Samples: using the platform in real projects

Each folder is a **complete, standalone consumer repository**: application
code, its own tests, a Dockerfile and the `.github/` folder that wires it to
`github-actions-platform`. Copy a folder into a new repository and push.

| Sample | Stack | Pipeline file | What it shows |
|---|---|---|---|
| [`java-service`](java-service) | Spring Boot 4, Maven, JUnit 5 | `.github/workflows/pipeline.yml` | CI → image built from the **CI-tested JAR** (build once) → release → Helm deploy to dev/prod |
| [`dotnet-service`](dotnet-service) | ASP.NET Core (.NET 10), xUnit, Coverlet | `.github/workflows/pipeline.yml` | analyzers + `dotnet format` + coverage → publish → image → release |
| [`python-service`](python-service) | FastAPI, pip, pytest, Ruff, mypy | `.github/workflows/pipeline.yml` | lint/format/types → unit tests (integration tests excluded by marker) → wheel → image → release |
| [`node-service`](node-service) | Express 5, Vitest, ESLint, Prettier | `.github/workflows/pipeline.yml` | required scripts → coverage gate → `npm pack` → image → release |

Every sample also has `security-nightly.yml` (daily repository-wide scan) and
`dependabot.yml` (dependency + action updates).

## The same six steps for every stack

1. **Platform first.** `github-actions-platform` is pushed to your account and
   tagged `v1.0.0` (see [docs/getting-started.md](../docs/getting-started.md)).
2. **Create the repository** and copy the sample's contents into its root
   (including the hidden `.github/` folder).
3. **Replace the placeholder** owner in the workflow files:

   ```bash
   sed -i 's/your-github-username/<your-username>/g' .github/workflows/*.yml
   ```

4. **Add the Docker Hub secrets** `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`
   (Settings → Secrets and variables → Actions; token with Read & Write —
   see [docs/docker-hub.md](../docs/docker-hub.md)).
5. **Push a branch and open a pull request.** On the PR you get build, tests,
   quality gates, security scans and an image that is scanned, then pushed to
   Docker Hub as `<user>/<repo>:pr-<number>`.
6. **Merge.** On `main` the image is pushed to Docker Hub as `<user>/<repo>`. Tag
   `v1.0.0` to create a GitHub Release.

## What runs on which event

| Event | ci | image | release | deploy (java-service) |
|---|---|---|---|---|
| pull request (your branch) | ✅ | build + scan + push `pr-<n>` | – | – |
| pull request (fork / Dependabot) | ✅ | build + scan, no push | – | – |
| push to `main` | ✅ | build + scan + push `main`, `sha-…` + SBOM | – | development (if `DEPLOY_ENABLED`) |
| tag `v*.*.*` | ✅ | ✅ (semver tags) | ✅ | production (if `DEPLOY_ENABLED`, approval) |

## Tests

Each sample carries the tests the pipeline runs:

| Sample | Unit tests | Integration tests | Run locally |
|---|---|---|---|
| java-service | `CampaignServiceTest`, `CampaignControllerTest` (plain JUnit) | `CampaignApplicationTests` (Spring context) | `mvn verify` |
| dotnet-service | `CampaignStoreTests` | `ApiTests` (WebApplicationFactory, in-memory HTTP) | `dotnet test` |
| python-service | `tests/test_api.py` | `tests/test_integration.py` (`@pytest.mark.integration`) | `pytest -m 'not integration'` / `RUN_INTEGRATION=1 pytest -m integration` |
| node-service | `test/app.test.js` (Vitest + Supertest) | – | `npm test` |

The platform runs these samples through its own reusable workflows in
`self-test.yml`, so a platform change that would break a consumer fails before
it is released.
