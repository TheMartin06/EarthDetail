import pytest

from earthdetail.compare import compare_geojson


def feature(fid, coords, name="A", building="yes"):
    return {
        "type": "Feature",
        "id": fid,
        "properties": {"building": building, "name": name},
        "geometry": {"type": "Polygon", "coordinates": [coords]},
    }


def collection(*items):
    return {"type": "FeatureCollection", "features": list(items)}


def test_exact_geometry_is_matched_even_when_properties_differ():
    a = feature("a", [[0, 0], [2, 0], [2, 2], [0, 0]])
    b = feature("b", [[0, 0], [2, 0], [2, 2], [0, 0]], name="Different label")
    result = compare_geojson(collection(a), collection(b))
    assert len(result.exact_matches) == 1
    assert result.exact_matches[0].left_id == "a"
    assert result.exact_matches[0].right_id == "b"


def test_overlapping_envelopes_are_only_possible_matches():
    a = feature("a", [[0, 0], [2, 0], [2, 2], [0, 0]])
    b = feature("b", [[0.2, 0.2], [1.8, 0.2], [1.8, 1.8], [0.2, 0.2]])
    result = compare_geojson(collection(a), collection(b), threshold=0.5)
    assert len(result.exact_matches) == 0
    assert len(result.possible_matches) == 1
    assert result.possible_matches[0].match_type == "bbox_overlap_candidate"


def test_different_categories_are_not_fuzzy_matched():
    a = feature("a", [[0, 0], [2, 0], [2, 2], [0, 0]], building="yes")
    b = feature("b", [[0, 0], [2, 0], [2, 2], [0, 0]], building="no")
    result = compare_geojson(collection(a), collection(b))
    assert result.left_only == ("a",)
    assert result.right_only == ("b",)


def test_nearby_lines_are_reported_as_candidates_with_distance():
    a = {"type": "Feature", "id": "a", "properties": {"highway": "road"},
         "geometry": {"type": "LineString", "coordinates": [[0, 0], [0, 1]]}}
    b = {"type": "Feature", "id": "b", "properties": {"highway": "road"},
         "geometry": {"type": "LineString", "coordinates": [[0.00005, 0], [0.00005, 1]]}}
    result = compare_geojson(collection(a), collection(b), max_distance_m=10)
    assert len(result.possible_matches) == 1
    assert result.possible_matches[0].envelope_distance_m is not None
    assert result.possible_matches[0].envelope_distance_m < 10


def test_reports_unmatched_features_and_empty_collection():
    a = feature("a", [[0, 0], [1, 0], [1, 1], [0, 0]])
    result = compare_geojson(collection(a), collection())
    assert result.left_only == ("a",)
    assert result.right_only == ()


def test_rejects_invalid_threshold_and_invalid_geojson():
    with pytest.raises(ValueError, match="threshold"):
        compare_geojson(collection(), collection(), 0)
    with pytest.raises(ValueError, match="max_distance_m"):
        compare_geojson(collection(), collection(), max_distance_m=1001)
    with pytest.raises(ValueError, match="failed validation"):
        compare_geojson(collection(feature("a", [[200, 0], [201, 0], [201, 1], [200, 0]])), collection())


def test_degenerate_geometry_is_not_fuzzily_matched():
    a = {"type": "Feature", "id": "a", "properties": {"highway": "road"},
         "geometry": {"type": "LineString", "coordinates": [[0, 0], [1, 1]]}}
    b = {"type": "Feature", "id": "b", "properties": {"highway": "road"},
         "geometry": {"type": "LineString", "coordinates": [[0.1, 0.1], [1.1, 1.1]]}}
    result = compare_geojson(collection(a), collection(b))
    assert result.possible_matches == ()
    assert result.left_only == ("a",)
    assert result.right_only == ("b",)
