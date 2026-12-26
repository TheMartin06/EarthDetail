from earthdetail.mapview import _classify, _geojson_features, _osm_features, geojson_overlay_features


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



def test_geojson_overlay_flattens_feature_collection_and_geometry_collection():
    payload = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "properties": {},
             "geometry": {"type": "LineString", "coordinates": [[1, 2], [3, 4]]}},
            {"type": "Feature", "properties": {},
             "geometry": {"type": "GeometryCollection", "geometries": [
                 {"type": "Point", "coordinates": [5, 6]},
                 {"type": "Point", "coordinates": [7, 8]},
             ]}},
        ],
    }
    result = geojson_overlay_features(payload)
    assert result == [
        ("LineString", [(1.0, 2.0), (3.0, 4.0)]),
        ("Point", [(5.0, 6.0)]),
        ("Point", [(7.0, 8.0)]),
    ]



def test_wms_background_worker_uses_requested_zoom_dimensions(monkeypatch):
    from types import SimpleNamespace
    from earthdetail.mapview import WMSBackgroundWorker

    captured = {}

    def fake_fetch(endpoint, layer, bbox, **kwargs):
        captured.update(endpoint=endpoint, layer=layer, bbox=bbox, **kwargs)
        return SimpleNamespace(
            image_bytes=b"png", content_type="image/png", bbox=bbox,
            width=kwargs["width"], height=kwargs["height"], layer=layer,
        )

    monkeypatch.setattr("earthdetail.wms.fetch_wms_map", fake_fetch)
    worker = WMSBackgroundWorker(
        "OI.OrthoimageCoverage", (-6.4, 40.1, -6.2, 40.3),
        width=3200, height=2000,
    )
    results = []
    worker.finished_image.connect(lambda result, error: results.append((result, error)))
    worker.run()

    assert captured["width"] == 3200
    assert captured["height"] == 2000
    assert results[0][0].width == 3200
    assert results[0][0].height == 2000
    assert results[0][1] is None
