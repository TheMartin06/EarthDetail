import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from earthdetail.overture_export import export_overture_geojson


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


def test_export_creates_derived_geojson_and_linked_manifest(tmp_path, monkeypatch):
    source = tmp_path / "source.parquet"
    source.write_bytes(b"PAR1 raw source")
    frame = FakeFrame()
    monkeypatch.setitem(sys.modules, "geopandas", SimpleNamespace(read_parquet=lambda path: frame))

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
    assert any("Source SHA-256:" in step for step in manifest["processing"])


def test_export_refuses_to_overwrite_destination(tmp_path):
    source = tmp_path / "source.parquet"
    source.write_bytes(b"PAR1")
    destination = tmp_path / "existing.geojson"
    destination.write_text("keep", encoding="utf-8")
    with pytest.raises(FileExistsError):
        export_overture_geojson(source, destination)
    assert destination.read_text(encoding="utf-8") == "keep"


def test_export_rejects_missing_crs(tmp_path, monkeypatch):
    source = tmp_path / "source.parquet"
    source.write_bytes(b"PAR1")

    class NoCrsFrame(FakeFrame):
        def __init__(self):
            super().__init__()
            self.crs = None

    monkeypatch.setitem(sys.modules, "geopandas", SimpleNamespace(read_parquet=lambda path: NoCrsFrame()))
    with pytest.raises(ValueError, match="no declared CRS"):
        export_overture_geojson(source, tmp_path / "out.geojson")


def test_export_rejects_feature_count_over_limit(tmp_path, monkeypatch):
    source = tmp_path / "source.parquet"
    source.write_bytes(b"PAR1")

    class LargeFrame(FakeFrame):
        def __init__(self):
            super().__init__()
            self.rows = 3

    monkeypatch.setitem(sys.modules, "geopandas", SimpleNamespace(read_parquet=lambda path: LargeFrame()))
    with pytest.raises(ValueError, match="contains 3 features"):
        export_overture_geojson(source, tmp_path / "out.geojson", max_features=2)
