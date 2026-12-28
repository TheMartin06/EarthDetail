import pytest

pytest.importorskip("PySide6")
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
    assert result["buildings"][0][0] == "LinearRing"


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



def test_geojson_multipart_geometries_are_split_into_independent_paths():
    payload = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "properties": {"highway": "road"},
             "geometry": {"type": "MultiLineString", "coordinates": [
                 [[0, 0], [1, 1]], [[10, 10], [11, 11]],
             ]}},
            {"type": "Feature", "properties": {"building": "yes"},
             "geometry": {"type": "MultiPolygon", "coordinates": [
                 [[[20, 20], [21, 20], [21, 21], [20, 20]]],
                 [[[30, 30], [31, 30], [31, 31], [30, 30]]],
             ]}},
        ],
    }
    result = _geojson_features(payload)
    assert result["roads"] == [
        ("LineString", [(0.0, 0.0), (1.0, 1.0)]),
        ("LineString", [(10.0, 10.0), (11.0, 11.0)]),
    ]
    assert result["buildings"] == [
        ("LinearRing", [(20.0, 20.0), (21.0, 20.0), (21.0, 21.0), (20.0, 20.0)]),
        ("LinearRing", [(30.0, 30.0), (31.0, 30.0), (31.0, 31.0), (30.0, 30.0)]),
    ]


def test_geojson_polygon_hole_rings_are_not_joined_to_outer_ring():
    payload = {
        "type": "Polygon",
        "coordinates": [
            [[0, 0], [4, 0], [4, 4], [0, 0]],
            [[1, 1], [2, 1], [2, 2], [1, 1]],
        ],
    }
    assert geojson_overlay_features(payload) == [
        ("LinearRing", [(0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 0.0)]),
        ("LinearRing", [(1.0, 1.0), (2.0, 1.0), (2.0, 2.0), (1.0, 1.0)]),
    ]



def test_geojson_rejects_projected_coordinates_outside_wgs84():
    import pytest

    payload = {
        "type": "Point",
        "coordinates": [500000, 4450000],
    }
    with pytest.raises(ValueError, match="outside WGS84"):
        geojson_overlay_features(payload)


def test_geojson_rejects_non_finite_coordinates():
    import pytest

    payload = {
        "type": "LineString",
        "coordinates": [[-6.3, 40.2], [float("nan"), 40.3]],
    }
    with pytest.raises(ValueError, match="finite WGS84"):
        geojson_overlay_features(payload)



def test_osm_snapshot_rejects_coordinates_outside_wgs84():
    import pytest

    payload = {
        "elements": [
            {"type": "node", "id": 1, "lon": 500000, "lat": 4450000},
        ],
    }
    with pytest.raises(ValueError, match="outside WGS84"):
        _osm_features(payload)


def test_geojson_rejects_legacy_projected_crs_even_when_coordinates_look_like_degrees():
    import pytest

    payload = {
        "type": "Point",
        "coordinates": [-6.3, 40.2],
        "crs": {"type": "name", "properties": {"name": "EPSG:25830"}},
    }
    with pytest.raises(ValueError, match="not WGS84"):
        geojson_overlay_features(payload)


def test_geojson_accepts_explicit_epsg_4326_crs():
    payload = {
        "type": "Point",
        "coordinates": [-6.3, 40.2],
        "crs": {"type": "name", "properties": {"name": "EPSG:4326"}},
    }
    assert geojson_overlay_features(payload) == [
        ("Point", [(-6.3, 40.2)]),
    ]


def test_categorized_geojson_loader_rejects_non_wgs84_crs():
    import pytest

    payload = {
        "type": "Feature",
        "properties": {"building": "yes"},
        "geometry": {"type": "Point", "coordinates": [-6.3, 40.2]},
        "crs": {"type": "name", "properties": {"name": "EPSG:25830"}},
    }
    with pytest.raises(ValueError, match="not WGS84"):
        _geojson_features(payload)


def test_osm_snapshot_rejects_non_object_elements():
    import pytest

    with pytest.raises(ValueError, match="elements must be objects"):
        _osm_features({"elements": [None]})


def test_osm_snapshot_rejects_non_object_way_geometry_points():
    import pytest

    payload = {
        "elements": [
            {"type": "way", "id": 1, "tags": {"highway": "residential"},
             "geometry": [None]},
        ],
    }
    with pytest.raises(ValueError, match="geometry points must be objects"):
        _osm_features(payload)


def test_geojson_rejects_malformed_geometry_collection_members():
    import pytest

    with pytest.raises(ValueError, match="GeometryCollection members"):
        geojson_overlay_features({
            "type": "GeometryCollection",
            "geometries": [{"type": "Point", "coordinates": [1, 2]}, None],
        })


def test_geojson_rejects_missing_feature_collection_array():
    import pytest

    with pytest.raises(ValueError, match="features array"):
        geojson_overlay_features({"type": "FeatureCollection", "features": {}})


def test_osm_snapshot_rejects_non_object_tags():
    import pytest

    with pytest.raises(ValueError, match="tags must be an object"):
        _osm_features({
            "elements": [{"type": "way", "id": 1, "tags": ["highway"], "nodes": []}],
        })


def test_osm_snapshot_rejects_non_array_way_node_references():
    import pytest

    with pytest.raises(ValueError, match="way nodes must be an array"):
        _osm_features({
            "elements": [{"type": "way", "id": 1, "tags": {"highway": "road"}, "nodes": 42}],
        })



def test_categorized_geojson_loader_rejects_missing_feature_array():
    import pytest

    with pytest.raises(ValueError, match="features array"):
        _geojson_features({"type": "FeatureCollection", "features": None})


def test_categorized_geojson_loader_rejects_non_feature_collection_members():
    import pytest

    with pytest.raises(ValueError, match="Feature objects"):
        _geojson_features({
            "type": "FeatureCollection",
            "features": [{"type": "Point", "coordinates": [-6.3, 40.2]}],
        })


def test_categorized_geojson_loader_rejects_non_object_properties():
    import pytest

    with pytest.raises(ValueError, match="properties must be an object"):
        _geojson_features({
            "type": "Feature",
            "properties": ["building"],
            "geometry": {"type": "Point", "coordinates": [-6.3, 40.2]},
        })


def test_categorized_geojson_loader_rejects_non_object_geometry():
    import pytest

    with pytest.raises(ValueError, match="geometry must be an object"):
        _geojson_features({
            "type": "Feature",
            "properties": {},
            "geometry": ["Point", [-6.3, 40.2]],
        })



def test_osm_snapshot_rejects_unhashable_node_references():
    import pytest

    payload = {
        "elements": [
            {"type": "way", "id": 1, "tags": {"highway": "residential"}, "nodes": [[1]]},
        ],
    }
    with pytest.raises(ValueError, match="node references must be positive integers"):
        _osm_features(payload)


def test_osm_snapshot_rejects_boolean_node_references():
    import pytest

    payload = {
        "elements": [
            {"type": "way", "id": 1, "tags": {"highway": "residential"}, "nodes": [True]},
        ],
    }
    with pytest.raises(ValueError, match="node references must be positive integers"):
        _osm_features(payload)


def test_osm_snapshot_rejects_invalid_node_ids():
    import pytest

    payload = {
        "elements": [
            {"type": "node", "id": [], "lon": -6.3, "lat": 40.2},
        ],
    }
    with pytest.raises(ValueError, match="node IDs must be positive integers"):
        _osm_features(payload)


def test_geojson_rejects_malformed_positions_in_coordinate_arrays():
    import pytest

    payload = {
        "type": "LineString",
        "coordinates": [[-6.3, 40.2], {"lon": -6.2, "lat": 40.3}],
    }
    with pytest.raises(ValueError, match="coordinate arrays must contain valid WGS84 positions"):
        geojson_overlay_features(payload)




def test_local_map_projection_corrects_longitude_scale_at_azabal_latitude():
    import math
    from earthdetail.mapview import _longitude_scale

    latitude = 40.0
    scale = _longitude_scale(latitude)
    east_west_degrees = 0.001 / scale
    east_west_projected = east_west_degrees * scale
    north_south_degrees = 0.001

    assert math.isclose(east_west_projected, north_south_degrees, rel_tol=1e-12)
    assert math.isclose(scale, math.cos(math.radians(latitude)), rel_tol=1e-12)


def test_local_map_projection_rejects_invalid_reference_latitude():
    import pytest
    from earthdetail.mapview import _longitude_scale

    with pytest.raises(ValueError, match="finite WGS84 latitude"):
        _longitude_scale(float("nan"))



def test_background_image_scale_preserves_native_raster_resolution():
    import math
    from earthdetail.mapview import _background_image_scale

    scale_x, scale_y = _background_image_scale(4096, 2560, 900.0, 520.0)

    assert math.isclose(4096 * scale_x, 900.0)
    assert math.isclose(2560 * scale_y, 520.0)
    # The renderer applies these scale factors to the native pixmap; it must
    # not first resize a 4096x2560 image down to the scene dimensions.


def test_background_image_scale_rejects_invalid_dimensions():
    import pytest
    from earthdetail.mapview import _background_image_scale

    with pytest.raises(ValueError, match="finite and positive"):
        _background_image_scale(0, 2560, 900.0, 520.0)
    with pytest.raises(ValueError, match="finite and positive"):
        _background_image_scale(4096, 2560, float("inf"), 520.0)
