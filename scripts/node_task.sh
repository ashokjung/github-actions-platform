#!/usr/bin/env bash
# Run a package.json script with the detected package manager, honouring a
# tri-state "mode" so that enabled checks never skip silently:
#
#   node_task.sh <label> <script-name> <mode> [extra args...]
#
#   mode=auto      run the script if package.json defines it, otherwise print a notice
#   mode=required  the script is REQUIRED: fail with a clear error when it is missing
#   mode=off       do nothing
#
# Environment: PM (npm|pnpm|yarn). Run from the project's working directory.
set -euo pipefail

label="${1:?label}"
script="${2:?script name}"
mode="${3:?mode}"
shift 3

case "$mode" in
  off) echo "${label}: disabled"; exit 0 ;;
  auto|required) ;;
  *) echo "::error::${label}: mode must be auto, required or off (got '${mode}')"; exit 1 ;;
esac

if [[ ! -f package.json ]]; then
  echo "::error::${label}: package.json not found in $(pwd)"
  exit 1
fi

has_script="$(SCRIPT_NAME="$script" node -e 'const p=require("./package.json");process.stdout.write(p.scripts&&p.scripts[process.env.SCRIPT_NAME]?"yes":"no")')"

if [[ "$has_script" != "yes" ]]; then
  if [[ "$mode" == "required" ]]; then
    echo "::error title=${label} not configured::package.json has no \"${script}\" script, but ${label} is required. Add the script or set the input to 'auto' or 'off'."
    exit 1
  fi
  echo "::notice title=${label} skipped::package.json has no \"${script}\" script (mode=auto)."
  exit 0
fi

pm="${PM:-npm}"
echo "Running ${label}: ${pm} run ${script} $*"
case "$pm" in
  npm)  if [[ $# -gt 0 ]]; then npm run "$script" -- "$@"; else npm run "$script"; fi ;;
  pnpm) pnpm run "$script" "$@" ;;
  yarn) yarn run "$script" "$@" ;;
  *) echo "::error::Unsupported package manager '${pm}'"; exit 1 ;;
esac
