#!/usr/bin/env bash
# Install a pinned, checksum-verified CLI tool from its official GitHub release.
#
#   usage: install_tool.sh <gitleaks|trivy|syft|actionlint>
#
# Why binaries instead of the vendors' GitHub Actions?
#   * The version AND the sha256 are pinned here, so a re-tagged or compromised
#     upstream release cannot change what runs in your pipeline.
#   * The gitleaks action needs a licence key for organisation accounts; the
#     binary is MIT licensed and free everywhere.
#
# Bumping a version: update VERSION and both SHA256 values from the release's
# checksums file, then run the platform validation workflow.
set -euo pipefail

tool="${1:?usage: install_tool.sh <tool>}"

case "${RUNNER_ARCH:-X64}" in
  X64) arch=amd64 ;;
  ARM64) arch=arm64 ;;
  *) echo "::error::Unsupported runner architecture '${RUNNER_ARCH}'. Supported: X64, ARM64."; exit 1 ;;
esac

case "$tool" in
  gitleaks)
    version=8.30.1
    if [[ $arch == amd64 ]]; then file="gitleaks_${version}_linux_x64.tar.gz"; sha=551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb
    else file="gitleaks_${version}_linux_arm64.tar.gz"; sha=e4a487ee7ccd7d3a7f7ec08657610aa3606637dab924210b3aee62570fb4b080; fi
    url="https://github.com/gitleaks/gitleaks/releases/download/v${version}/${file}"
    ;;
  trivy)
    version=0.77.0
    if [[ $arch == amd64 ]]; then file="trivy_${version}_Linux-64bit.tar.gz"; sha=c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6
    else file="trivy_${version}_Linux-ARM64.tar.gz"; sha=fd74c0251b136a68532f1cdbe38c3a52c2da1b4f11b0b81f643babfbc36ca595; fi
    url="https://github.com/aquasecurity/trivy/releases/download/v${version}/${file}"
    ;;
  syft)
    version=1.58.0
    if [[ $arch == amd64 ]]; then file="syft_${version}_linux_amd64.tar.gz"; sha=8bf6b1b9f1cd0b9eaca595f8f4b45f5d2815850a5b0f78d31fac0023772d24e8
    else file="syft_${version}_linux_arm64.tar.gz"; sha=3d9c44f7ce58599d3bd81461dfec1db79d0df5590485376831b079896448b1e2; fi
    url="https://github.com/anchore/syft/releases/download/v${version}/${file}"
    ;;
  actionlint)
    version=1.7.12
    if [[ $arch == amd64 ]]; then file="actionlint_${version}_linux_amd64.tar.gz"; sha=8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8
    else file="actionlint_${version}_linux_arm64.tar.gz"; sha=325e971b6ba9bfa504672e29be93c24981eeb1c07576d730e9f7c8805afff0c6; fi
    url="https://github.com/rhysd/actionlint/releases/download/v${version}/${file}"
    ;;
  *)
    echo "::error::Unknown tool '${tool}'. Supported: gitleaks, trivy, syft, actionlint."
    exit 1
    ;;
esac

if [[ "$(uname -s)" != "Linux" ]]; then
  echo "::error::install_tool.sh supports Linux runners only (got $(uname -s))."
  exit 1
fi

bin_dir="${RUNNER_TOOL_CACHE:-${RUNNER_TEMP:-/tmp}}/platform-bin/${tool}/${version}"
if [[ -x "${bin_dir}/${tool}" ]]; then
  echo "${tool} ${version} already installed at ${bin_dir}"
else
  mkdir -p "${bin_dir}"
  tmp="$(mktemp -d)"
  trap 'rm -rf "$tmp"' EXIT
  echo "Downloading ${url}"
  curl --fail --silent --show-error --location --retry 3 --retry-delay 2 -o "${tmp}/${file}" "${url}"
  echo "${sha}  ${tmp}/${file}" | sha256sum --check --strict -
  tar -xzf "${tmp}/${file}" -C "${tmp}" "${tool}"
  install -m 0755 "${tmp}/${tool}" "${bin_dir}/${tool}"
fi

if [[ -n "${GITHUB_PATH:-}" ]]; then
  echo "${bin_dir}" >> "${GITHUB_PATH}"
fi
if [[ -n "${GITHUB_OUTPUT:-}" ]]; then
  {
    echo "path=${bin_dir}/${tool}"
    echo "version=${version}"
  } >> "${GITHUB_OUTPUT}"
fi
echo "Installed ${tool} ${version} -> ${bin_dir}/${tool}"
