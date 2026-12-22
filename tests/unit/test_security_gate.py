import json
from pathlib import Path

import pytest
import security_gate as sg


def write(tmp_path: Path, name: str, data: dict) -> str:
    p = tmp_path / name
    p.write_text(json.dumps(data))
    return str(p)


TRIVY = {
    "Results": [
        {
            "Target": "package-lock.json",
            "Vulnerabilities": [
                {"VulnerabilityID": "CVE-1", "PkgName": "lodash", "Severity": "HIGH"},
                {"VulnerabilityID": "CVE-2", "PkgName": "minimist", "Severity": "MEDIUM"},
            ],
        },
        {
            "Target": "Dockerfile",
            "Misconfigurations": [
                {"ID": "DS002", "Title": "root user", "Severity": "HIGH", "Status": "FAIL"},
                {"ID": "DS001", "Title": "ok", "Severity": "HIGH", "Status": "PASS"},
            ],
        },
    ]
}


def test_normalises_severities():
    assert sg.norm("error") == "HIGH"
    assert sg.norm("Warning") == "MEDIUM"
    assert sg.norm("note") == "LOW"
    assert sg.norm(None) == "LOW"
    assert sg.from_cvss(9.8) == "CRITICAL"
    assert sg.from_cvss(7.0) == "HIGH"
    assert sg.from_cvss(5.0) == "MEDIUM"


def test_trivy_counts_only_failed_misconfigurations():
    findings = sg.parse_trivy(TRIVY)
    assert [f[0] for f in findings] == ["HIGH", "MEDIUM", "HIGH"]


def test_trivy_gate_blocks_high(tmp_path, monkeypatch):
    out = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    path = write(tmp_path, "trivy.json", TRIVY)
    assert sg.main(["--tool", "trivy", "--input", path, "--fail-on", "CRITICAL,HIGH"]) == 1
    text = out.read_text()
    assert "high=2" in text and "result=fail" in text


def test_warning_mode_and_none(tmp_path):
    path = write(tmp_path, "trivy.json", TRIVY)
    assert sg.main(["--tool", "trivy", "--input", path, "--mode", "warning"]) == 0
    assert sg.main(["--tool", "trivy", "--input", path, "--fail-on", "none"]) == 0
    assert sg.main(["--tool", "trivy", "--input", path, "--fail-on", "CRITICAL"]) == 0


def test_semgrep_severity_mapping(tmp_path):
    data = {"results": [
        {"check_id": "a", "path": "x.py", "start": {"line": 3}, "extra": {"severity": "ERROR"}},
        {"check_id": "b", "path": "y.py", "start": {"line": 1}, "extra": {"severity": "WARNING"}},
        {"check_id": "c", "path": "z.py", "start": {"line": 1}, "extra": {"severity": "INFO"}},
    ]}
    assert [f[0] for f in sg.parse_semgrep(data)] == ["HIGH", "MEDIUM", "LOW"]
    path = write(tmp_path, "semgrep.json", data)
    assert sg.main(["--tool", "semgrep", "--input", path, "--fail-on", "HIGH"]) == 1
    assert sg.main(["--tool", "semgrep", "--input", path, "--fail-on", "CRITICAL"]) == 0


def test_gitleaks_findings_are_always_critical(tmp_path):
    sarif = {"runs": [{"tool": {"driver": {"rules": []}}, "results": [{"ruleId": "github-pat", "level": "note"}]}]}
    path = write(tmp_path, "gitleaks.sarif", sarif)
    assert sg.load_findings("gitleaks", Path(path))[0][0] == "CRITICAL"
    assert sg.main(["--tool", "gitleaks", "--input", path, "--fail-on", "CRITICAL"]) == 1


def test_sarif_uses_security_severity(tmp_path):
    sarif = {"runs": [{"tool": {"driver": {"rules": [{"id": "r1", "properties": {"security-severity": "9.1"}}]}},
                       "results": [{"ruleId": "r1", "level": "warning"}]}]}
    assert sg.parse_sarif(sarif)[0][0] == "CRITICAL"


def test_dependency_check_uses_cvss(tmp_path):
    data = {"dependencies": [{"fileName": "a.jar", "vulnerabilities": [{"name": "CVE-9", "cvssv3": {"baseScore": 7.5}}]}]}
    assert sg.parse_dependency_check(data) == [("HIGH", "CVE-9 a.jar")]


def test_missing_report_fails(tmp_path):
    assert sg.main(["--tool", "trivy", "--input", str(tmp_path / "missing.json")]) == 1


def test_unknown_severity_rejected():
    with pytest.raises(SystemExit):
        sg.parse_levels("HIGH,SEVERE")
