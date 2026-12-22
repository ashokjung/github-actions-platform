# Running on a personal GitHub account

The platform assumes no organisation and no GitHub Enterprise. Some GitHub
features depend on **plan** and **repository visibility**; the workflows detect
visibility at run time and degrade explicitly (with a notice), never silently.

> Plans change. Re-check the linked GitHub docs before relying on a feature.

## Platform repository visibility

| | Public platform repo | Private platform repo |
|---|---|---|
| Who can call it | any repo (public or private) | only **private** repos owned by the same user |
| Setup | none | Platform repo → Settings → Actions → General → *Access* → "Accessible from repositories owned by '\<you\>' user" |
| Risk | workflow source is visible (never put secrets or private details in it) | outside collaborators on consumer repos can read run logs |

GitHub docs: [Sharing actions and workflows from your private repository](https://docs.github.com/en/actions/how-tos/reuse-automations/share-across-private-repositories).

## Feature availability (consumer repository)

| Feature | Public repo (any plan) | Private repo, Free | Private repo, Pro | Platform behaviour |
|---|---|---|---|---|
| GitHub-hosted runners | free | monthly minutes quota | larger quota | – |
| CodeQL / code scanning (SARIF upload) | ✅ | ❌ (needs GitHub Advanced Security / Code Security) | ❌ | `codeql: auto` and `upload-sarif: auto` skip with a notice; Semgrep still runs; reports kept as artifacts |
| Dependency Review action | ✅ | ❌ (needs GHAS) | ❌ | `dependency-review: auto` skips on private repos |
| Artifact attestations (provenance) | ✅ | ❌ (Enterprise Cloud) | ❌ | `attest: auto` skips on private repos |
| Environments | ✅ | ❌ | ✅ | `deploy-helm.yml` needs environments; use a public repo or Pro for private |
| Environment secrets | ✅ | ❌ | ✅ | – |
| Required reviewers / wait timers | ✅ | ❌ | ❌ | for private repos approve via a protected branch/tag flow instead (see [deployment.md](deployment.md)) |
| Deployment branch/tag rules | ✅ | ❌ | ✅ | – |
| GHCR packages | ✅ free | storage/transfer quota | larger quota | – |
| Dependabot alerts & updates | ✅ | ✅ | ✅ | `.github/dependabot.yml` |
| Gitleaks, Semgrep, Trivy, Syft | ✅ | ✅ | ✅ | always run |

Sources: GitHub docs on
[environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)
and [deployment protection rules](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments).

## Runner strategy

Start with GitHub-hosted runners (`ubuntu-latest`). Add self-hosted runners
only for a concrete need: private network access (e.g. a home-lab or VPC
Kubernetes cluster), special hardware, or minute limits on private repos.

Every workflow accepts `runner`, either a label or a JSON array:

```yaml
with:
  runner: '["self-hosted", "linux", "x64"]'
```

Self-hosted runner responsibilities (yours, not GitHub's):

* Patch the OS and runner (security scanners need runner ≥ the version GitHub supports).
* Isolate: use ephemeral runners (`--ephemeral`) or containers so one job
  cannot poison the next; never attach self-hosted runners to **public**
  repositories (fork PRs could run code on your machine).
* Provide tools the workflows expect on `ubuntu-latest`: bash, python3,
  curl, tar, git, docker (for images), Java/Node/etc. via the setup actions.
* Restrict network egress where possible.

## Limits worth knowing

| Limit | Value (check GitHub docs for current numbers) |
|---|---|
| Nesting of reusable workflows | up to 10 levels (this platform uses at most 4: consumer → frontend-ci → nodejs-ci → security-scan) |
| Job execution time (hosted) | 6 hours |
| Workflow run time | 35 days |
| Artifact/cache retention | configurable; repo max 90 days (artifacts), caches evicted after 7 days unused / 10 GB per repo |
| Concurrent jobs | depends on plan |

## Secrets and variables

* Repository secrets: build credentials (private registries, NVD API key).
* Environment secrets: deployment credentials (`KUBECONFIG_B64`), only
  released to jobs that pass the environment's protection rules.
* Never pass secrets as `with:` inputs; use the `secrets:` block of the call.
* Prefer OIDC (`id-token: write`) over long-lived cloud keys.
