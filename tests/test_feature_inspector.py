import json
import pytest

from earthdetail.feature_inspector import inspect_geojson_features


def test_inspects_ids_geometry_properties_and_sidecar_manifest(tmp_path):
    source = tmp_path / "buildings.geojson"
    payload = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": "building-17",
                "properties": {"building": "house", "height": 8.5, "source": "survey"},
                "geometry": {"type": "Polygon", "coordinates": []},
            },
            {
                "type": "Feature",
                "properties": {"highway": "residential"},
                "geometry": {"type": "LineString", "coordinates": []},
            },
        ],
    }
    source.write_text(json.dumps(payload), encoding="utf-8")
    manifest = {"provider": "Example", "licence": "CC BY 4.0", "sha256": "abc"}
    source.with_suffix(".geojson.manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    original = source.read_bytes()

    result = inspect_geojson_features(source)
    assert len(result) == 2
    assert result[0].feature_id == "building-17"
    assert result[0].geometry_type == "Polygon"
    assert result[0].properties["height"] == 8.5
    assert result[0].source_manifest == manifest
    assert result[1].feature_id == "feature-2"
    assert result[1].geometry_type == "LineString"
    assert source.read_bytes() == original


def test_rejects_non_feature_collection(tmp_path):
    source = tmp_path / "bad.geojson"
    source.write_text('{"type":"Point","coordinates":[0,0]}', encoding="utf-8")
    with pytest.raises(ValueError, match="FeatureCollection"):
        inspect_geojson_features(source)


def test_enforces_feature_limit(tmp_path):
    source = tmp_path / "many.geojson"
    source.write_text(json.dumps({"type": "FeatureCollection", "features": [{ "type": "Feature" }] * 3}), encoding="utf-8")
    with pytest.raises(ValueError, match="exceeds inspection limit"):
        inspect_geojson_features(source, limit=2)


def test_does_not_invent_manifest_when_absent(tmp_path):
    source = tmp_path / "source.geojson"
    source.write_text(json.dumps({"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {}, "geometry": None}]}), encoding="utf-8")
    result = inspect_geojson_features(source)
    assert result[0].source_manifest is None


def test_inspects_standard_stem_manifest_sidecar(tmp_path):
    source = tmp_path / "parcels.geojson"
    source.write_text(json.dumps({
        "type": "FeatureCollection",
        "features": [{"type": "Feature", "id": "p-1", "properties": {}, "geometry": None}],
    }), encoding="utf-8")
    manifest = {"provider": "Catastro", "licence": "CC BY 4.0", "zone_id": "azabal"}
    source.with_name("parcels.manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    result = inspect_geojson_features(source)
    assert result[0].source_manifest == manifest
