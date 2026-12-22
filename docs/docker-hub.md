# Publishing images to Docker Hub

Docker Hub is the platform's default registry. Every repository that has an
`image` job (all four samples, `templates/python/ci.yml`,
`templates/java/full-pipeline.yml`) publishes to Docker Hub on **every merge
and every pull request** from your own branches.

## What gets pushed

| Event | Pushed? | Tags on `docker.io/<user>/<repo>` |
|---|---|---|
| Pull request from a branch of the repository | ✅ after the image passes the Trivy scan | `pr-<number>`, `sha-<full commit sha>` |
| Pull request from a fork | ❌ built and scanned only (GitHub gives fork PRs no secrets) | – |
| Dependabot pull request | ❌ built and scanned only (Actions secrets are not passed to Dependabot runs) | – |
| Merge / push to `main` (or any branch the workflow triggers on) | ✅ | `main`, `sha-<full commit sha>`, `latest` (if `tag-latest: true`) |
| Tag `v1.2.3` | ✅ | `1.2.3`, `1.2`, `sha-<full commit sha>` |

The scan always runs **before** the push: an image with blocking
vulnerabilities (default CRITICAL/HIGH) is never published. The job summary
prints the pushed tags, the digest (`docker.io/<user>/<repo>@sha256:…`) and a
link to the Docker Hub tags page.

## One-time setup (per GitHub repository)

1. **Create an access token** on Docker Hub: Account settings → Personal
   access tokens → Generate new token, permission **Read & Write** (Read, Write,
   Delete is not needed). Copy it — it is shown once.
2. **Add two repository secrets** in GitHub: repository → Settings → Secrets
   and variables → Actions → New repository secret:

   | Secret | Value |
   |---|---|
   | `DOCKERHUB_USERNAME` | your Docker Hub username (the image namespace) |
   | `DOCKERHUB_TOKEN` | the access token from step 1 — never your password |

   Using many repositories? Add the same two secrets to each one. (Personal
   accounts have no organisation-wide secrets.)
3. **Pass them to the image job** (already done in the samples and templates):

   ```yaml
   image:
     needs: ci
     permissions: { contents: read, packages: write, id-token: write, attestations: write, security-events: write }
     uses: your-github-username/github-actions-platform/.github/workflows/docker-build.yml@v1
     with:
       registry: dockerhub
       context: .
     secrets:
       DOCKERHUB_USERNAME: ${{ secrets.DOCKERHUB_USERNAME }}
       DOCKERHUB_TOKEN: ${{ secrets.DOCKERHUB_TOKEN }}
   ```

4. **Choose repository visibility on Docker Hub (optional).** The first push
   creates `<user>/<repo>` automatically with your account's default
   visibility. A free Docker Hub account allows only a limited number of
   private repositories, so create the repository beforehand (Repositories →
   Create) if you want to control the name, visibility or description.

## Options

| Want | Input on the image job |
|---|---|
| A different image name / namespace (e.g. an organisation) | `image-name: myteam/orders-api` (exactly `namespace/name`; the token must have access) |
| Stop pushing PR images (build + scan only on PRs) | `push-pull-requests: false` |
| Never push (CI only) | `push: false` |
| Also tag `latest` on the default branch | `tag-latest: true` |
| Multi-architecture images | `platforms: linux/amd64,linux/arm64` |
| Report vulnerabilities without blocking the push while onboarding | `security-mode: warning` |
| Go back to GHCR | `registry: ghcr` (no secrets needed; uses `GITHUB_TOKEN`) |

## Behaviour when something is missing

| Situation | Result |
|---|---|
| Merge, secrets missing | **job fails** with "registry credentials are missing" — a merge never silently skips publishing |
| PR from your branch, secrets missing | image built and scanned, not pushed, notice in the summary |
| Fork / Dependabot PR | image built and scanned, not pushed, notice in the summary |
| `image-name` with more than one `/` | fails validation (Docker Hub has no nested paths) |

The workflow logs in to Docker Hub before building whenever credentials are
available, so base-image pulls count against your authenticated rate limit
rather than the much lower anonymous one.

## Cleaning up PR images

Every PR push adds `pr-<n>` and `sha-…` tags. Docker Hub does not delete
them automatically. Remove old tags from the repository's Tags page, or set
`push-pull-requests: false` if you only need images from `main`.

## Security notes

* Pushing PR images means code from a pull request is built into an image
  under your namespace. Only branches of your own repository get secrets, so
  only you (and collaborators with write access) can trigger a push. Forks
  never can.
* Treat `pr-*` images as untrusted test builds; deploy only images from `main`
  or tags, and always by digest.
* Rotate `DOCKERHUB_TOKEN` if it might have leaked (Docker Hub → Personal
  access tokens → Delete), then update the secret.
