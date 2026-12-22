# Test fixture: intentionally vulnerable dependency

`lodash@4.17.15` has known HIGH severity advisories (e.g. CVE-2020-8203,
prototype pollution, fixed in 4.17.19). Used by `test-actions.yml` to prove
that the Trivy gate fails. Never install this package.
