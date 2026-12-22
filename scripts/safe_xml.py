"""Hardened XML parsing for build reports (JUnit, TRX, JaCoCo, Cobertura,
Checkstyle, SpotBugs, PMD).

Report files are produced by the code under test, so they are treated as
untrusted. defusedxml is used when it is installed. Otherwise the stdlib is
used, after a first pass that rejects entity declarations: without them there
are no external entities (XXE) and no entity-expansion bombs. A bare DOCTYPE
is allowed (JaCoCo writes one); expat never fetches the external DTD. This
matches defusedxml's defaults.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
from xml.parsers import expat

try:
    from defusedxml.ElementTree import fromstring as _defused_fromstring
except ImportError:  # the platform scripts run on the runner's bare python3
    _defused_fromstring = None


def _reject_entities(data: bytes) -> None:
    def refuse(*_args) -> None:
        raise ET.ParseError("entity declarations are not allowed in report files")

    parser = expat.ParserCreate()
    parser.EntityDeclHandler = refuse  # general and parameter entities
    parser.UnparsedEntityDeclHandler = refuse
    try:
        parser.Parse(data, True)
    except expat.ExpatError as exc:
        raise ET.ParseError(str(exc)) from exc


def parse_root(path: str | Path) -> ET.Element:
    """Parse an XML file and return its root element. Raises ET.ParseError."""
    data = Path(path).read_bytes()
    if _defused_fromstring is not None:
        try:
            return _defused_fromstring(data)
        except ET.ParseError:
            raise
        except ValueError as exc:  # defusedxml's DTDForbidden/EntitiesForbidden
            raise ET.ParseError(str(exc)) from exc
    _reject_entities(data)
    # Safe: _reject_entities has refused every entity declaration.
    return ET.fromstring(data)  # nosemgrep: python.lang.security.use-defused-xml-parse.use-defused-xml-parse, python.lang.security.use-defused-xml.use-defused-xml
