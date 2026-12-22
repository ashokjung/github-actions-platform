
#!/usr/bin/env python3
"""Decide image name, registry login and push policy for docker-build.yml.

All values arrive through environment variables (never the command line):

  REGISTRY            dockerhub | ghcr | <custom host>
  IMAGE_NAME          optional repository path (e.g. myuser/my-app)
  REPOSITORY          github.repository (owner/repo)
  REPO_NAME           repository name
  DOCKERHUB_USERNAME  Docker Hub username secret (may be empty)
  HAS_CREDENTIALS     "true" when the registry credentials are available
  WANT_PUSH           push input
  PUSH_PRS            push-pull-requests input
  EVENT               github.event_name
  HEAD_REPO           github.event.pull_request.head.repo.full_name (PRs)
  ACTOR               github.actor
  PRIVATE             github.event.repository.private
  ATTEST              auto | always | never

Push policy
  * push / tag / manual / schedule events: push when `push` is true.
    Missing credentials is an ERROR (a merge must never silently skip publishing).
  * pull requests from a branch of the same repository: push when `push` and
    `push-pull-requests` are true (tags: pr-<n>, sha-<commit>).
  * pull requests from forks or Dependabot: never push (they receive no
    secrets); build + scan only, with a notice.

Outputs (GITHUB_OUTPUT): image, host, push, login, attest, reason.
"""
from __future__ import annotations

import os
import re
import sys

DOCKERHUB_REPO = re.compile(r"^[a-z0-9]+(?:[._-][a-z0-9]+)*/[a-z0-9]+(?:[._-][a-z0-9]+)*$")


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def plan(e: dict[str, str]) -> tuple[dict[str, str], list[str], list[str]]:
    errors: list[str] = []
    notices: list[str] = []
    registry = e.get("REGISTRY", "dockerhub")
    image_name = e.get("IMAGE_NAME", "")
    has_creds = e.get("HAS_CREDENTIALS") == "true"
    event = e.get("EVENT", "")
    is_pr = event.startswith("pull_request")
    head_repo = e.get("HEAD_REPO", "")
    fork_pr = is_pr and bool(head_repo) and head_repo != e.get("REPOSITORY", "")
    dependabot = e.get("ACTOR", "") == "dependabot[bot]"

    if registry == "dockerhub":
        host = "docker.io"
        namespace = e.get("DOCKERHUB_USERNAME", "")
        if image_name:
            name = image_name
        elif namespace:
            name = f"{namespace}/{e.get('REPO_NAME', '')}"
        else:
            name = ""
            if not (is_pr and (fork_pr or dependabot)):
                errors.append("registry=dockerhub needs the DOCKERHUB_USERNAME secret (or the image-name input).")
            name = f"local/{e.get('REPO_NAME', 'image')}"  # build/scan-only placeholder
        name = name.lower()
        if not name.startswith("local/") and not DOCKERHUB_REPO.match(name):
            errors.append(f"Docker Hub image '{name}' must be exactly <namespace>/<repository> (lowercase letters, digits, . _ -).")
    elif registry == "ghcr":
        host = "ghcr.io"
        name = (image_name or e.get("REPOSITORY", "")).lower()
    else:
        host = registry
        name = (image_name or e.get("REPOSITORY", "")).lower()

    want_push = e.get("WANT_PUSH") == "true"
    push = False
    reason = ""
    if not want_push:
        reason = "push input is false"
    elif is_pr:
        if fork_pr:
            reason = "pull request from a fork: secrets are not available, build and scan only"
        elif dependabot:
            reason = "Dependabot pull request: Actions secrets are not available, build and scan only"
        elif e.get("PUSH_PRS") != "true":
            reason = "push-pull-requests is false"
        elif not has_creds:
            reason = "registry credentials are not available to this pull request"
            notices.append("Pull request image not pushed: add the registry secrets (DOCKERHUB_USERNAME / DOCKERHUB_TOKEN) to the repository.")
        else:
            push, reason = True, "pull request from this repository"
    else:
        if has_creds or registry == "ghcr":
            push, reason = True, f"{event} event"
        else:
            errors.append("Image push is enabled but registry credentials are missing. Add the DOCKERHUB_USERNAME and "
                          "DOCKERHUB_TOKEN repository secrets (Settings -> Secrets and variables -> Actions) and pass them "
                          "to the workflow, or set push: false.")

    if not push and reason:
        notices.append(f"Image will not be pushed: {reason}.")

    # Log in whenever credentials exist: authenticated Docker Hub pulls of base images
    # have a much higher rate limit, even for build-and-scan-only runs.
    login = has_creds if registry != "ghcr" else push

    attest_mode = e.get("ATTEST", "auto")
    attest = push and (attest_mode == "always" or (attest_mode == "auto" and e.get("PRIVATE") != "true"))

    out = {"image": f"{host}/{name}", "host": host, "push": str(push).lower(), "login": str(login).lower(),
           "attest": str(attest).lower(), "reason": reason}
    return out, errors, notices


def main() -> int:
    keys = ["REGISTRY", "IMAGE_NAME", "REPOSITORY", "REPO_NAME", "DOCKERHUB_USERNAME", "HAS_CREDENTIALS", "WANT_PUSH",
            "PUSH_PRS", "EVENT", "HEAD_REPO", "ACTOR", "PRIVATE", "ATTEST"]
    out, errors, notices = plan({k: env(k) for k in keys})
    for n in notices:
        print(f"::notice title=Image push::{n}")
    for err in errors:
        print(f"::error title=Image configuration::{err}")
    if errors:
        return 1
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as fh:
            fh.writelines(f"{k}={v}\n" for k, v in out.items())
    print(" ".join(f"{k}={v}" for k, v in out.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
