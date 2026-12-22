# Versioning and releases

## Semantic versioning

| Change | Release | Examples |
|---|---|---|
| Breaking | **major** (`v2.0.0`) | removing/renaming an input, output or secret; changing a default in a way that fails previously-green builds; requiring a new permission |
| Backward-compatible feature | minor (`v1.4.0`) | new optional input, new workflow/action, new scanner behind a flag |
| Fix | patch (`v1.4.1`) | bug fix, tool version bump that doesn't change gates, docs |

Tightening a security default (e.g. a new scanner that can fail builds) is
shipped **off by default in a minor**, announced, and turned on in the next
**major**.

## Tags

* Immutable release tags: `v1.0.0`, `v1.4.2`, `v1.5.0-rc.1`.
* Floating major tag: `v1` — moved by `release-platform.yml` on every stable
  release. Never move it by hand.

Consumers choose their stability:

| Ref | Gets | Use for |
|---|---|---|
| `@v1` | all compatible updates | most repositories |
| `@v1.4.2` | exactly that release (nested actions still follow `@v1`) | change-controlled repos |
| `@<commit-sha>` | exactly that workflow file | maximum control; combine with Dependabot `github-actions` updates |

## Release flow

```bash
# 1. merge PRs to main (validate-platform, test-actions, self-test green)
# 2. update CHANGELOG.md
git tag v1.5.0 && git push origin v1.5.0
```

`release-platform.yml` then re-runs validation and the composite-action tests
on the tag, creates the GitHub Release with generated notes and moves `v1`.

### Release candidates

```bash
git tag v1.5.0-rc.1 && git push origin v1.5.0-rc.1
```

Pre-releases never move `v1`. Point a pilot repository at
`@v1.5.0-rc.1` to try the new workflow logic first.

### How changes are tested before release

| Change in | Tested by | Notes |
|---|---|---|
| `scripts/` | unit tests (`tests/unit`) | every PR |
| `actions/` | `test-actions.yml` with local `./actions/…` paths | every PR — tests the PR's code |
| `.github/workflows/*-ci.yml` etc. | `self-test.yml` runs them against `examples/` | the workflows call `…/actions/x@v1`, i.e. the **released** actions |

So a PR that changes a composite action *and* a workflow that depends on the
new behaviour must be released in two steps: ship the action change (minor),
then the workflow change. Or tag an RC and test the pilot against it.

## Self-repository references

GitHub added a `uses: $/path` "self-repository" syntax in July 2026 that
resolves sibling actions and workflows at the exact commit being run. It would
remove the `your-github-username/…@v1` coupling described above. It is **not
used yet** because actionlint (enforced in CI) does not recognise it. When
actionlint supports it:

1. Replace `your-github-username/github-actions-platform/actions/` with `$/actions/`
   and nested workflow calls with `$/.github/workflows/`.
2. Remove `self-repository: disable` from `zizmor.yml`.
3. Ship as a **minor** release (no consumer-visible change) after verifying it
   on a pilot repository; keep a note for GitHub Enterprise Server users, which
   may not support the syntax.

## Deprecation policy

1. Mark the input/workflow deprecated in its `description` and emit
   `::warning::` when it is used.
2. Keep it working for at least one minor release and 30 days.
3. Remove it in the next major; document the migration in `CHANGELOG.md` and
   [governance.md](governance.md#migration-between-major-versions).
