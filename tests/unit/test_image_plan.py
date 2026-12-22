import image_plan as ip
import pytest

BASE = {
    "REGISTRY": "dockerhub", "IMAGE_NAME": "", "REPOSITORY": "Octo-Dev/Campaign-API", "REPO_NAME": "Campaign-API",
    "DOCKERHUB_USERNAME": "octodev", "HAS_CREDENTIALS": "true", "WANT_PUSH": "true", "PUSH_PRS": "true",
    "EVENT": "push", "HEAD_REPO": "", "ACTOR": "octo-dev", "PRIVATE": "false", "ATTEST": "auto",
}


def run(**overrides):
    return ip.plan({**BASE, **overrides})


def test_merge_to_main_pushes_to_docker_hub_lowercased():
    out, errors, _ = run()
    assert errors == []
    assert out["image"] == "docker.io/octodev/campaign-api"
    assert out["push"] == "true" and out["login"] == "true" and out["attest"] == "true"


def test_pr_from_same_repo_pushes():
    out, errors, _ = run(EVENT="pull_request", HEAD_REPO="Octo-Dev/Campaign-API")
    assert errors == [] and out["push"] == "true"


def test_pr_push_can_be_disabled():
    out, _, notices = run(EVENT="pull_request", HEAD_REPO="Octo-Dev/Campaign-API", PUSH_PRS="false")
    assert out["push"] == "false" and any("push-pull-requests is false" in n for n in notices)


@pytest.mark.parametrize("extra", [
    {"HEAD_REPO": "stranger/Campaign-API", "HAS_CREDENTIALS": "false", "DOCKERHUB_USERNAME": ""},
    {"HEAD_REPO": "Octo-Dev/Campaign-API", "ACTOR": "dependabot[bot]", "HAS_CREDENTIALS": "false", "DOCKERHUB_USERNAME": ""},
])
def test_fork_and_dependabot_prs_build_and_scan_only(extra):
    out, errors, notices = run(EVENT="pull_request", **extra)
    assert errors == []
    assert out["push"] == "false" and out["login"] == "false"
    assert notices


def test_same_repo_pr_without_secrets_does_not_fail():
    out, errors, notices = run(EVENT="pull_request", HEAD_REPO="Octo-Dev/Campaign-API", HAS_CREDENTIALS="false")
    assert errors == [] and out["push"] == "false"
    assert any("DOCKERHUB_TOKEN" in n for n in notices)


def test_merge_without_credentials_fails_loudly():
    _, errors, _ = run(HAS_CREDENTIALS="false")
    assert any("credentials are missing" in e for e in errors)


def test_merge_without_username_fails():
    _, errors, _ = run(DOCKERHUB_USERNAME="", HAS_CREDENTIALS="false")
    assert any("DOCKERHUB_USERNAME" in e for e in errors)


def test_explicit_image_name_and_validation():
    out, errors, _ = run(IMAGE_NAME="myteam/Orders")
    assert errors == [] and out["image"] == "docker.io/myteam/orders"
    _, errors, _ = run(IMAGE_NAME="owner/repo/nested")
    assert any("exactly <namespace>/<repository>" in e for e in errors)


def test_push_false_still_logs_in_for_rate_limits():
    out, errors, _ = run(WANT_PUSH="false")
    assert errors == [] and out["push"] == "false" and out["login"] == "true"


def test_private_repo_skips_attestation_in_auto_mode():
    assert run(PRIVATE="true")[0]["attest"] == "false"
    assert run(PRIVATE="true", ATTEST="always")[0]["attest"] == "true"
    assert run(ATTEST="never")[0]["attest"] == "false"


def test_ghcr_uses_github_token():
    out, errors, _ = run(REGISTRY="ghcr", HAS_CREDENTIALS="false")
    assert errors == [] and out["image"] == "ghcr.io/octo-dev/campaign-api" and out["push"] == "true"


def test_main_writes_outputs(tmp_path, monkeypatch):
    out = tmp_path / "out"
    for k, v in BASE.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    assert ip.main() == 0
    assert "push=true" in out.read_text()
    monkeypatch.setenv("HAS_CREDENTIALS", "false")
    assert ip.main() == 1
