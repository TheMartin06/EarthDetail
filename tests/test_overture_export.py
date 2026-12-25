import json
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from earthdetail.overture_export import export_overture_geojson
from earthdetail.manifest import DatasetManifest, sha256_file, write_manifest


def add_source_manifest(source: Path):
    write_manifest(
        DatasetManifest(
            dataset_id="overture-test",
            provider="Overture Maps",
            product="Building extract",
            source_url="https://example.test/source.parquet",
            licence="CDLA-Permissive-2.0",
            attribution="Overture Maps",
            acquired_on=date(2026, 12, 24),
            source_crs="OGC:CRS84",
            coverage="Test AOI",
            sha256=sha256_file(source),
            processing=("Official client acquisition",),
        ),
        source.with_name(source.stem + ".manifest.json"),
    )


class FakeFrame:
    def __init__(self):
        self.geometry = SimpleNamespace(name="geometry")
        self.columns = ["geometry", "id"]
        self.crs = "EPSG:4326"
        self.empty = False
        self.rows = 2

    def __len__(self):
        return self.rows

    def to_crs(self, crs):
        assert crs == "EPSG:4326"
        return self

    def to_file(self, path, *, driver, index):
        assert driver == "GeoJSON"
        assert index is False
        Path(path).write_text(json.dumps({
            "type": "FeatureCollection",
            "features": [
                {"type": "Feature", "geometry": None, "properties": {"id": 1}},
                {"type": "Feature", "geometry": None, "properties": {"id": 2}},
            ],
        }), encoding="utf-8")



def install_fake_geo(monkeypatch, frame):
    fake_parquet = SimpleNamespace(
        ParquetFile=lambda path: SimpleNamespace(
            metadata=SimpleNamespace(num_rows=len(frame))
        )
    )

    monkeypatch.setitem(sys.modules, "geopandas", SimpleNamespace(read_parquet=lambda path: frame))
    monkeypatch.setitem(sys.modules, "pyarrow", SimpleNamespace(parquet=fake_parquet))
    monkeypatch.setitem(sys.modules, "pyarrow.parquet", fake_parquet)


def test_export_creates_derived_geojson_and_linked_manifest(tmp_path, monkeypatch):
    source = tmp_path / "source.parquet"
    source.write_bytes(b"PAR1 raw source")
    add_source_manifest(source)
    frame = FakeFrame()
    install_fake_geo(monkeypatch, frame)

    output, manifest_path, count, digest = export_overture_geojson(
        source, tmp_path / "processed" / "buildings.geojson"
    )

    assert output.is_file()
    assert manifest_path.is_file()
    assert count == 2
    assert len(digest) == 64
    assert source.read_bytes() == b"PAR1 raw source"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["sha256"] == digest
    assert manifest["licence"] == "CDLA-Permissive-2.0"
    assert manifest["attribution"] == "Overture Maps"
    assert any("Source SHA-256:" in step for step in manifest["processing"])


def test_export_refuses_to_overwrite_destination(tmp_path):
    source = tmp_path / "source.parquet"
    source.write_bytes(b"PAR1")
    add_source_manifest(source)
    destination = tmp_path / "existing.geojson"
    destination.write_text("keep", encoding="utf-8")
    with pytest.raises(FileExistsError):
        export_overture_geojson(source, destination)
    assert destination.read_text(encoding="utf-8") == "keep"


def test_export_rejects_missing_crs(tmp_path, monkeypatch):
    source = tmp_path / "source.parquet"
    source.write_bytes(b"PAR1")
    add_source_manifest(source)

    class NoCrsFrame(FakeFrame):
        def __init__(self):
            super().__init__()
            self.crs = None

    install_fake_geo(monkeypatch, NoCrsFrame())
    with pytest.raises(ValueError, match="no declared CRS"):
        export_overture_geojson(source, tmp_path / "out.geojson")


def test_export_rejects_feature_count_over_limit(tmp_path, monkeypatch):
    source = tmp_path / "source.parquet"
    source.write_bytes(b"PAR1")
    add_source_manifest(source)

    class LargeFrame(FakeFrame):
        def __init__(self):
            super().__init__()
            self.rows = 3

    install_fake_geo(monkeypatch, LargeFrame())
    with pytest.raises(ValueError, match="contains 3 features"):
        export_overture_geojson(source, tmp_path / "out.geojson", max_features=2)



def test_export_requires_verified_source_manifest(tmp_path):
    source = tmp_path / "source.parquet"
    source.write_bytes(b"PAR1")
    with pytest.raises(ValueError, match="no provenance manifest"):
        export_overture_geojson(source, tmp_path / "out.geojson")


def test_export_rejects_source_checksum_mismatch(tmp_path):
    source = tmp_path / "source.parquet"
    source.write_bytes(b"PAR1")
    add_source_manifest(source)
    source.write_bytes(b"PAR1 tampered")
    with pytest.raises(ValueError, match="checksum mismatch"):
        export_overture_geojson(source, tmp_path / "out.geojson")



def test_export_does_not_overwrite_concurrent_destination(tmp_path, monkeypatch):
    source = tmp_path / "source.parquet"
    source.write_bytes(b"PAR1 raw source")
    add_source_manifest(source)
    install_fake_geo(monkeypatch, FakeFrame())
    destination = tmp_path / "raced.geojson"
    original_open = Path.open

    def race_on_exclusive_create(path, mode="r", *args, **kwargs):
        if path == destination and mode == "xb":
            with original_open(destination, "wb") as concurrent:
                concurrent.write(b"created by another process")
        return original_open(path, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", race_on_exclusive_create)
    with pytest.raises(FileExistsError):
        export_overture_geojson(source, destination)

    assert destination.read_bytes() == b"created by another process"
    assert not (tmp_path / "raced.manifest.json").exists()
    assert not (tmp_path / ".raced.tmp.geojson").exists()
