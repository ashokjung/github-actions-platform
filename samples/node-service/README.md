# node-service — Express on github-actions-platform

An Express 5 items API tested with Vitest + Supertest. The pipeline runs your
`package.json` scripts (lint, format check, tests with coverage), packs the
service with `npm pack`, builds and scans an image and creates releases.

## Files that matter

```text
.github/workflows/pipeline.yml          CI -> image -> release
.github/workflows/security-nightly.yml  daily full scan (CodeQL javascript-typescript on public repos)
package.json                            scripts the pipeline calls: lint, format:check, test
package-lock.json                       REQUIRED: decides the package manager and makes installs reproducible
vitest.config.js                        coverage -> coverage/lcov.info, JUnit -> reports/junit.xml
test/app.test.js                        API tests
```

## Use it

1. Copy into a new repository; replace `your-github-username` in `.github/workflows/*.yml`.
   Add repository secrets `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`
   ([setup](../../docs/docker-hub.md)).
2. Open a pull request. Expected jobs:

   | Job                       | What you see                                                                                         |
   | ------------------------- | ---------------------------------------------------------------------------------------------------- |
   | `ci / Lint, test & build` | `npm ci`, ESLint, Prettier, Vitest table, coverage vs 80%, `.tgz` package artifact                   |
   | `ci / Security / …`       | Gitleaks, Semgrep (JS/TS/Node rules), Trivy (`package-lock.json` + Dockerfile), CodeQL (public repo) |
   | `image / …`               | Docker build + Trivy scan, pushed to Docker Hub as `pr-<number>`                                     |

3. Merge → image pushed to Docker Hub (`main`, `sha-…` tags); tag `v1.0.0` → release with the npm tarball + checksums.

## The script contract

| Pipeline stage | Script         | Mode in this sample                                     |
| -------------- | -------------- | ------------------------------------------------------- |
| Lint           | `lint`         | `required` — fails if the script is missing             |
| Format         | `format:check` | `required`                                              |
| Types          | `typecheck`    | `auto` — skipped (plain JavaScript, no `tsconfig.json`) |
| Unit tests     | `test`         | `required`; must write `coverage/lcov.info`             |
| Build          | `build`        | `auto` — skipped (nothing to compile)                   |

Converting to TypeScript? Add `tsconfig.json` (the type check then runs
`tsc --noEmit` automatically) and a `build` script, and set
`build-output: dist` to upload the compiled output.

## Run the same checks locally

```bash
npm ci
npm run lint && npm run format:check && npm test
docker build -t node-service .
```

## Tune it

| Want              | Change in `pipeline.yml` (`ci` job)                              |
| ----------------- | ---------------------------------------------------------------- |
| pnpm / yarn       | commit `pnpm-lock.yaml` / `yarn.lock` instead (auto-detected)    |
| Node 24           | `node-version: "24"` or `node-version-file: .nvmrc`              |
| Private registry  | `registry-url:` + secret `NODE_AUTH_TOKEN`                       |
| Integration tests | add a `test:integration` script and `integration-test: required` |

All inputs: [docs/reference.md](../../docs/reference.md#nodejs-ciyml--nodejs-ci).
