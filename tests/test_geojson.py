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
        {"type": "Feature", "id": "x", "properties": {}}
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


def test_rejects_polygon_ring_that_is_not_closed():
    payload = {"type": "Feature", "properties": {}, "geometry": {
        "type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1]]]
    }}
    findings = validate_geojson(payload)
    assert findings[0].code == "geometry.invalid"
    assert "closed" in findings[0].message


def test_rejects_coordinates_outside_longitude_latitude_ranges():
    payload = {"type": "Feature", "properties": {}, "geometry": {
        "type": "Point", "coordinates": [200, 45]
    }}
    assert validate_geojson(payload)[0].code == "geometry.invalid"


def test_rejects_line_with_one_position():
    payload = {"type": "Feature", "properties": {}, "geometry": {
        "type": "LineString", "coordinates": [[-6.3, 40.2]]
    }}
    assert validate_geojson(payload)[0].code == "geometry.invalid"


def test_accepts_null_properties_as_allowed_by_geojson():
    payload = {"type": "Feature", "properties": None, "geometry": {
        "type": "Point", "coordinates": [-6.3, 40.2]
    }}
    assert validate_geojson(payload) == []



def test_null_geometry_is_valid_but_reported_as_warning():
    payload = {
        "type": "Feature",
        "properties": None,
        "geometry": None,
    }
    findings = validate_geojson(payload)
    assert len(findings) == 1
    assert findings[0].code == "geometry.null"
    assert findings[0].severity == "warning"


def test_missing_properties_member_is_error():
    payload = {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [-6.3, 40.2]},
    }
    findings = validate_geojson(payload)
    assert len(findings) == 1
    assert findings[0].code == "properties.missing"
