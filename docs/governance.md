# Governance and engineering standards

## Workflow and action standards

1. **Interfaces are contracts.** Inputs, outputs, secrets and required
   permissions of reusable workflows and composite actions follow semantic
   versioning ([versioning.md](versioning.md)). `docs/reference.md` is
   generated from the YAML and CI fails if it is stale.
2. **Naming.** Reusable workflows: `<language>-ci.yml` or `<capability>.yml`
   (kebab-case). Composite actions: `actions/<verb>-<noun>` or
   `actions/setup-<language>-project`. Inputs: kebab-case; booleans are real
   `boolean` types; tri-states use `auto | required | off` (project features)
   or `auto | always | never` (account features).
3. **Every reusable workflow** has: `permissions: {}` at the top and minimal
   per-job grants; `defaults.run.shell: bash`; an input validation step before
   any work; `timeout-minutes` on every job; a final `summary` job.
4. **Every composite action** has: `name`, `description`, documented inputs and
   outputs, `shell: bash` on run steps, values passed via `env:`, scripts
   referenced through `$GITHUB_ACTION_PATH`.
5. **Scripts** that contain logic (parsing, gating, selection) are Python with
   unit tests; shell scripts pass shellcheck.
6. **No `${{ }}` in `run:`.** Use `env:`. zizmor and code review enforce it.

## Permission standards

| Need | Permission | Granted in |
|---|---|---|
| Read code | `contents: read` | every job that checks out |
| Read private packages | `packages: read` | build jobs |
| Upload SARIF / CodeQL | `security-events: write` (+ `actions: read`) | security jobs |
| Push to GHCR (when `registry: ghcr`) | `packages: write` | `docker-build` only |
| Push to Docker Hub | `DOCKERHUB_USERNAME` / `DOCKERHUB_TOKEN` secrets (Read & Write token) | `docker-build` only |
| Attest provenance | `id-token: write`, `attestations: write` | `docker-build` only |
| Cloud OIDC | `id-token: write` | `deploy-helm` only |
| Create releases / move tags | `contents: write` | `release`, `release-platform` only |

Consumers grant these on the **calling job**. Never use
`permissions: write-all`, never `secrets: inherit` (pass named secrets).

## Approved third-party actions

Only these actions may be used (each pinned by SHA in the workflows; versions
in [configs/tools/versions.md](../configs/tools/versions.md)):

| Action | Why |
|---|---|
| `actions/checkout`, `setup-java`, `setup-python`, `setup-node`, `setup-dotnet`, `cache`, `upload-artifact`, `download-artifact`, `dependency-review-action`, `attest-build-provenance` | GitHub-maintained |
| `github/codeql-action/*` | GitHub-maintained |
| `docker/setup-buildx-action`, `setup-qemu-action`, `login-action`, `metadata-action`, `build-push-action` | Docker-maintained |
| `gradle/actions/setup-gradle` | Gradle-maintained; validates wrapper JARs |
| `pnpm/action-setup` | pnpm-maintained |
| `azure/setup-helm` | Microsoft-maintained; checksum verification enforced |
| `aws-actions/configure-aws-credentials` | AWS-maintained; OIDC |

Scanners (Gitleaks, Trivy, Syft) are deliberately **not** used through their
GitHub Actions: pinned binaries with checksums are easier to audit.

To add an action: open an issue explaining the need, review its source and
permissions, check maintainer reputation and release practices, pin the SHA
of a tagged release, add it to this table.

## Security scanning standards

* Every application repository runs `security-scan.yml` (directly or via its
  language workflow) on pull requests and on the default branch, plus the
  nightly `templates/security/security.yml`.
* Gates: CRITICAL and HIGH block; MEDIUM warns. Exceptions need an owner and
  an expiry date (see [security.md](security.md#accepting-a-risk)).
* Images are scanned before they are pushed; SBOMs are kept 30 days as
  artifacts (attach them to releases for long-term retention).

## Artifact retention

| Artifact | Default | Input |
|---|---|---|
| Build outputs (JAR, wheel, bundle) | 14 days | `retention-days` |
| Test/coverage/quality reports | 14 days | `retention-days` |
| Security reports, SBOMs | 30 days | `security-scan.yml` `retention-days` |
| Release assets | permanent (GitHub Release) | `release.yml` |

## Release and deployment governance

* Production deploys only from semver tags, only images that passed the scan,
  only by digest, only through an environment with protection rules
  ([deployment.md](deployment.md)).
* Every deployment writes image digest, commit and run id into the Helm
  release description (`helm history` is the audit trail).

## Consumer onboarding checklist

- [ ] Template copied to `.github/workflows/ci.yml`; `permissions: {}` at top
- [ ] Inputs reviewed (runtime version, working directory, coverage threshold)
- [ ] Lockfile / wrapper committed (npm/pnpm/yarn lockfile, `gradlew`, `poetry.lock`)
- [ ] Quality and security start in `warning` mode for legacy code, with a date to switch to `blocking`
- [ ] Secrets created (only those the workflow lists)
- [ ] Branch protection on `main` requiring the workflow's **Summary** check
- [ ] Dependabot enabled (alerts + version updates incl. `github-actions`)
- [ ] For images: `DOCKERHUB_USERNAME` / `DOCKERHUB_TOKEN` secrets added; Docker Hub repository visibility chosen
- [ ] For deployments: environments created, protection rules, environment secrets, rollback tested once

## Migration between major versions

1. Read the `CHANGELOG.md` "Breaking changes" section of the new major.
2. Change `@v1` to `@v2` in a branch; adjust renamed inputs.
3. Run the pipeline on a PR; compare the summary with the previous run.
4. Merge. `v1` keeps receiving security fixes for 90 days after `v2.0.0`.
