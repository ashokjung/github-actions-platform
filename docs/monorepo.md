# Monorepo support

## Configuration

Create `.github/platform-monorepo.json` (example:
[`examples/monorepo/platform-monorepo.json`](../examples/monorepo/platform-monorepo.json)):

```json
{
  "projects": {
    "campaign-api":    { "path": "services/campaign-api", "type": "java", "dependsOn": ["common-java"] },
    "customer-portal": { "path": "frontend/customer-portal", "type": "frontend" },
    "admin-portal":    { "path": "frontend/admin-portal", "type": "frontend", "with": { "build-output": "dist/admin-portal/browser" } },
    "common-java":     { "path": "libraries/common-java", "type": "java" }
  },
  "globalTriggers": [".github/workflows/**", ".github/platform-monorepo.json"]
}
```

| Field | Meaning |
|---|---|
| `path` | project directory; a change anywhere below it affects the project |
| `type` | `java`, `python`, `dotnet`, `nodejs` or `frontend` — selects the matrix output |
| `dependsOn` | projects this one depends on; changes propagate **transitively** to dependents |
| `triggers` | extra globs (e.g. `["proto/**"]`) that also affect the project |
| `with` | extra keys copied into the matrix entry (e.g. `build-output`, `framework`) |
| `globalTriggers` | globs that rebuild **everything** (CI config, root build files) |

The config is validated (unknown dependencies, missing fields and dependency
cycles fail the job).

## Rules

* Unknown base (first push of a branch, force-push without merge base,
  `schedule`, `workflow_dispatch`) → everything is built.
* Changes only in docs or unrelated folders → nothing is built (the
  security scan still runs).
* `services/campaign-api-v2/` does **not** match `services/campaign-api`
  (paths are matched on directory boundaries).
* **Security scanning is never filtered**: the template runs
  `security-scan.yml` on the whole repository for every event.

## Workflow

See [`templates/monorepo/ci.yml`](../templates/monorepo/ci.yml): a `changes`
job (`actions/detect-changes`, needs `fetch-depth: 0`), then one matrix job per
type calling the language workflow with `working-directory: ${{ matrix.path }}`
and a unique `artifact-name: ${{ matrix.name }}`, then the repository-wide
security job.

Each project gets independent artifacts (and, with a `docker-build.yml` matrix
over `matrix.path`, independent images).

## Logic and tests

`scripts/detect_changes.py` is unit-tested in
`tests/unit/test_detect_changes.py` (service change, shared library
propagation, frontend isolation, prefix safety, global triggers, unknown base,
docs-only changes).
