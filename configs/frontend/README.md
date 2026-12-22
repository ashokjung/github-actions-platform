# Frontend defaults

The frontend workflow runs the same `package.json` scripts as the Node.js
workflow (see `../nodejs/README.md`) plus:

| Script | Purpose | Workflow input (default) |
|---|---|---|
| `build` | production build (`vite build`, `ng build`, `vue-cli-service build`) | `build-script` |
| `test:e2e` | Playwright end-to-end tests | `e2e-script`, enabled with `run-e2e: true` |

Default build output directories by framework (override with `build-output`):

| framework | output |
|---|---|
| react (Vite) | `dist` |
| react (Create React App) | `build` |
| vue | `dist` |
| angular | `dist/<project>/browser` (set `build-output` explicitly) |
| generic | `dist` |

**Never put secrets in client-side environment variables** (`VITE_*`,
`REACT_APP_*`, `NG_APP_*`): everything in those ends up in the public bundle.
The frontend workflow scans the built bundle with Gitleaks to catch mistakes.
