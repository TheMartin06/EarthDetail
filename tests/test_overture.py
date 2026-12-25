import json
from pathlib import Path

import pytest

from earthdetail.area import BoundingBox
from earthdetail import overture


def test_discover_latest_release_reads_stac(monkeypatch):
    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self, size=-1):
            return json.dumps({"latest": "2026-12-16.0"}).encode()

    monkeypatch.setattr(overture, "urlopen", lambda *args, **kwargs: Response())
    release = overture.discover_latest_release()
    assert release.release_id == "2026-12-16.0"


@pytest.mark.parametrize("payload", [
    b"not-json",
    b'{"links":[]}',
    b'{"latest":"../../evil"}',
])
def test_discover_latest_release_rejects_invalid_catalogue(monkeypatch, payload):
    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self, size=-1):
            return payload

    monkeypatch.setattr(overture, "urlopen", lambda *args, **kwargs: Response())
    with pytest.raises(RuntimeError):
        overture.discover_latest_release()


def test_discover_latest_release_enforces_response_limit(monkeypatch):
    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self, size=-1):
            return b"x" * (size + 1)

    monkeypatch.setattr(overture, "urlopen", lambda *args, **kwargs: Response())
    with pytest.raises(RuntimeError, match="2 MiB"):
        overture.discover_latest_release()


def test_download_overture_uses_exact_release_and_writes_manifest(tmp_path, monkeypatch):
    calls = {}

    class Reader:
        schema = "mock-schema"

    def record_batch_reader(feature_type, *, bbox, release, stac, connect_timeout, request_timeout):
        calls.update(feature_type=feature_type, bbox=bbox, release=release, stac=stac,
                     connect_timeout=connect_timeout, request_timeout=request_timeout)
        return Reader()

    class Writer:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False

    def get_writer(fmt, path, *, schema):
        assert fmt == "geoparquet"
        assert schema == "mock-schema"
        Path(path).write_bytes(b"PAR1mock parquet payload")
        return Writer()

    monkeypatch.setitem(__import__("sys").modules, "overturemaps", type("M", (), {
        "record_batch_reader": staticmethod(record_batch_reader)
    })())
    monkeypatch.setitem(__import__("sys").modules, "overturemaps.core", type("C", (), {
        "StacIndexWarning": type("StacIndexWarning", (Warning,), {}),
    })())
    monkeypatch.setitem(__import__("sys").modules, "overturemaps.writers", type("W", (), {
        "copy": staticmethod(lambda reader, writer: None),
        "get_writer": staticmethod(get_writer),
    })())

    destination = tmp_path / "buildings.parquet"
    result = overture.download_overture(
        "building",
        BoundingBox(-6.2, 40.2, -6.1, 40.3),
        destination,
        zone_id="azabal",
        release=overture.OvertureRelease("2026-12-16.0"),
    )
    assert calls == {
        "feature_type": "building",
        "bbox": (-6.2, 40.2, -6.1, 40.3),
        "release": "2026-12-16.0",
        "stac": True,
        "connect_timeout": 15,
        "request_timeout": 120,
    }
    assert result.data_path.exists()
    assert result.manifest_path.exists()
    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert manifest["sha256"] == result.sha256
    assert manifest["zone_id"] == "azabal"
    assert "2026-12-16.0" in manifest["product"]
    assert manifest["coverage"].startswith("WGS84 bbox")


def test_download_overture_refuses_overwrite(tmp_path):
    destination = tmp_path / "existing.parquet"
    destination.write_bytes(b"keep")
    with pytest.raises(FileExistsError):
        overture.download_overture(
            "building",
            BoundingBox(-6.2, 40.2, -6.1, 40.3),
            destination,
            zone_id="azabal",
            release=overture.OvertureRelease("2026-12-16.0"),
        )


@pytest.mark.parametrize("bounds", [
    BoundingBox(-10, 40, -7, 41),
    BoundingBox(-10, 40, -9, 43),
])
def test_download_overture_limits_area_size(tmp_path, bounds):
    with pytest.raises(ValueError, match="AOI"):
        overture.download_overture(
            "building",
            bounds,
            tmp_path / "too-large.parquet",
            zone_id="azabal",
            release=overture.OvertureRelease("2026-12-16.0"),
        )


def test_download_overture_rejects_unknown_feature_type(tmp_path):
    with pytest.raises(ValueError, match="Unsupported"):
        overture.download_overture(
            "planet",
            BoundingBox(-6.2, 40.2, -6.1, 40.3),
            tmp_path / "data.parquet",
            zone_id="azabal",
            release=overture.OvertureRelease("2026-12-16.0"),
        )


def test_download_overture_refuses_existing_manifest_before_client(tmp_path, monkeypatch):
    destination = tmp_path / "buildings.parquet"
    manifest = tmp_path / "buildings.manifest.json"
    manifest.write_text("keep", encoding="utf-8")
    monkeypatch.setitem(__import__("sys").modules, "overturemaps", None)
    with pytest.raises(FileExistsError, match="provenance manifest"):
        overture.download_overture(
            "building",
            BoundingBox(-6.2, 40.2, -6.1, 40.3),
            destination,
            zone_id="azabal",
            release=overture.OvertureRelease("2026-12-16.0"),
        )
    assert manifest.read_text(encoding="utf-8") == "keep"
    assert not destination.exists()


@pytest.mark.parametrize("release_id", ["../latest", "", "x" * 41, "release/unsafe"])
def test_download_overture_rejects_invalid_release_identifier(tmp_path, release_id):
    with pytest.raises(ValueError, match="release identifier"):
        overture.download_overture(
            "building",
            BoundingBox(-6.2, 40.2, -6.1, 40.3),
            tmp_path / "data.parquet",
            zone_id="azabal",
            release=overture.OvertureRelease(release_id),
        )


def test_download_overture_does_not_overwrite_concurrent_destination(tmp_path, monkeypatch):
    destination = tmp_path / "buildings.parquet"

    class Reader:
        schema = "mock-schema"

    class Writer:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False

    def record_batch_reader(*args, **kwargs):
        return Reader()

    def get_writer(fmt, path, *, schema):
        Path(path).write_bytes(b"PAR1 temporary data")
        return Writer()

    real_path_open = Path.open

    def create_concurrent_destination(path, mode="r", *args, **kwargs):
        if path == destination and mode == "xb":
            destination.write_bytes(b"concurrent user's data")
        return real_path_open(path, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", create_concurrent_destination)
    monkeypatch.setitem(__import__("sys").modules, "overturemaps", type("M", (), {
        "record_batch_reader": staticmethod(record_batch_reader)
    })())
    monkeypatch.setitem(__import__("sys").modules, "overturemaps.core", type("C", (), {
        "StacIndexWarning": type("StacIndexWarning", (Warning,), {}),
    })())
    monkeypatch.setitem(__import__("sys").modules, "overturemaps.writers", type("W", (), {
        "copy": staticmethod(lambda reader, writer: None),
        "get_writer": staticmethod(get_writer),
    })())

    with pytest.raises(FileExistsError):
        overture.download_overture(
            "building",
            BoundingBox(-6.2, 40.2, -6.1, 40.3),
            destination,
            zone_id="azabal",
            release=overture.OvertureRelease("2026-12-16.0"),
        )

    assert destination.read_bytes() == b"concurrent user's data"
    assert not (tmp_path / "buildings.manifest.json").exists()
    assert not list(tmp_path.glob(".*.parquet"))


def test_download_overture_limits_geographic_area(tmp_path):
    # A 0.2° square around Extremadura is roughly 370 km²: below the
    # old 2° width/height caps, but too large for a local acquisition.
    with pytest.raises(ValueError, match="100 km²"):
        overture.download_overture(
            "building",
            BoundingBox(-6.3, 40.2, -6.1, 40.4),
            tmp_path / "too-large.parquet",
            zone_id="azabal",
            release=overture.OvertureRelease("2026-12-16.0"),
        )
