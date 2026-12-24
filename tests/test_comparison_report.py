from earthdetail.compare import compare_geojson
from earthdetail.comparison_report import render_comparison_report


def _feature(identifier, coordinates, building="yes"):
    return {
        "type": "Feature",
        "id": identifier,
        "properties": {"building": building},
        "geometry": {"type": "Polygon", "coordinates": [coordinates]},
    }


def _square(west, south, east, north):
    return [
        [west, south], [east, south], [east, north],
        [west, north], [west, south],
    ]


def test_report_contains_summary_and_exact_matches():
    left = {"type": "FeatureCollection", "features": [
        _feature("a-1", _square(0, 0, 1, 1))
    ]}
    right = {"type": "FeatureCollection", "features": [
        _feature("b-1", _square(0, 0, 1, 1))
    ]}
    report = render_comparison_report(compare_geojson(left, right), "OSM", "Cadastre")
    assert "OSM (1 features)" in report
    assert "Cadastre (1 features)" in report
    assert "Exact geometry matches:** 1" in report
    assert "a-1" in report and "b-1" in report


def test_report_marks_spatial_candidates_for_human_review():
    left = {"type": "FeatureCollection", "features": [
        _feature("left", _square(0, 0, 10, 10))
    ]}
    right = {"type": "FeatureCollection", "features": [
        _feature("right", _square(1, 1, 9, 9))
    ]}
    report = render_comparison_report(compare_geojson(left, right))
    assert "Possible spatial candidates — require human review" in report
    assert "left" in report and "right" in report
    assert "1.000000" in report
    assert "not confirmed duplicates" in report


def test_report_lists_unmatched_and_escapes_table_values():
    left = {"type": "FeatureCollection", "features": [
        _feature("left|one", _square(0, 0, 1, 1))
    ]}
    right = {"type": "FeatureCollection", "features": [
        _feature("right", _square(5, 5, 6, 6))
    ]}
    report = render_comparison_report(compare_geojson(left, right), "A|B", "C")
    assert "A\\|B" in report
    assert "left\\|one" in report
    assert "right" in report
    assert "Only in source A" in report
    assert "Only in source B" in report


def test_report_handles_empty_comparison():
    empty = {"type": "FeatureCollection", "features": []}
    report = render_comparison_report(compare_geojson(empty, empty))
    assert "No exact matches" in report
    assert "No possible candidates" in report
    assert "- None" in report
