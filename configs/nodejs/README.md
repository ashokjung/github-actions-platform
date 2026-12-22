# Node.js defaults

Unlike Java/Python, JavaScript linters must be installed *in the project*
(they load plugins from `node_modules`). The workflow therefore runs your
`package.json` scripts and never injects its own tool versions.

Recommended scripts (names are configurable through workflow inputs):

| Script | Example | Workflow input (default) |
|---|---|---|
| `lint` | `eslint .` | `lint-script` (`lint`) |
| `format:check` | `prettier --check .` | `format-script` (`format:check`) |
| `typecheck` | `tsc --noEmit` | `typecheck-script` (`typecheck`) |
| `test` | `vitest run --coverage` / `jest --coverage` | `test-script` (`test`) |
| `build` | `tsc -p .` / `vite build` | `build-script` (`build`) |

Copy `eslint.config.mjs` and `.prettierrc.json` from this folder as a starting point.
For coverage gating, make the test script emit `coverage/lcov.info` (Jest:
`--coverage`; Vitest: `--coverage` with `@vitest/coverage-v8`).
