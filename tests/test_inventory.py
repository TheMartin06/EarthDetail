import pytest

from earthdetail.inventory import build_feature_inventory


def feature(identifier, name):
    return {
        "type": "Feature",
        "id": identifier,
        "properties": {"name": name, "building": "yes"},
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]],
        },
    }


def collection(*features):
    return {"type": "FeatureCollection", "features": list(features)}


def test_inventory_keeps_source_side_and_individual_feature():
    a = feature("osm-1", "A")
    b = feature("cad-9", "B")
    result = build_feature_inventory(collection(a), collection(b))
    assert [(item["side"], item["feature_id"]) for item in result] == [
        ("A", "osm-1"), ("B", "cad-9")
    ]
    assert result[0]["feature"] is a
    assert result[1]["properties"]["name"] == "B"


def test_inventory_generates_display_id_when_feature_has_no_id():
    item = feature(None, "No ID")
    result = build_feature_inventory(collection(item), collection())
    assert result[0]["feature_id"] == "A-1"


def test_inventory_rejects_invalid_source():
    with pytest.raises(ValueError, match="FeatureCollection"):
        build_feature_inventory({"type": "Feature"}, collection())
