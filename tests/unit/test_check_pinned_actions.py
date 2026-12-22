import re
from conftest import ROOT

import check_pinned_actions as cpa

SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"


def test_detects_unpinned(tmp_path):
    wf = tmp_path / "wf.yml"
    wf.write_text(f"""
jobs:
  a:
    steps:
      - uses: actions/checkout@{SHA} # v7.0.1
      - uses: actions/setup-node@v4
      - uses: ./actions/local
      - uses: docker://alpine:3.20
      - uses: docker://alpine@sha256:{'a' * 64}
      - uses: github/codeql-action/init@main
      - uses: my-user/github-actions-platform/actions/x@v1
""")
    problems = cpa.violations(wf, {"my-user"})
    assert len(problems) == 3
    assert any("setup-node@v4" in p for p in problems)
    assert any("codeql-action/init@main" in p for p in problems)
    assert any("alpine:3.20" in p for p in problems)


def test_repository_is_fully_pinned():
    # The platform itself must pass its own policy. Its own actions are called at
    # @v1 under the placeholder owner (templates, samples) or the owner the
    # workflows were bootstrapped to; everything else must be SHA-pinned.
    owners = {"your-github-username"}
    for wf in (ROOT / ".github/workflows").glob("*.yml"):
        owners.update(re.findall(r"([A-Za-z0-9][A-Za-z0-9-]*)/github-actions-platform/(?:actions|\.github)/", wf.read_text()))
    args = [a for o in sorted(owners) for a in ("--allow-owner", o)]
    assert cpa.main([*args, ".github/workflows", "actions", "templates"]) == 0
