# python-service — FastAPI on github-actions-platform

A campaign API built with FastAPI and pydantic. The pipeline lints and formats
with Ruff, type-checks with mypy, runs pytest with a coverage gate, builds a
wheel + sdist, builds and scans an image and creates releases.

## Files that matter

```text
.github/workflows/pipeline.yml          CI -> image -> release
.github/workflows/security-nightly.yml  daily full scan (CodeQL python on public repos)
pyproject.toml                          package metadata + Ruff, mypy and pytest config (used by CI)
requirements.txt / requirements-dev.txt runtime / dev dependencies (pinned)
tests/test_api.py                       unit tests (FastAPI TestClient)
tests/test_integration.py               @pytest.mark.integration — excluded in CI
```

## Use it

1. Copy into a new repository; replace `your-github-username` in `.github/workflows/*.yml`.
   Add repository secrets `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`
   ([setup](../../docs/docker-hub.md)).
2. Open a pull request. Expected jobs:

   | Job | What you see |
   |---|---|
   | `ci / Lint, test & package` | Ruff lint annotations on the diff, format check, mypy, pytest table, coverage vs 80%, `dist/` artifact |
   | `ci / Security / …` | Gitleaks, Semgrep (`p/python`), Trivy (requirements + Dockerfile), CodeQL (public repo) |
   | `image / …` | Docker build + Trivy scan, pushed to Docker Hub as `pr-<number>` |

3. Merge → image pushed to Docker Hub (`main`, `sha-…` tags); tag `v1.0.0` → release with wheel, sdist and checksums.

## How the tests are split

`pyproject.toml` declares the `integration` marker. CI passes
`test-args: -m 'not integration'`, so only fast unit tests gate pull requests.
Run integration tests against a real stack locally or in a separate job:

```bash
pip install -r requirements-dev.txt
ruff check . && ruff format --check . && mypy .
pytest -m 'not integration' --cov=app          # what CI runs
RUN_INTEGRATION=1 pytest -m integration        # integration tests
```

To run them in CI as well, add to the `ci` job:

```yaml
      run-integration-tests: true
      integration-test-command: RUN_INTEGRATION=1 pytest -m integration
```

## Tune it

| Want | Change in `pipeline.yml` (`ci` job) |
|---|---|
| Poetry | `package-manager: poetry` (commit `poetry.lock`), remove `requirements-files` |
| Black instead of Ruff format | `format-check: black` |
| Skip mypy for now | `run-type-check: false` |
| Private index | secret `PIP_EXTRA_INDEX_URL` (uncomment the `secrets:` block) |
| Library without image | delete the `image` job |

All inputs: [docs/reference.md](../../docs/reference.md#python-ciyml--python-ci).
