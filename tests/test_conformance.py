"""Cross-runtime GeoJSON conformance tests shared with EarthDetail Web."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from earthdetail.geojson import validate_geojson

FIXTURES_PATH = Path(__file__).resolve().parents[1] / "fixtures" / "conformance" / "geojson-conformance.json"
FIXTURES = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", FIXTURES["valid"], ids=lambda c: c["id"])
def test_conformance_valid_geojson_passes_python_validator(case):
    findings = validate_geojson(case["payload"])
    assert findings == []


@pytest.mark.parametrize("case", FIXTURES["invalid"], ids=lambda c: c["id"])
def test_conformance_invalid_geojson_fails_python_validator(case):
    findings = validate_geojson(case["payload"])
    assert any(finding.severity == "error" for finding in findings)
