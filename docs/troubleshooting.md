# Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Unable to resolve action your-github-username/github-actions-platform/...@v1` | placeholder not replaced, or `v1` tag not created yet | run `scripts/bootstrap.sh <you>`; push tag `v1.0.0` (the release workflow creates `v1`) |
| `... is not accessible` / `workflow was not found` from a private consumer | private platform repo not shared | platform repo → Settings → Actions → General → Access → "Accessible from repositories owned by …" |
| Public consumer cannot use private platform | not supported by GitHub | make the platform public, or the consumer private |
| `The nested job 'security' is requesting 'security-events: write', but is only allowed 'none'` | calling job didn't grant permissions | copy the `permissions:` block for that workflow from [reference.md](reference.md) |
| `Invalid workflow input` annotations | value rejected by `validate-inputs` | the annotation says which input and the allowed values |
| `Lockfile missing` | Node project without lockfile | commit `package-lock.json` / `pnpm-lock.yaml` / `yarn.lock` |
| `Lint not configured ... required` | stage set to `required` but no script | add the script or use `auto` |
| `Coverage report missing` | threshold > 0 but tests didn't produce coverage | Node: add `--coverage` (and `@vitest/coverage-v8`); .NET: add `coverlet.collector`; check `coverage-file` path |
| `CodeQL skipped: private repository` (notice) | code scanning needs GHAS on private repos | expected; Semgrep still runs. Set `codeql: never` to silence |
| SARIF upload `Resource not accessible by integration` | fork PR or private repo without code scanning | `upload-sarif: auto` handles this; if you set `always`, revert to `auto` |
| Trivy `failed to download vulnerability DB` / rate limit | DB mirror throttling | re-run; the DB is cached per day. Persistent: set `TRIVY_DB_REPOSITORY` env on a self-hosted mirror |
| Trivy fails on a CVE you can't fix yet | blocking gate | add it to `.trivyignore` with reason + expiry, or `security-mode: warning` temporarily |
| Gitleaks flags a test fixture | false positive | allowlist the path in `.gitleaks.toml` or add `gitleaks:allow` on the line; for history, create `.gitleaks-baseline.json` |
| Gitleaks "shallow clone" warning | scanning with depth 1 | the security workflow fetches full history; for custom jobs use `fetch-depth: 0` |
| Checkstyle fails on existing code | strict platform rules | `quality-mode: warning`, or `checkstyle-config: path/to/your.xml`, or `project` |
| Maven `Could not resolve dependencies` for private repo | settings.xml server id mismatch | `maven-server-id` must equal the `<repository><id>` in your POM; secrets `PACKAGE_REGISTRY_USERNAME/TOKEN` |
| Gradle `No gradlew wrapper found` | wrapper not committed | `gradle wrapper` and commit `gradlew`, `gradle/wrapper/*` (or set `gradle-version`) |
| `dotnet format` fails in CI only | line endings / editorconfig | run `dotnet format` locally with the same SDK (`global.json`) and commit |
| Image not pushed on PR | fork or Dependabot PR, secrets not added, or `push-pull-requests: false` | the summary states the reason; see [docker-hub.md](docker-hub.md) |
| `registry credentials are missing` on merge | `DOCKERHUB_USERNAME`/`DOCKERHUB_TOKEN` not set or not passed | add both repository secrets and the `secrets:` block on the image job |
| `must be exactly <namespace>/<repository>` | nested Docker Hub name | Docker Hub supports only `namespace/name` |
| Docker Hub `toomanyrequests` on base image pull | anonymous pull rate limit | add the Docker Hub secrets: the workflow then logs in before building |
| Docker Hub `unauthorized` | token or username secret missing | `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN` (access token, not password) |
| `Mutable image reference` on deploy | no digest passed | use `needs.image.outputs.digest` |
| Deploy job waits forever | environment requires approval | approve in the run page (Review deployments) |
| `environment ... not found` / environments unavailable | private repo on Free plan | see [personal-account.md](personal-account.md) |
| Helm `--rollback-on-failure` unknown flag | Helm 3 pinned | keep `helm-version` on v4.x (default) |

## Debugging a run

* Re-run with **debug logging** (Re-run jobs → Enable debug logging).
* Every workflow ends with a **Summary** job: open the run summary page.
* Reports are uploaded as artifacts (`*-reports`, `*-security-*`, `*-sbom`).
* Reproduce locally: `./scripts/validate-workflows.sh` for the platform;
  [`act`](https://github.com/nektos/act) can run simple jobs but does not
  support reusable workflows from other repositories, OIDC, GHCR or code
  scanning — use a scratch repository for real runs.
