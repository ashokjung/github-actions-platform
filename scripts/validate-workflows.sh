#!/usr/bin/env bash
# Run every static check that CI runs, locally.
#
#   ./scripts/validate-workflows.sh
#
# Requires: actionlint, zizmor, yamllint, shellcheck, python3 + pytest + pyyaml.
# Markdown lint also needs Node.js (npx); it is skipped with a warning without it.
#   pipx install zizmor yamllint shellcheck-py   (or: pip install ...)
#   pip install -r tests/requirements.txt
#   brew install actionlint, go install github.com/rhysd/actionlint/cmd/actionlint@latest
#   or ./scripts/install_tool.sh actionlint (Linux)
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1

# Platform-owned references may float at @v1: the owner the workflows point at,
# and the your-github-username placeholder used by samples/ and templates/.
owner_args=(--allow-owner your-github-username)
while IFS= read -r o; do
  [[ -n "$o" ]] && owner_args+=(--allow-owner "$o")
done < <(grep -rhoE '[A-Za-z0-9][A-Za-z0-9-]*/github-actions-platform/(actions|\.github)/' .github/workflows actions 2>/dev/null \
  | cut -d/ -f1 | sort -u || true)

status=0
missing=()
for tool in yamllint actionlint zizmor shellcheck python3; do
  command -v "$tool" >/dev/null 2>&1 || missing+=("$tool")
done
if [[ ${#missing[@]} -gt 0 ]]; then
  echo "Missing tool(s): ${missing[*]}"
  echo "Run 'make setup' (installs them into .platformvenv), or activate it: source .platformvenv/bin/activate"
  echo
fi

run() {
  local name="$1"; shift
  echo "==> ${name}"
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "    FAILED: ${name} ($1 is not installed; run 'make setup')"; status=1; return
  fi
  if "$@"; then echo "    ok"; else echo "    FAILED: ${name}"; status=1; fi
}

run "yamllint"            yamllint --strict .
run "actionlint"          actionlint -shellcheck= -pyflakes=
run "actionlint+shellcheck" actionlint
run "zizmor"              zizmor --offline --config zizmor.yml .github/workflows actions
run "pinned actions"      python3 scripts/check_pinned_actions.py "${owner_args[@]}"
run "shellcheck scripts"  shellcheck scripts/*.sh
run "reference docs"      python3 scripts/generate_docs.py --check
if command -v npx >/dev/null 2>&1; then
  run "markdown lint"     npx --yes markdownlint-cli2@0.25.0 "**/*.md" "#**/node_modules" \
                            "#examples/react-app/README.md" "#.platformvenv" "#.venv" "#.local-ci"
else
  echo "==> markdown lint"
  echo "    SKIPPED: npx not found (install Node.js); CI still runs it"
fi
run "unit tests"          python3 -m pytest -q tests/unit

exit $status
