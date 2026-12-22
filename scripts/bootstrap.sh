#!/usr/bin/env bash
# One-time setup after you copy this repository to your own GitHub account.
#
#   ./scripts/bootstrap.sh <github-username> [repository-name]
#
# Replaces the placeholder owner `your-github-username`, and the owner the
# platform's own workflows currently point at (the repository you copied), in
# every workflow, action, template, doc and config so that internal references
# such as
#   your-github-username/github-actions-platform/actions/setup-java-project@v1
# point at your copy. Also updates that owner in CODEOWNERS, zizmor.yml and the
# pin-policy allow list. LICENSE is left alone. Safe to re-run.
# Works with the bash 3.2 that ships with macOS.
set -euo pipefail

owner="${1:?usage: bootstrap.sh <github-username> [repo-name]}"
repo="${2:-github-actions-platform}"

if [[ ! "$owner" =~ ^[A-Za-z0-9]([A-Za-z0-9-]{0,37}[A-Za-z0-9])?$ ]]; then
  echo "error: '$owner' is not a valid GitHub username" >&2
  exit 1
fi
if [[ ! "$repo" =~ ^[A-Za-z0-9._-]+$ ]]; then
  echo "error: '$repo' is not a valid repository name" >&2
  exit 1
fi

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"

# Owners the platform's own workflows reference today, other than the target.
previous=()
while IFS= read -r o; do
  [[ -n "$o" && "$o" != "$owner" && "$o" != your-github-username ]] && previous+=("$o")
done < <(grep -rhoE '[A-Za-z0-9][A-Za-z0-9-]*/github-actions-platform/(actions|\.github)/' .github/workflows 2>/dev/null \
  | cut -d/ -f1 | sort -u || true)

sed_args=(
  -e "s#your-github-username/github-actions-platform#${owner}/${repo}#g"
  -e "s#your-github-username#${owner}#g"
)
grep_args=(-e 'your-github-username')
for prev in ${previous[@]+"${previous[@]}"}; do
  sed_args+=(
    -e "s#(^|[^A-Za-z0-9-])${prev}/github-actions-platform#\1${owner}/${repo}#g"
    -e "s#\"${prev}/\*\"#\"${owner}/*\"#g"
    -e "s#--allow-owner ${prev}([^A-Za-z0-9-]|$)#--allow-owner ${owner}\1#g"
    -e "s#@${prev}([^A-Za-z0-9-]|$)#@${owner}\1#g"
  )
  grep_args+=(-e "$prev")
done

files=()
while IFS= read -r f; do
  files+=("$f")
done < <(grep -rIlE --exclude-dir=.git --exclude-dir=node_modules --exclude-dir=__pycache__ \
  --exclude-dir=.platformvenv --exclude-dir=.venv --exclude=bootstrap.sh --exclude=LICENSE \
  "${grep_args[@]}" . || true)

for f in ${files[@]+"${files[@]}"}; do
  sed -E -i.bak "${sed_args[@]}" "$f"
  rm -f "${f}.bak"
done

if [[ ${#previous[@]} -gt 0 ]]; then
  echo "Replaced previous owner(s): ${previous[*]}"
fi
echo "Updated ${#files[@]} file(s) to use ${owner}/${repo}."
echo "Next: commit, push, then create the first release:"
echo "  git tag v1.0.0 && git push origin v1.0.0   # release-platform.yml moves the v1 tag"
