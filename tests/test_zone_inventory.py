import hashlib
import json
import pytest

from earthdetail.zone_inventory import build_zone_inventory


def write_fc(path, feature_id="b-1"):
    path.write_text(json.dumps({
        "type": "FeatureCollection",
        "features": [{"type": "Feature", "id": feature_id,
                      "properties": {"building": "house"},
                      "geometry": {"type": "Polygon", "coordinates": []}}],
    }), encoding="utf-8")
    return path


def test_inventory_counts_geojson_and_verifies_matching_manifest(tmp_path):
    source = write_fc(tmp_path / "building.geojson")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    manifest = {"zone_id": "azabal", "provider": "Example", "product": "Buildings",
                "licence": "CC BY 4.0", "acquired_at": "2026-12-01", "sha256": digest}
    source.with_suffix(".geojson.manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    result = build_zone_inventory("azabal", tmp_path)
    assert result["coverage_claim"] is False
    assert result["summary"]["files"] == 1
    assert result["summary"]["geojson_features"] == 1
    assert result["summary"]["manifest_verified"] == 1
    assert result["items"][0]["geometry_types"] == {"Polygon": 1}
    assert result["items"][0]["provider"] == "Example"
    assert result["items"][0]["acquired_at"] == "2026-12-01"


def test_inventory_excludes_files_assigned_to_other_zone(tmp_path):
    source = write_fc(tmp_path / "other.geojson")
    source.with_suffix(".geojson.manifest.json").write_text(
        json.dumps({"zone_id": "different-zone"}), encoding="utf-8")
    result = build_zone_inventory("azabal", tmp_path)
    assert result["items"] == []


def test_unassigned_files_are_not_claimed_as_zone_coverage(tmp_path):
    write_fc(tmp_path / "unknown.geojson")
    result = build_zone_inventory("azabal", tmp_path)
    assert result["summary"]["unassigned"] == 1
    assert result["items"][0]["zone_id"] is None
    assert result["items"][0]["status"] == "unassigned"
    assert result["coverage_claim"] is False


def test_inventory_detects_manifest_hash_mismatch(tmp_path):
    source = write_fc(tmp_path / "changed.geojson")
    source.with_suffix(".geojson.manifest.json").write_text(
        json.dumps({"zone_id": "azabal", "sha256": "0" * 64}), encoding="utf-8")
    result = build_zone_inventory("azabal", tmp_path)
    assert result["summary"]["manifest_unverified"] == 1
    assert result["items"][0]["manifest_verified"] is False


def test_inventory_requires_existing_directory_and_bounded_file_count(tmp_path):
    with pytest.raises(FileNotFoundError):
        build_zone_inventory("azabal", tmp_path / "missing")
    for index in range(2):
        write_fc(tmp_path / f"{index}.geojson")
    with pytest.raises(ValueError, match="exceeds inventory limit"):
        build_zone_inventory("azabal", tmp_path, max_files=1)



def test_inventory_uses_canonical_acquired_on_manifest_field(tmp_path):
    source = write_fc(tmp_path / "buildings.geojson")
    source.with_suffix(".manifest.json").write_text(json.dumps({
        "zone_id": "azabal", "provider": "Catastro", "product": "Buildings",
        "licence": "CC BY 4.0", "acquired_on": "2026-12-24",
        "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    }), encoding="utf-8")
    result = build_zone_inventory("azabal", tmp_path)
    assert result["items"][0]["acquired_at"] == "2026-12-24"
    assert result["items"][0]["zone_id"] == "azabal"



def test_inventory_supports_legacy_acquired_at_sidecar_field(tmp_path):
    source = write_fc(tmp_path / "legacy.geojson")
    source.with_suffix(".manifest.json").write_text(json.dumps({
        "zone_id": "azabal", "provider": "Legacy source", "product": "Old extract",
        "licence": "CC BY 4.0", "acquired_at": "2026-12-01",
        "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    }), encoding="utf-8")
    result = build_zone_inventory("azabal", tmp_path)
    assert result["items"][0]["acquired_at"] == "2026-12-01"
