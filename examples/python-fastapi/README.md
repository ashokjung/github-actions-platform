# Example: FastAPI service

Consumer example for `python-ci.yml` (pip) and `docker-build.yml`.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
ruff check . && ruff format --check . && mypy . && pytest --cov=app
uvicorn app.main:app --reload
```

The caller workflow is in `templates/python/ci.yml` (copy it to `.github/workflows/ci.yml`).
