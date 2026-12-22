# java-service — Spring Boot + Maven on github-actions-platform

A small campaign REST API (`GET/POST /api/campaigns`, actuator health) whose
entire CI/CD comes from the platform. Nothing about Checkstyle, SpotBugs or
JaCoCo is configured in `pom.xml` — the platform injects them.

## Files that matter

```text
.github/workflows/pipeline.yml          CI -> image -> release -> deploy
.github/workflows/security-nightly.yml  daily full scan
.github/dependabot.yml                  Maven, Actions and Docker updates
Dockerfile                              packages the JAR built by CI (no Maven inside)
deploy/helm/campaign-api/               chart deployed by digest
src/test/java/...                       unit + Spring context tests
```

## Use it

1. Copy this folder into a new repository; replace `your-github-username` in
   `.github/workflows/*.yml`.
   Add repository secrets `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`
   ([setup](../../docs/docker-hub.md)).
2. Push and open a pull request. Expected jobs:

   | Job | What you see |
   |---|---|
   | `ci / Build, test & analyse` | `mvn verify` with JaCoCo, Checkstyle, SpotBugs; test table and coverage % in the summary |
   | `ci / Security / …` | Gitleaks, Semgrep, Trivy (pom.xml dependencies + Dockerfile), CodeQL (public repo), Dependency Review |
   | `image / Build, scan & publish image` | image built from the CI JAR, scanned, pushed to Docker Hub as `pr-<number>` |
   | `ci / Summary` | one table with every stage — make this the required status check |

3. Merge → image `<dockerhub-user>/<repo>` on Docker Hub with `main`, `sha-…` and `latest` tags.
4. `git tag v1.0.0 && git push origin v1.0.0` → release with the JAR + `SHA256SUMS.txt`.

### Enable deployments (optional)

1. Settings → Environments: create `development` and `production` (add
   yourself as required reviewer on `production`; public repo, or Pro for private).
2. Add environment secret `KUBECONFIG_B64` to each (`base64 -w0 kubeconfig` of a
   namespace-scoped service account — see [deployment docs](../../docs/deployment.md)).
3. Settings → Variables: `DEPLOY_ENABLED = true`.

## How "build once" works

`java-ci.yml` uploads the tested JAR as artifact `java-service-jar`.
`docker-build.yml` downloads it into `build-artifact/` and the Dockerfile only
copies it — the image contains exactly the bytes that passed the tests.

## Run the same checks locally

```bash
mvn -B verify                                            # build + tests
mvn -B org.apache.maven.plugins:maven-checkstyle-plugin:3.6.0:check \
    -Dcheckstyle.config.location=<platform>/configs/java/checkstyle.xml
mkdir -p build-artifact && cp target/*.jar build-artifact/ && docker build -t java-service .
```

## Tune it

| Want | Change in `pipeline.yml` (`ci` job) |
|---|---|
| Java 17 | `java-version: "17"` |
| Gradle | `build-tool: gradle` (commit `gradlew`) |
| Lower bar while cleaning up | `quality-mode: warning`, `coverage-threshold: 0` |
| PMD | `run-pmd: true` |
| Integration tests (Failsafe `*IT`) | `run-integration-tests: true` |
| OWASP Dependency-Check | `run-owasp-dependency-check: true` + secret `NVD_API_KEY` |
| Private Maven repo | `maven-server-id` + secrets `PACKAGE_REGISTRY_USERNAME/TOKEN` |

All inputs: [docs/reference.md](../../docs/reference.md#java-ciyml--java-ci).
