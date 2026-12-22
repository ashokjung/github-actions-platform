# Pinned tool versions

| Tool | Version | Where pinned | How to bump |
|---|---|---|---|
| gitleaks | 8.30.1 | `scripts/install_tool.sh` (version + sha256) | copy sha256 from the release `checksums.txt` |
| trivy | 0.77.0 | `scripts/install_tool.sh` | same |
| syft | 1.58.0 | `scripts/install_tool.sh` | same |
| actionlint | 1.7.12 | `scripts/install_tool.sh` | same |
| semgrep | 1.190.0 | `actions/semgrep-scan` input default | PyPI |
| zizmor | 1.33.1 | `validate-platform.yml` | PyPI |
| ruff / mypy / pytest / pytest-cov / black / build | see `configs/python/tool-requirements.txt` | | PyPI |
| JaCoCo / Checkstyle / SpotBugs / PMD Maven plugins | see `java-ci.yml` env block | | Maven Central |
| Helm | v4.3.3 | `deploy-helm.yml` input default | helm.sh |
| GitHub Actions | commit SHAs | every `uses:` line | Dependabot (`.github/dependabot.yml`) |

Never bump a scanner by changing only the version: the sha256 check will (correctly) fail.
