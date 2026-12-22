from pathlib import Path

import coverage_check as cc
from conftest import FIXTURES

COV = FIXTURES / "coverage"


def test_detects_formats():
    assert cc.detect_format(COV / "jacoco.xml") == "jacoco"
    assert cc.detect_format(COV / "cobertura.xml") == "cobertura"
    assert cc.detect_format(COV / "lcov.info") == "lcov"


def test_jacoco_uses_report_level_line_counter():
    cov = cc.parse_jacoco(COV / "jacoco.xml")
    assert (cov.covered, cov.total) == (20, 25)
    assert cov.percent == 80.0


def test_cobertura_totals_and_fallback():
    assert cc.parse_cobertura(COV / "cobertura.xml").percent == 90.0
    fallback = cc.parse_cobertura(COV / "cobertura-no-totals.xml")
    assert (fallback.covered, fallback.total) == (2, 4)


def test_lcov_sums_all_files():
    cov = cc.parse_lcov(COV / "lcov.info")
    assert (cov.covered, cov.total) == (16, 20)


def test_merging_multiple_reports():
    total, per_file = cc.measure([COV / "jacoco.xml", COV / "lcov.info"])
    assert len(per_file) == 2
    assert (total.covered, total.total) == (36, 45)


def test_threshold_pass_and_fail(capsys):
    base = str(COV)
    assert cc.main(["--files", "jacoco.xml", "--threshold", "80", "--base", base]) == 0
    assert cc.main(["--files", "jacoco.xml", "--threshold", "80.5", "--base", base]) == 1
    assert "below the required" in capsys.readouterr().out


def test_warning_mode_never_fails():
    assert cc.main(["--files", "lcov.info", "--threshold", "99", "--mode", "warning", "--base", str(COV)]) == 0


def test_missing_report_fails_only_with_threshold(tmp_path: Path):
    assert cc.main(["--files", "nothing.xml", "--threshold", "0", "--base", str(tmp_path)]) == 0
    assert cc.main(["--files", "nothing.xml", "--threshold", "50", "--base", str(tmp_path)]) == 1


def test_writes_github_outputs(tmp_path: Path, monkeypatch):
    out, summary = tmp_path / "out", tmp_path / "summary"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    cc.main(["--files", "cobertura.xml", "--base", str(COV)])
    assert "coverage=90.00" in out.read_text()
    assert "Line coverage: 90.00%" in summary.read_text()


def test_empty_report_counts_as_full_coverage(tmp_path: Path):
    (tmp_path / "lcov.info").write_text("TN:\nSF:a.js\nLF:0\nLH:0\nend_of_record\n")
    total, _ = cc.measure([tmp_path / "lcov.info"])
    assert total.percent == 100.0
