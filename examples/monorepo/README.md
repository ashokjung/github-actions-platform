# Example: monorepo layout

```text
repository/
  .github/platform-monorepo.json   <- copy of platform-monorepo.json in this folder
  services/campaign-api/           (java, depends on libraries/common-java)
  services/notification-api/       (python, depends on libraries/common-python)
  services/payment-api/            (java, depends on libraries/common-java)
  frontend/customer-portal/        (react)
  frontend/admin-portal/           (angular)
  libraries/common-java/
  libraries/common-python/
```

| Change | Projects built |
|---|---|
| `services/campaign-api/**` | campaign-api |
| `libraries/common-java/**` | common-java, campaign-api, payment-api |
| `frontend/customer-portal/**` | customer-portal only (no backend rebuild) |
| `.github/workflows/**` | everything |
| scheduled / manual run | everything |

Security scanning always covers the **whole repository**, whatever changed.
Caller workflow: `templates/monorepo/ci.yml`. Logic: `scripts/detect_changes.py`
(unit tested in `tests/unit/test_detect_changes.py`).
