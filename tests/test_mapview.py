from earthdetail.mapview import _classify, _geojson_features, _osm_features


def test_geojson_features_are_grouped_by_tags():
    payload = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "properties": {"building": "yes"},
             "geometry": {"type": "Polygon", "coordinates": [[[-6.3, 40.2], [-6.2, 40.2], [-6.2, 40.3], [-6.3, 40.2]]]}},
            {"type": "Feature", "properties": {"highway": "residential"},
             "geometry": {"type": "LineString", "coordinates": [[-6.3, 40.2], [-6.2, 40.2]]}},
        ],
    }
    result = _geojson_features(payload)
    assert len(result["buildings"]) == 1
    assert len(result["roads"]) == 1
    assert result["buildings"][0][0] == "Polygon"


def test_osm_snapshot_features_are_grouped():
    payload = {
        "elements": [
            {"type": "way", "id": 1, "tags": {"building": "yes"},
             "geometry": [{"lon": -6.3, "lat": 40.2}, {"lon": -6.2, "lat": 40.2},
                          {"lon": -6.2, "lat": 40.3}, {"lon": -6.3, "lat": 40.2}]},
            {"type": "way", "id": 2, "tags": {"highway": "residential"},
             "geometry": [{"lon": -6.3, "lat": 40.2}, {"lon": -6.2, "lat": 40.2}]},
        ],
    }
    result = _osm_features(payload)
    assert len(result["buildings"]) == 1
    assert len(result["roads"]) == 1


def test_classification_defaults_to_other():
    assert _classify({"landuse": "forest"}) == "other"
