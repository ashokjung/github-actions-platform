from pathlib import Path

import validate_inputs as vi


def run(line: str, ws: Path) -> list[str]:
    return vi.check_line(line, ws)


def test_choice(tmp_path):
    assert run("choice|tool|maven|maven,gradle", tmp_path) == []
    assert "Allowed values" in run("choice|tool|ant|maven,gradle", tmp_path)[0]


def test_paths(tmp_path):
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "pom.xml").write_text("<project/>")
    assert run("path|wd|app|dir", tmp_path) == []
    assert run("path|wd|app/pom.xml|file", tmp_path) == []
    assert "does not exist" in run("path|wd|missing|dir", tmp_path)[0]
    assert "outside" in run("path|wd|../etc|dir", tmp_path)[0]
    assert "relative" in run("path|wd|/etc|dir", tmp_path)[0]
    assert "must not be empty" in run("path|wd||dir", tmp_path)[0]
    assert run("optional-path|wd||file", tmp_path) == []


def test_numbers(tmp_path):
    assert run("number|cov|80|0|100", tmp_path) == []
    assert "between" in run("number|cov|101|0|100", tmp_path)[0]
    assert "must be a number" in run("number|cov|abc|0|100", tmp_path)[0]


def test_versions(tmp_path):
    for ok in ["21", "3.12", "8.0.x", "lts/*", "22.1.0", "10.0.100"]:
        assert run(f"version|v|{ok}", tmp_path) == [], ok
    for bad in ["21; rm -rf /", "$(id)", "abc"]:
        assert run(f"version|v|{bad}", tmp_path), bad


def test_pattern_allows_pipes_in_regex(tmp_path):
    assert run("pattern|registry|ghcr|ghcr|dockerhub|[a-z.]+", tmp_path) == []
    assert run("pattern|digest||(|sha256:[a-f0-9]{64})", tmp_path) == []
    assert run("pattern|digest|latest|(|sha256:[a-f0-9]{64})", tmp_path)


def test_main_reports_all_errors(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_WORKSPACE", str(tmp_path))
    monkeypatch.setenv("PLATFORM_CHECKS", "choice|a|x|y,z\n# comment\n\nnumber|b|5|0|3\n")
    assert vi.main() == 1
    assert capsys.readouterr().out.count("::error") == 2
    monkeypatch.setenv("PLATFORM_CHECKS", "choice|a|y|y,z")
    assert vi.main() == 0
