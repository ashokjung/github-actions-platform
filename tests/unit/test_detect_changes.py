import json

import detect_changes as dc
from conftest import FIXTURES

CONFIG = json.loads((FIXTURES / "monorepo" / "platform-monorepo.json").read_text())


def test_glob_matching():
    assert dc.glob_match(".github/workflows/ci.yml", ".github/workflows/**")
    assert dc.glob_match("a/b/c.txt", "**/*.txt")
    assert dc.glob_match("c.txt", "**/*.txt")
    assert not dc.glob_match("a/b.txt", "*.txt")
    assert dc.glob_match("pom.xml", "pom.xml")


def test_config_is_valid():
    assert dc.validate(CONFIG) == []


def test_validation_errors():
    bad = {"projects": {"a": {"path": "a", "type": "java", "dependsOn": ["b"]}, "b": {"path": "b", "type": "java", "dependsOn": ["a"]},
                        "c": {"type": "java"}, "d": {"path": "d", "type": "x", "dependsOn": ["nope"]}}}
    errors = " ".join(dc.validate(bad))
    assert "cycle" in errors and "needs a 'path'" in errors and "unknown project 'nope'" in errors


def test_service_change_builds_only_that_service():
    assert dc.affected_projects(CONFIG, ["services/campaign-api/src/Main.java"]) == ["campaign-api"]


def test_shared_library_change_builds_dependents():
    assert dc.affected_projects(CONFIG, ["libraries/common-java/pom.xml"]) == ["campaign-api", "common-java", "payment-api"]


def test_frontend_change_does_not_rebuild_backend():
    assert dc.affected_projects(CONFIG, ["frontend/customer-portal/src/App.tsx"]) == ["customer-portal"]


def test_prefix_is_not_a_match():
    # "services/campaign-api-v2" must not match project path "services/campaign-api"
    assert dc.affected_projects(CONFIG, ["services/campaign-api-v2/x"]) == []


def test_global_trigger_and_unknown_base_build_everything():
    everything = sorted(CONFIG["projects"])
    assert dc.affected_projects(CONFIG, [".github/workflows/ci.yml"]) == everything
    assert dc.affected_projects(CONFIG, None) == everything


def test_docs_only_change_builds_nothing():
    assert dc.affected_projects(CONFIG, ["README.md", "docs/x.md"]) == []


def test_outputs_have_matrix_per_type():
    out = dc.build_outputs(CONFIG, ["admin-portal", "campaign-api"])
    frontend = json.loads(out["matrix-frontend"])["include"]
    assert frontend == [{"name": "admin-portal", "path": "frontend/admin-portal", "build-output": "dist/admin-portal/browser"}]
    assert out["has-java"] == "true" and out["has-python"] == "false"
    assert json.loads(out["matrix-python"]) == {"include": []}


def test_cli_with_changed_files(tmp_path, monkeypatch, capsys):
    changed = tmp_path / "changed.txt"
    changed.write_text("libraries/common-python/x.py\n")
    out = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    rc = dc.main(["--config", str(FIXTURES / "monorepo" / "platform-monorepo.json"), "--changed-files", str(changed)])
    assert rc == 0
    assert 'all=["common-python", "notification-api"]' in out.read_text()


def test_zero_sha_means_everything():
    assert dc.git_changed(dc.ZERO_SHA, "HEAD") is None
    assert dc.git_changed("", "HEAD") is None
