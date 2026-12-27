import json
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from earthdetail.catastro_export import export_catastro_geojson
from earthdetail.manifest import DatasetManifest, sha256_file, write_manifest


class FakeFrame:
    def __init__(self, *, crs="EPSG:25829", count=2):
        self.crs = crs
        self.empty = count == 0
        self.count = count

    def __len__(self):
        return self.count

    def to_crs(self, crs):
        assert crs == "EPSG:4326"
        return self

    def to_file(self, path, *, driver, index):
        assert driver == "GeoJSON"
        assert index is False
        Path(path).write_text(json.dumps({
            "type": "FeatureCollection",
            "features": [{"type": "Feature", "geometry": None, "properties": {"id": i}}
                         for i in range(self.count)],
        }), encoding="utf-8")


def source_with_manifest(tmp_path):
    source = tmp_path / "azabal-buildings.gml"
    source.write_text("<FeatureCollection/>", encoding="utf-8")
    manifest = DatasetManifest(
        dataset_id="catastro-azabal-buildings-2026-12-24",
        provider="Dirección General del Catastro",
        product="INSPIRE buildings",
        source_url="https://example.invalid/wfs",
        licence="CC BY 4.0 DG Catastro",
        attribution="© Dirección General del Catastro",
        acquired_on=date(2026, 12, 24),
        source_crs="EPSG:25829",
        coverage="Azabal test area",
        sha256=sha256_file(source),
        processing=("Raw GML",),
    )
    write_manifest(manifest, source.with_name(source.stem + ".manifest.json"))
    return source


def test_export_converts_verified_gml_and_inherits_licence(tmp_path, monkeypatch):
    source = source_with_manifest(tmp_path)
    frame = FakeFrame()
    monkeypatch.setitem(sys.modules, "geopandas", SimpleNamespace(read_file=lambda path: frame))
    output, manifest_path, count, digest = export_catastro_geojson(
        source, tmp_path / "processed" / "buildings.geojson"
    )
    assert count == 2
    assert len(digest) == 64
    assert source.read_text(encoding="utf-8") == "<FeatureCollection/>"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["sha256"] == digest
    assert manifest["licence"] == "CC BY 4.0 DG Catastro"
    assert manifest["attribution"] == "© Dirección General del Catastro"
    assert any("Source SHA-256:" in step for step in manifest["processing"])


def test_export_refuses_unmanifested_source(tmp_path, monkeypatch):
    source = tmp_path / "untracked.gml"
    source.write_text("<FeatureCollection/>", encoding="utf-8")
    monkeypatch.setitem(sys.modules, "geopandas", SimpleNamespace(read_file=lambda path: FakeFrame()))
    with pytest.raises(ValueError, match="no provenance manifest"):
        export_catastro_geojson(source, tmp_path / "out.geojson")


def test_export_detects_source_tampering(tmp_path, monkeypatch):
    source = source_with_manifest(tmp_path)
    source.write_text("<FeatureCollection>changed</FeatureCollection>", encoding="utf-8")
    monkeypatch.setitem(sys.modules, "geopandas", SimpleNamespace(read_file=lambda path: FakeFrame()))
    with pytest.raises(ValueError, match="checksum mismatch"):
        export_catastro_geojson(source, tmp_path / "out.geojson")


def test_export_rejects_missing_crs(tmp_path, monkeypatch):
    source = source_with_manifest(tmp_path)
    monkeypatch.setitem(sys.modules, "geopandas",
                        SimpleNamespace(read_file=lambda path: FakeFrame(crs=None)))
    with pytest.raises(ValueError, match="no declared CRS"):
        export_catastro_geojson(source, tmp_path / "out.geojson")


def test_export_rejects_feature_limit(tmp_path, monkeypatch):
    source = source_with_manifest(tmp_path)
    monkeypatch.setitem(sys.modules, "geopandas",
                        SimpleNamespace(read_file=lambda path: FakeFrame(count=3)))
    with pytest.raises(ValueError, match="contains 3 features"):
        export_catastro_geojson(source, tmp_path / "out.geojson", max_features=2)


def test_export_refuses_existing_destination_and_manifest(tmp_path, monkeypatch):
    source = source_with_manifest(tmp_path)
    destination = tmp_path / "existing.geojson"
    destination.write_text("keep", encoding="utf-8")
    with pytest.raises(FileExistsError):
        export_catastro_geojson(source, destination)
    assert destination.read_text(encoding="utf-8") == "keep"


def test_export_does_not_overwrite_concurrent_destination(tmp_path, monkeypatch):
    source = source_with_manifest(tmp_path)
    monkeypatch.setitem(
        sys.modules, "geopandas",
        SimpleNamespace(read_file=lambda path: FakeFrame()),
    )
    destination = tmp_path / "raced.geojson"
    original_open = Path.open

    def race_on_exclusive_create(path, mode="r", *args, **kwargs):
        if path == destination and mode == "xb":
            with original_open(destination, "wb") as concurrent:
                concurrent.write(b"created by another process")
        return original_open(path, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", race_on_exclusive_create)
    with pytest.raises(FileExistsError):
        export_catastro_geojson(source, destination)

    assert destination.read_bytes() == b"created by another process"
    assert not (tmp_path / "raced.manifest.json").exists()
    assert not list(tmp_path.glob(".raced.*.export"))
