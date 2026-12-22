import xml.etree.ElementTree as ET

import pytest

import safe_xml


@pytest.fixture(params=["stdlib", "defusedxml"])
def backend(request, monkeypatch):
    if request.param == "stdlib":
        monkeypatch.setattr(safe_xml, "_defused_fromstring", None)
    elif safe_xml._defused_fromstring is None:
        pytest.skip("defusedxml not installed")
    return request.param


def write(tmp_path, text, encoding="utf-8"):
    path = tmp_path / "report.xml"
    path.write_bytes(text.encode(encoding))
    return path


def test_parses_plain_report(tmp_path, backend):
    root = safe_xml.parse_root(write(tmp_path, '<?xml version="1.0"?><testsuite tests="2"><testcase/></testsuite>'))
    assert root.tag == "testsuite" and root.get("tests") == "2"


def test_parses_utf8_bom(tmp_path, backend):
    root = safe_xml.parse_root(write(tmp_path, "<TestRun/>", encoding="utf-8-sig"))
    assert root.tag == "TestRun"


@pytest.mark.parametrize("doc", [
    '<?xml version="1.0"?><!DOCTYPE r [<!ENTITY x SYSTEM "file:///etc/passwd">]><r>&x;</r>',
    '<?xml version="1.0"?><!DOCTYPE r [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;&a;">]><r>&b;</r>',
    '<?xml version="1.0"?><!DOCTYPE r [<!ENTITY % p SYSTEM "http://example.invalid/x.dtd">%p;]><r/>',
])
def test_rejects_entity_declarations(tmp_path, backend, doc):
    with pytest.raises(ET.ParseError):
        safe_xml.parse_root(write(tmp_path, doc))


def test_allows_jacoco_doctype(tmp_path, backend):
    doc = '<?xml version="1.0"?><!DOCTYPE report PUBLIC "-//JACOCO//DTD Report 1.1//EN" "report.dtd"><report name="x"/>'
    assert safe_xml.parse_root(write(tmp_path, doc)).get("name") == "x"


def test_malformed_raises_parse_error(tmp_path, backend):
    with pytest.raises(ET.ParseError):
        safe_xml.parse_root(write(tmp_path, "<a><b></a>"))
