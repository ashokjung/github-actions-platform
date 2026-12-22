# Security model

## Non-negotiable controls and how they are enforced

| # | Control | Enforcement |
|---|---|---|
| 1 | Third-party actions pinned to full commit SHAs | every `uses:` line; `scripts/check_pinned_actions.py` + zizmor `unpinned-uses` (hash-pin policy) in CI; Dependabot updates SHAs |
| 2 | Least-privilege `GITHUB_TOKEN` | `permissions: {}` at workflow level, explicit per-job grants; zizmor `excessive-permissions` |
| 3 | No credentials in YAML/code | secrets only via `secrets:`; Gitleaks on every run (history for PRs/pushes) |
| 4 | No secrets to untrusted PR code | platform workflows never use `pull_request_target`; fork PRs get a read-only token and no secrets; SARIF upload is skipped for fork PRs |
| 5 | No privileged `pull_request_target` checkout | not used anywhere; zizmor `dangerous-triggers` |
| 6 | Build/test separated from publish/deploy | `docker-build.yml` and `deploy-helm.yml` are separate jobs with their own permissions; PRs never deploy; PR images are pushed only from same-repository branches after a passing scan |
| 7 | OIDC instead of long-lived cloud keys | `deploy-helm.yml` `auth: aws-eks` uses `id-token: write` + role assumption |
| 8 | Validate all inputs | `actions/validate-inputs` (choices, relative paths inside the workspace, numbers, versions, regexes) before any work |
| 9 | No unsafe expression interpolation | no `${{ }}` inside `run:`; values pass through `env:`; zizmor `template-injection` |
| 10 | Immutable artifacts for deployment | `deploy-helm.yml` requires `image-digest`; chart renders `repo@sha256:…` |
| 11 | Scan images before publishing | `docker-build.yml` builds locally, Trivy-scans, then pushes |
| 12 | SBOMs | Syft SPDX + CycloneDX for source (security-scan) and pushed images |
| 13 | Report retention policy | `retention-days` inputs (default 14 days build, 30 days security) |
| 14 | Enabled checks never skip silently | missing reports/lockfiles/scripts fail with explicit errors |
| 15 | Third-party action review | [governance.md](governance.md#approved-third-party-actions) |

Additionally: `persist-credentials: false` on every checkout (zizmor
`artipacked`), credentials for private NuGet feeds are written outside the
workspace, kubeconfig is written with `umask 077` to `$RUNNER_TEMP`.

## Scanner coverage and limits

No single scanner covers every risk. What each one does — and does not — catch:

| Tool | Catches | Does not catch / caveats |
|---|---|---|
| **Gitleaks** | API tokens, cloud keys, private keys, passwords committed to git history or present in build output (frontend bundles) | secrets encoded/encrypted; secrets that never touched git; custom formats without a rule (add them in `.gitleaks.toml`) |
| **Semgrep OSS** | injection, unsafe deserialization, weak crypto, framework misuse in Java, C#, Python, JS/TS | inter-file taint flows (Pro engine only); business logic flaws |
| **CodeQL** | deep data-flow SAST (`security-extended` queries) | free on public repos only; private repos need GitHub Advanced Security |
| **Trivy (fs)** | known CVEs in lockfiles/manifests; Dockerfile, Kubernetes, Terraform misconfiguration | vulnerabilities without a CVE; with `ignore-unfixed` (default) CVEs without a fix |
| **Trivy (image)** | OS package and application CVEs in the built image | runtime configuration |
| **Dependency Review** | vulnerable or disallowed-licence dependencies *introduced by a PR* | only on PRs; private repos need GHAS |
| **OWASP Dependency-Check** (optional, Maven) | CVEs via CPE matching in the NVD | slower; false positives from CPE matching; needs `NVD_API_KEY` for reasonable speed |
| **Syft** | inventory (SBOM), not vulnerabilities | feed the SBOM to Grype/Dependency-Track for continuous monitoring |

## Gates

All gates share `scripts/security_gate.py`:

* `fail-on` (default `CRITICAL,HIGH`) blocks; `MEDIUM` is reported as warning.
* `security-mode: warning` reports without failing (onboarding).
* Gitleaks findings are always CRITICAL.
* A scanner that did not produce its report **fails** the gate.

### Accepting a risk

| Scanner | Mechanism |
|---|---|
| Gitleaks | `.gitleaks-baseline.json` (generate with `gitleaks git --report-path .gitleaks-baseline.json`) or `[[allowlists]]` in `.gitleaks.toml`; inline `gitleaks:allow` comment |
| Trivy | `.trivyignore` with CVE id, reason and review date (see `configs/security/.trivyignore.example`) |
| Semgrep | `.semgrepignore` for paths, `# nosemgrep: rule-id` inline |
| CodeQL | dismiss in the Security tab with a reason |

Every exception should carry an owner and an expiry date in a comment.

## Pull-request threat model

| Scenario | Token | Secrets | Push image | Deploy | SARIF upload |
|---|---|---|---|---|---|
| PR from a branch in the same repo | as granted by the caller | yes (repo secrets) | yes, `pr-<n>` tag after scan (`push-pull-requests`) | no | public repos |
| PR from a fork (`pull_request`) | read-only | none | no (build + scan only) | no | no |
| Dependabot PR | read-only | Dependabot secrets only | no (build + scan only) | no | no |
| `pull_request_target` | — | — | not used by the platform | — | — |
| push to main / tag | as granted | yes | yes (after scan) | yes (environment rules) | public repos |

Consumers must not add `pull_request_target` workflows that check out PR code.

## Supply chain of the platform itself

* Platform workflows pin all third-party actions by SHA; the platform's own
  actions are referenced by the `v1` tag that only the release workflow moves.
  Consumers wanting full immutability can pin the platform by commit SHA:
  `uses: your-github-username/github-actions-platform/.github/workflows/java-ci.yml@<sha>`
  (note: the nested `@v1` action references still float within v1).
* `zizmor` runs in CI on every change; `actionlint` with shellcheck checks
  every `run:` block.
* `platform-security.yml` scans the platform with its own security workflow
  (CodeQL for Actions + Python, Semgrep GitHub Actions rules).

## Reporting a vulnerability

See [SECURITY.md](../SECURITY.md).
