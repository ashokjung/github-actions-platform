# Getting started

This guide takes you from an empty GitHub account to a consumer repository
that builds, tests, scans, publishes an image and deploys — using only a
personal account and free tooling.

## 1. Create the platform repository

1. On GitHub create a repository called `github-actions-platform` under your
   personal account.
   * **Public** (recommended to start): every consumer (public or private) can
     use it, and CodeQL, code scanning, dependency review, artifact attestations
     and environment approvals are free on public repositories.
   * **Private**: only *private* repositories under the same account can use
     it. See [personal-account.md](personal-account.md) for the required
     setting and the feature trade-offs.
2. Copy the contents of this folder into the repository and set your username:

   ```bash
   ./scripts/bootstrap.sh <your-github-username>
   ./scripts/validate-workflows.sh        # optional: run all static checks locally
   git add -A && git commit -m "Bootstrap github-actions-platform" && git push -u origin main
   ```

   `bootstrap.sh` replaces the placeholder `your-github-username` in every
   workflow, action, template and doc.

3. Repository settings (Settings → Actions → General):
   * *Actions permissions*: "Allow all actions and reusable workflows" or
     "Allow <you>, and select non-<you>, actions" plus the actions listed in
     [governance.md](governance.md#approved-third-party-actions).
   * *Workflow permissions*: **Read repository contents** (the workflows request
     what they need per job).
   * *Access* (private platform repo only): "Accessible from repositories owned
     by '<you>' user".
4. Settings → Code security: enable **Dependabot alerts** and **Dependabot
   security updates** (free). `.github/dependabot.yml` keeps every pinned
   action SHA current.

## 2. Publish the first release

Internal references use `@v1`, so the tag must exist before anything else
runs end to end:

```bash
git tag v1.0.0
git push origin v1.0.0
```

`release-platform.yml` runs validation and the composite-action tests, creates
the GitHub Release and creates/moves the floating `v1` tag. After that, the
**Self-test (examples)** workflow exercises every reusable workflow against the
example apps — trigger it from the Actions tab (workflow_dispatch) and check it
is green.

## 3. Onboard a repository

Pick the template for the stack and copy it to `.github/workflows/ci.yml`:

| Stack | Template |
|---|---|
| Spring Boot / any Maven or Gradle project | `templates/java/ci.yml` |
| Spring Boot with image + Helm deploy | `templates/java/full-pipeline.yml` |
| FastAPI / Flask / Django / library | `templates/python/ci.yml` |
| ASP.NET Core / worker / library | `templates/dotnet/ci.yml` |
| Express / NestJS / Node service | `templates/nodejs/ci.yml` |
| React (Vite) | `templates/react/ci.yml` |
| Angular | `templates/angular/ci.yml` |
| Vue | `templates/vue/ci.yml` |
| Monorepo | `templates/monorepo/ci.yml` |
| Nightly security scan | `templates/security/security.yml` |

Then:

1. Adjust the inputs (all of them are listed in [reference.md](reference.md)).
2. Push a branch and open a pull request. The run summary shows one table with
   every stage; artifacts hold test, coverage and security reports.
3. When green, protect `main` (Settings → Branches → add rule) and mark the
   **Summary** job of the workflow as a *required status check*.

### Onboarding a legacy codebase

Start permissive, then tighten:

```yaml
with:
  quality-mode: warning      # lint/format/type/coverage findings annotate but don't fail
  security-mode: warning     # scanners report but don't fail
  coverage-threshold: 0
```

Fix or baseline the findings (`.gitleaks-baseline.json`, `.trivyignore`,
`.semgrepignore`, `@SuppressWarnings("checkstyle:...")`), then switch both
modes to `blocking` and raise the coverage threshold in small steps.

## 4. Publish a container image

Add an `image` job after CI (see `templates/python/ci.yml`):

```yaml
  image:
    needs: ci
    permissions: { contents: read, packages: write, id-token: write, attestations: write, security-events: write }
    uses: your-github-username/github-actions-platform/.github/workflows/docker-build.yml@v1
    with:
      context: .
    secrets:
      DOCKERHUB_USERNAME: ${{ secrets.DOCKERHUB_USERNAME }}
      DOCKERHUB_TOKEN: ${{ secrets.DOCKERHUB_TOKEN }}
```

* Images go to **Docker Hub** by default: add the `DOCKERHUB_USERNAME` and
  `DOCKERHUB_TOKEN` repository secrets and pass them in a `secrets:` block
  ([docker-hub.md](docker-hub.md) has the full setup).
* Pull requests from your branches: scanned image pushed as `pr-<number>`;
  fork/Dependabot PRs are built and scanned only.
* Merges to `main` and tags: scanned image pushed with SHA, branch and semver
  tags; the job outputs `digest` and `image-ref`.
* GHCR instead: `registry: ghcr` (no secrets needed).

## 5. Deploy to Kubernetes

1. Create environments (Settings → Environments): `development`,
   `production`. Add required reviewers to `production` (public repos on any
   plan; see [personal-account.md](personal-account.md) for private).
2. Create a namespace-scoped service account in the cluster and store its
   kubeconfig as the environment secret `KUBECONFIG_B64`
   (`base64 -w0 kubeconfig`). Or use AWS EKS with OIDC — see
   [deployment.md](deployment.md).
3. Put a chart in the repository (start from `examples/helm/campaign-api`) and
   add deploy jobs as in `templates/java/full-pipeline.yml`.

## 6. Where to go next

* Tune quality rules: [language-guides.md](language-guides.md).
* Understand the security model and its limits: [security.md](security.md).
* Extend the platform with an AI coding agent: [prompt library](../prompts/PROMPT-LIBRARY.md).
