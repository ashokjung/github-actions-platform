import json

import generate_summary as gs
import quality_report as qr
import test_report as tr
from conftest import FIXTURES


def test_junit_and_trx_counts(tmp_path, monkeypatch):
    out = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    assert tr.main(["--files", "junit/*.xml,trx/*.trx", "--base", str(FIXTURES)]) == 0
    text = out.read_text()
    assert "total=6" in text and "failed=2" in text and "skipped=1" in text


def test_missing_reports_only_fail_when_required(tmp_path):
    assert tr.main(["--files", "none/*.xml", "--base", str(tmp_path)]) == 0
    assert tr.main(["--files", "none/*.xml", "--base", str(tmp_path), "--require"]) == 1


def test_summary_marks_failures(monkeypatch, capsys):
    needs = {"build": {"result": "success", "outputs": {"version": "1.0.0"}}, "security": {"result": "failure", "outputs": {}},
             "deploy": {"result": "skipped", "outputs": {}}}
    monkeypatch.setenv("NEEDS_JSON", json.dumps(needs))
    assert gs.main([]) == 0
    assert gs.main(["--fail-on-failure"]) == 1
    out = capsys.readouterr().out
    assert "`version`=1.0.0" in out and "❌ failure" in out


def test_summary_all_green(monkeypatch):
    monkeypatch.setenv("NEEDS_JSON", json.dumps({"build": {"result": "success"}}))
    assert gs.main(["--fail-on-failure"]) == 0


def test_quality_report_counts(tmp_path, capsys):
    target = tmp_path / "target"
    target.mkdir()
    (target / "checkstyle-result.xml").write_text('<checkstyle><file name="A.java"><error line="1"/><error line="2"/></file></checkstyle>')
    (target / "spotbugsXml.xml").write_text("<BugCollection><BugInstance type='X'/></BugCollection>")
    assert qr.main(["--base", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "| Checkstyle | 2 | 1 |" in out and "| SpotBugs | 1 | 1 |" in out
