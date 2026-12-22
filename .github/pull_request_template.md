## What changes

<!-- One or two sentences. Link the issue if there is one. -->

## Type of change

- [ ] Fix (patch release)
- [ ] New input / feature, backward compatible (minor release)
- [ ] Breaking change to an input, output, secret or permission (major release — see docs/versioning.md)

## Checklist

- [ ] `./scripts/validate-workflows.sh` passes locally (yamllint, actionlint, zizmor, pinning, shellcheck, unit tests)
- [ ] New third-party actions are pinned to a full commit SHA with a `# vX.Y.Z` comment and were reviewed
- [ ] No `${{ }}` expressions inside `run:` blocks (pass values through `env:`)
- [ ] Permissions are the minimum required and declared per job
- [ ] Docs updated (`docs/configuration.md` for new inputs/outputs) and CHANGELOG entry added
- [ ] Tests added/updated (`tests/unit`, `test-actions.yml`, or `self-test.yml`)
