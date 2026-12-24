import json

from earthdetail.reconcile import read_identifier_features, reconcile_by_identifier


def write_fc(path, features):
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8")
    return path


def test_groups_only_matching_explicit_ids_across_sources(tmp_path):
    a = write_fc(tmp_path / "catastro.geojson", [
        {"type": "Feature", "id": "a1", "properties": {"refcat": "ABC-123"}, "geometry": {"type": "Polygon", "coordinates": []}},
        {"type": "Feature", "id": "a2", "properties": {"refcat": "ONLY-A"}, "geometry": {"type": "Polygon", "coordinates": []}},
    ])
    b = write_fc(tmp_path / "other.geojson", [
        {"type": "Feature", "id": "b9", "properties": {"cadastral_reference": "ABC-123"}, "geometry": {"type": "Polygon", "coordinates": []}},
    ])
    fa = read_identifier_features(a, source_name="Catastro", identifier_property="refcat", identifier_namespace="es-catastro-refcat")
    fb = read_identifier_features(b, source_name="Other", identifier_property="cadastral_reference", identifier_namespace="es-catastro-refcat")
    groups = reconcile_by_identifier((fa, fb))
    assert len(groups) == 1
    assert groups[0].identifier_value == "ABC-123"
    assert groups[0].source_count == 2
    assert {m.source_name for m in groups[0].members} == {"Catastro", "Other"}


def test_different_namespaces_do_not_match(tmp_path):
    a = write_fc(tmp_path / "a.geojson", [{"type": "Feature", "properties": {"id": "123"}, "geometry": None}])
    b = write_fc(tmp_path / "b.geojson", [{"type": "Feature", "properties": {"id": "123"}, "geometry": None}])
    fa = read_identifier_features(a, source_name="A", identifier_property="id", identifier_namespace="namespace-a")
    fb = read_identifier_features(b, source_name="B", identifier_property="id", identifier_namespace="namespace-b")
    assert reconcile_by_identifier((fa, fb)) == ()


def test_does_not_match_same_id_from_same_source_twice(tmp_path):
    a = write_fc(tmp_path / "a.geojson", [{"type": "Feature", "properties": {"id": "123"}, "geometry": None}])
    fa = read_identifier_features(a, source_name="A", identifier_property="id", identifier_namespace="ns")
    assert reconcile_by_identifier((fa,)) == ()


def test_retains_source_manifest(tmp_path):
    a = write_fc(tmp_path / "a.geojson", [{"type": "Feature", "properties": {"id": "123"}, "geometry": None}])
    a.with_suffix(".geojson.manifest.json").write_text(json.dumps({"licence": "CC BY 4.0"}), encoding="utf-8")
    result = read_identifier_features(a, source_name="A", identifier_property="id", identifier_namespace="ns")
    assert result[0].manifest == {"licence": "CC BY 4.0"}
