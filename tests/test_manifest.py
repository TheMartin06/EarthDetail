from datetime import date
import hashlib
import json

import pytest

from earthdetail.manifest import (
    DatasetManifest,
    read_manifest,
    sha256_file,
    write_manifest,
    verify_source,
)


def sample_manifest(**overrides):
    values = {
        "dataset_id": "pnoa-azabal-2026",
        "provider": "IGN",
        "product": "PNOA orthophoto",
        "source_url": "https://example.invalid/dataset",
        "licence": "CC BY 4.0",
        "attribution": "© IGN",
        "acquired_on": date(2026, 12, 1),
        "source_crs": "EPSG:25829",
        "coverage": "Azabal pilot",
        "sha256": "a" * 64,
        "processing": ("clip", "reproject"),
    }
    values.update(overrides)
    return DatasetManifest(**values)


def test_manifest_round_trip(tmp_path):
    path = tmp_path / "manifest.json"
    original = sample_manifest()
    write_manifest(original, path)
    restored = read_manifest(path)
    assert restored == original
    assert json.loads(path.read_text(encoding="utf-8"))["acquired_on"] == "2026-12-01"


def test_manifest_rejects_invalid_checksum():
    with pytest.raises(ValueError, match="sha256"):
        sample_manifest(sha256="not-a-digest")


def test_manifest_rejects_future_acquisition_date():
    with pytest.raises(ValueError, match="future"):
        sample_manifest(acquired_on=date(2999, 1, 1))


def test_manifest_rejects_missing_required_field():
    data = sample_manifest().to_dict()
    del data["licence"]
    with pytest.raises(ValueError, match="licence"):
        DatasetManifest.from_dict(data)


def test_manifest_rejects_unknown_fields():
    data = sample_manifest().to_dict()
    data["trust_me"] = True
    with pytest.raises(ValueError, match="unknown"):
        DatasetManifest.from_dict(data)


def test_sha256_file_streams_and_matches_hashlib(tmp_path):
    path = tmp_path / "source.bin"
    path.write_bytes(b"earthdetail" * 1000)
    assert sha256_file(path, chunk_size=127) == hashlib.sha256(path.read_bytes()).hexdigest()


def test_sha256_file_rejects_non_positive_chunk_size(tmp_path):
    path = tmp_path / "source.bin"
    path.write_bytes(b"data")
    with pytest.raises(ValueError, match="chunk_size"):
        sha256_file(path, chunk_size=0)


def test_manifest_rejects_non_string_required_fields():
    with pytest.raises(ValueError, match="provider"):
        sample_manifest(provider=None)


def test_manifest_rejects_non_string_optional_fields():
    with pytest.raises(ValueError, match="source_crs"):
        sample_manifest(source_crs=25829)


def test_verify_source_accepts_matching_checksum(tmp_path):
    path = tmp_path / "source.bin"
    path.write_bytes(b"verified source")
    manifest = sample_manifest(sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    assert verify_source(manifest, path) is True


def test_verify_source_rejects_changed_file(tmp_path):
    path = tmp_path / "source.bin"
    path.write_bytes(b"changed source")
    manifest = sample_manifest(sha256="b" * 64)
    with pytest.raises(ValueError, match="checksum mismatch"):
        verify_source(manifest, path)


def test_build_source_metadata_without_sidecar_keeps_manifest_unknown(tmp_path):
    from earthdetail.manifest import build_source_metadata

    source = tmp_path / "dataset.geojson"
    source.write_text('{"type":"FeatureCollection","features":[]}', encoding="utf-8")
    metadata = build_source_metadata(source, "A")
    assert metadata["source_side"] == "A"
    assert metadata["source_file"] == str(source.resolve())
    assert metadata["source_sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
    assert metadata["manifest_file"] is None
    assert metadata["manifest"] is None


def test_build_source_metadata_verifies_and_attaches_sidecar(tmp_path):
    from earthdetail.manifest import build_source_metadata

    source = tmp_path / "dataset.geojson"
    source.write_text('{"type":"FeatureCollection","features":[]}', encoding="utf-8")
    manifest = sample_manifest(sha256=hashlib.sha256(source.read_bytes()).hexdigest())
    sidecar = source.with_suffix(".manifest.json")
    write_manifest(manifest, sidecar)
    metadata = build_source_metadata(source, "B")
    assert metadata["source_side"] == "B"
    assert metadata["manifest_file"] == str(sidecar.resolve())
    assert metadata["manifest"]["dataset_id"] == manifest.dataset_id


def test_build_source_metadata_blocks_checksum_mismatch(tmp_path):
    from earthdetail.manifest import build_source_metadata

    source = tmp_path / "dataset.geojson"
    source.write_text('{"type":"FeatureCollection","features":[]}', encoding="utf-8")
    write_manifest(sample_manifest(sha256="b" * 64), source.with_suffix(".manifest.json"))
    with pytest.raises(ValueError, match="checksum mismatch"):
        build_source_metadata(source, "A")


def test_build_source_metadata_rejects_invalid_side(tmp_path):
    from earthdetail.manifest import build_source_metadata

    source = tmp_path / "dataset.geojson"
    source.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="source_side"):
        build_source_metadata(source, "C")



def test_manifest_round_trip_preserves_optional_zone_id(tmp_path):
    path = tmp_path / "manifest.json"
    original = sample_manifest(zone_id="azabal")
    write_manifest(original, path)
    restored = read_manifest(path)
    assert restored.zone_id == "azabal"
    assert json.loads(path.read_text(encoding="utf-8"))["zone_id"] == "azabal"


def test_legacy_manifest_without_zone_id_remains_readable(tmp_path):
    path = tmp_path / "legacy.json"
    data = sample_manifest().to_dict()
    data.pop("zone_id", None)
    path.write_text(json.dumps(data), encoding="utf-8")
    assert read_manifest(path).zone_id is None


def test_manifest_rejects_empty_zone_id():
    with pytest.raises(ValueError, match="zone_id"):
        sample_manifest(zone_id=" ")



def test_write_manifest_does_not_overwrite_concurrent_destination(tmp_path, monkeypatch):
    destination = tmp_path / "manifest.json"
    original_open = type(destination).open

    def race_on_exclusive_create(path, mode="r", *args, **kwargs):
        if path == destination and mode == "xb":
            with original_open(destination, "wb") as concurrent:
                concurrent.write(b"created by another process")
        return original_open(path, mode, *args, **kwargs)

    monkeypatch.setattr(type(destination), "open", race_on_exclusive_create)
    with pytest.raises(FileExistsError):
        write_manifest(sample_manifest(), destination)

    assert destination.read_bytes() == b"created by another process"
    assert not list(tmp_path.glob(".manifest.json.*.tmp"))


def test_write_manifest_refuses_existing_destination(tmp_path):
    destination = tmp_path / "manifest.json"
    destination.write_text("keep", encoding="utf-8")
    with pytest.raises(FileExistsError):
        write_manifest(sample_manifest(), destination)
    assert destination.read_text(encoding="utf-8") == "keep"
