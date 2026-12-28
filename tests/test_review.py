import json

import pytest

from earthdetail.review import ReviewQueue


def sample():
    return {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "properties": {"building": "yes", "name": "A"},
             "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]}}
        ],
    }


def test_import_is_deduplicated_and_persisted(tmp_path):
    queue = ReviewQueue(tmp_path / "review.json")
    assert queue.import_geojson(sample(), "azabal-core", "field-survey") == 1
    assert queue.import_geojson(sample(), "azabal-core", "field-survey") == 0
    loaded = ReviewQueue(tmp_path / "review.json")
    assert len(loaded.list("proposed")) == 1
    assert loaded.list()[0].properties["name"] == "A"


def test_decision_is_audited_and_only_accepted_exports(tmp_path):
    queue = ReviewQueue(tmp_path / "review.json")
    queue.import_geojson(sample(), "azabal-core", "survey")
    candidate = queue.list()[0]
    decided = queue.decide(candidate.candidate_id, "accepted", "Checked against source")
    assert decided.status == "accepted"
    assert [event.status for event in decided.history] == ["proposed", "accepted"]
    output = tmp_path / "accepted.geojson"
    assert queue.export_accepted(output) == 1
    payload = json.loads(output.read_text(encoding="utf-8"))
    metadata = payload["features"][0]["properties"]["_earthdetail"]
    assert metadata["review_status"] == "accepted"
    assert metadata["review_history"][-1]["note"] == "Checked against source"


def test_rejected_candidate_is_not_exported(tmp_path):
    queue = ReviewQueue(tmp_path / "review.json")
    queue.import_geojson(sample(), "azabal-core", "survey")
    candidate = queue.list()[0]
    queue.decide(candidate.candidate_id, "rejected", "Duplicate")
    assert queue.export_accepted(tmp_path / "accepted.geojson") == 0


def test_decision_cannot_be_repeated_or_reversed(tmp_path):
    queue = ReviewQueue(tmp_path / "review.json")
    queue.import_geojson(sample(), "azabal-core", "survey")
    candidate = queue.list()[0]
    queue.decide(candidate.candidate_id, "accepted")
    with pytest.raises(ValueError, match="Only proposed"):
        queue.decide(candidate.candidate_id, "rejected")


def test_invalid_import_and_unknown_candidate_fail(tmp_path):
    queue = ReviewQueue(tmp_path / "review.json")
    with pytest.raises(ValueError, match="FeatureCollection"):
        queue.import_geojson({"type": "Feature"}, "zone", "source")
    with pytest.raises(KeyError):
        queue.decide("missing", "accepted")


def test_import_rejects_invalid_geojson_geometry(tmp_path):
    queue = ReviewQueue(tmp_path / "review.json")
    payload = sample()
    payload["features"][0]["geometry"]["coordinates"] = [[200, 0], [201, 1]]
    with pytest.raises(ValueError, match="failed validation"):
        queue.import_geojson(payload, "azabal-core", "survey")
    assert queue.list() == ()


def test_import_rejects_null_geometry(tmp_path):
    queue = ReviewQueue(tmp_path / "review.json")
    payload = sample()
    payload["features"][0]["geometry"] = None
    with pytest.raises(ValueError, match="failed validation"):
        queue.import_geojson(payload, "azabal-core", "survey")
    assert queue.list() == ()


def test_import_single_feature_is_deduplicated_and_preserves_history(tmp_path):
    queue = ReviewQueue(tmp_path / "review.json")
    feature = sample()["features"][0]
    candidate = queue.import_feature(feature, "azabal-core", "source-a")
    decided = queue.decide(candidate.candidate_id, "accepted", "Manually checked")
    repeated = queue.import_feature(feature, "azabal-core", "source-a")
    assert repeated.candidate_id == candidate.candidate_id
    assert repeated.status == "accepted"
    assert repeated.history == decided.history
    assert len(queue.list()) == 1


def test_import_single_feature_rejects_invalid_geometry(tmp_path):
    queue = ReviewQueue(tmp_path / "review.json")
    feature = sample()["features"][0]
    feature["geometry"]["coordinates"] = [[[200, 0], [201, 0], [201, 1], [200, 0]]]
    with pytest.raises(ValueError, match="failed validation"):
        queue.import_feature(feature, "azabal-core", "source-a")
    assert queue.list() == ()


def test_single_feature_identity_includes_zone_and_source(tmp_path):
    queue = ReviewQueue(tmp_path / "review.json")
    feature = sample()["features"][0]
    first = queue.import_feature(feature, "azabal-core", "source-a")
    second = queue.import_feature(feature, "azabal-core", "source-b")
    third = queue.import_feature(feature, "neighbourhood", "source-a")
    assert len({first.candidate_id, second.candidate_id, third.candidate_id}) == 3
    assert {item.source for item in queue.list()} == {"source-a", "source-b"}
    assert {item.zone_id for item in queue.list()} == {"azabal-core", "neighbourhood"}



def test_single_feature_source_metadata_persists_through_decision_and_export(tmp_path):
    queue = ReviewQueue(tmp_path / "review.json")
    feature = sample()["features"][0]
    provenance = {
        "source_side": "A",
        "source_file": "/datasets/azabal.geojson",
        "source_sha256": "a" * 64,
        "manifest": {"dataset_id": "azabal-survey", "licence": "CC BY 4.0"},
    }
    candidate = queue.import_feature(
        feature, "azabal-core", "comparison-A:azabal.geojson", provenance
    )
    reloaded = ReviewQueue(tmp_path / "review.json").list()[0]
    assert reloaded.source_metadata == provenance
    decided = queue.decide(candidate.candidate_id, "accepted", "Checked")
    assert decided.source_metadata == provenance
    output = tmp_path / "accepted.geojson"
    assert queue.export_accepted(output) == 1
    exported = json.loads(output.read_text(encoding="utf-8"))
    metadata = exported["features"][0]["properties"]["_earthdetail"]
    assert metadata["source_metadata"] == provenance


def test_legacy_review_queue_without_source_metadata_remains_readable(tmp_path):
    path = tmp_path / "review.json"
    queue = ReviewQueue(path)
    queue.import_geojson(sample(), "azabal-core", "legacy-source")
    payload = json.loads(path.read_text(encoding="utf-8"))
    for candidate in payload["candidates"]:
        candidate.pop("source_metadata", None)
    path.write_text(json.dumps(payload), encoding="utf-8")
    loaded = ReviewQueue(path).list()[0]
    assert loaded.source_metadata == {}


def test_single_feature_rejects_non_json_source_metadata(tmp_path):
    queue = ReviewQueue(tmp_path / "review.json")
    feature = sample()["features"][0]
    with pytest.raises(ValueError, match="finite JSON"):
        queue.import_feature(feature, "azabal-core", "source", {"bad": object()})


def test_review_queue_imports_geometry_collection(tmp_path):
    queue = ReviewQueue(tmp_path / "review-queue.json")
    payload = {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "id": "gc-1",
            "properties": {"building": "yes"},
            "geometry": {
                "type": "GeometryCollection",
                "geometries": [
                    {"type": "Point", "coordinates": [-6.3, 40.29]},
                ],
            },
        }],
    }
    assert queue.import_geojson(payload, zone_id="azabal", source="test") == 1
    assert len(queue.list("proposed")) == 1
