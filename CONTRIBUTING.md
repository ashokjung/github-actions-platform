# Contributing

## Workflow

1. Branch from `main`.
2. Make the change following [docs/governance.md](docs/governance.md).
3. Run the checks locally:

   ```bash
   ./scripts/validate-workflows.sh
   ```

4. If you changed inputs/outputs: `python3 scripts/generate_docs.py`.
5. Add a `CHANGELOG.md` entry under **Unreleased** (Added / Changed / Fixed /
   Security / Breaking).
6. Open a pull request; fill in the template. `validate-platform`,
   `test-actions` and `self-test` must be green.

## Rules of thumb

* Pin third-party actions to a commit SHA with a version comment.
* `permissions: {}` at the top, minimal grants per job.
* No `${{ }}` in `run:` — use `env:`.
* Put logic in `scripts/` with unit tests rather than in long inline shell.
* Every enabled control fails clearly when it cannot run.
* Keep backward compatibility inside a major version ([docs/versioning.md](docs/versioning.md)).

## Testing

See [docs/testing.md](docs/testing.md).
