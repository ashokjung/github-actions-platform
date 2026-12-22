# Example: React + Vite + TypeScript

Consumer example for `frontend-ci.yml` (framework: react).

| Script                 | What CI runs                                                                 |
| ---------------------- | ---------------------------------------------------------------------------- |
| `npm run lint`         | oxlint (swap for ESLint if you prefer: the workflow only calls the script)   |
| `npm run format:check` | Prettier                                                                     |
| `npm run typecheck`    | `tsc -b`                                                                     |
| `npm test`             | Vitest + coverage (`coverage/lcov.info`) + JUnit (`reports/junit.xml`)       |
| `npm run build`        | production bundle in `dist/` (uploaded as the artifact, scanned for secrets) |
| `npm run test:e2e`     | Playwright (enable with `run-e2e: true`)                                     |

Caller workflow: `templates/react/ci.yml`.
