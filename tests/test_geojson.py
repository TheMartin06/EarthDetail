import json
from datetime import date

import pytest

from earthdetail.geojson import load_geojson, validate_geojson
from earthdetail.models import Finding, Provenance
from earthdetail.report import render_report


def test_valid_feature_collection_has_no_findings():
    payload = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "id": "b1", "properties": {"kind": "building"},
         "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]}}
    ]}
    assert validate_geojson(payload) == []


def test_missing_geometry_is_error():
    payload = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "id": "x", "properties": {}, "geometry": None}
    ]}
    findings = validate_geojson(payload)
    assert len(findings) == 1
    assert findings[0].code == "geometry.missing"


def test_rejects_non_geojson_document(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"hello": "world"}), encoding="utf-8")
    with pytest.raises(ValueError):
        load_geojson(path)


def test_report_is_explicit_about_scope():
    report = render_report([Finding("geometry.missing", "error", "No geometry", "x")], "input.geojson")
    assert "geometry.missing" in report
    assert "does not establish positional accuracy" in report


def test_provenance_serializes_date_and_processing():
    item = Provenance("PNOA", licence="CC BY 4.0", acquired_on=date(2026, 1, 2), processing=("clip", "reproject"))
    result = item.to_dict()
    assert result["acquired_on"] == "2026-01-02"
    assert result["processing"] == ["clip", "reproject"]
