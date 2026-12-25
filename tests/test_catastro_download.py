import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from earthdetail.area import BoundingBox
from earthdetail import catastro_download as download


class Response:
    def __init__(self, payload):
        self.payload = payload
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self, size=-1):
        return self.payload[:size]


def fake_pyproj(monkeypatch, scale=100_000):
    class Transformer:
        @staticmethod
        def from_crs(source, target, *, always_xy):
            assert source == "EPSG:4326"
            assert target == "EPSG:25829"
            assert always_xy is True
            return SimpleNamespace(transform=lambda x, y: (x * scale, y * scale))
    monkeypatch.setitem(sys.modules, "pyproj", SimpleNamespace(Transformer=Transformer))


def test_download_preserves_raw_gml_and_manifest(tmp_path, monkeypatch):
    fake_pyproj(monkeypatch)
    payload = b"""<?xml version="1.0"?>
    <wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0">
      <wfs:member><bu:Building xmlns:bu="urn:test"/></wfs:member>
      <wfs:member><bu:Building xmlns:bu="urn:test"/></wfs:member>
    </wfs:FeatureCollection>"""
    calls = {}
    def fake_urlopen(request, timeout):
        calls["url"] = request.full_url
        calls["timeout"] = timeout
        return Response(payload)
    monkeypatch.setattr(download.urllib.request, "urlopen", fake_urlopen)

    target = tmp_path / "azabal-buildings.gml"
    data, manifest_path, count, digest = download.download_catastro_gml(
        "buildings", BoundingBox(-6.201, 40.201, -6.200, 40.202),
        target, zone_id="azabal", epsg=25829,
    )
    assert data.read_bytes() == payload
    assert count == 2
    assert len(digest) == 64
    assert "typenames=BU.BUILDING" in calls["url"]
    assert "count=5000" in calls["url"]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["sha256"] == digest
    assert manifest["zone_id"] == "azabal"
    assert manifest["source_crs"] == "EPSG:25829"


def test_download_refuses_overwrite_before_network(tmp_path, monkeypatch):
    fake_pyproj(monkeypatch)
    target = tmp_path / "existing.gml"
    target.write_bytes(b"preserve")
    monkeypatch.setattr(download.urllib.request, "urlopen", lambda *a, **k: pytest.fail("network called"))
    with pytest.raises(FileExistsError):
        download.download_catastro_gml(
            "buildings", BoundingBox(-6.201, 40.201, -6.200, 40.202),
            target, zone_id="azabal", epsg=25829,
        )
    assert target.read_bytes() == b"preserve"


def test_download_rejects_area_over_service_limit(tmp_path, monkeypatch):
    fake_pyproj(monkeypatch, scale=1_000_000)
    monkeypatch.setattr(download.urllib.request, "urlopen", lambda *a, **k: pytest.fail("network called"))
    with pytest.raises(ValueError, match="4 km²"):
        download.download_catastro_gml(
            "buildings", BoundingBox(-6.21, 40.20, -6.19, 40.22),
            tmp_path / "large.gml", zone_id="azabal", epsg=25829,
        )


def test_download_rejects_xml_exception_response(tmp_path, monkeypatch):
    fake_pyproj(monkeypatch)
    monkeypatch.setattr(download.urllib.request, "urlopen",
                        lambda *a, **k: Response(b"<ows:ExceptionReport xmlns:ows='urn:test'/>"))
    with pytest.raises(RuntimeError, match="FeatureCollection"):
        download.download_catastro_gml(
            "buildings", BoundingBox(-6.201, 40.201, -6.200, 40.202),
            tmp_path / "bad.gml", zone_id="azabal", epsg=25829,
        )


def test_download_rejects_dtd_payload(tmp_path, monkeypatch):
    fake_pyproj(monkeypatch)
    payload = b'<!DOCTYPE x [<!ENTITY e "x">]><FeatureCollection/>'
    monkeypatch.setattr(download.urllib.request, "urlopen", lambda *a, **k: Response(payload))
    with pytest.raises(RuntimeError, match="DTD/entity"):
        download.download_catastro_gml(
            "buildings", BoundingBox(-6.201, 40.201, -6.200, 40.202),
            tmp_path / "bad.gml", zone_id="azabal", epsg=25829,
        )



def test_download_refuses_existing_manifest_before_network(tmp_path, monkeypatch):
    fake_pyproj(monkeypatch)
    target = tmp_path / "buildings.gml"
    manifest = tmp_path / "buildings.manifest.json"
    manifest.write_text("keep", encoding="utf-8")
    monkeypatch.setattr(download.urllib.request, "urlopen", lambda *a, **k: pytest.fail("network called"))
    with pytest.raises(FileExistsError, match="provenance manifest"):
        download.download_catastro_gml(
            "buildings", BoundingBox(-6.201, 40.201, -6.200, 40.202),
            target, zone_id="azabal", epsg=25829,
        )
    assert manifest.read_text(encoding="utf-8") == "keep"


def test_download_rejects_mismatched_utm_zone_before_network(tmp_path, monkeypatch):
    fake_pyproj(monkeypatch)
    monkeypatch.setattr(download.urllib.request, "urlopen", lambda *a, **k: pytest.fail("network called"))
    with pytest.raises(ValueError, match="does not match"):
        download.download_catastro_gml(
            "buildings", BoundingBox(-6.201, 40.201, -6.200, 40.202),
            tmp_path / "bad.gml", zone_id="azabal", epsg=25830,
        )

def test_download_rejects_utf16_xml_before_entity_parsing(tmp_path, monkeypatch):
    fake_pyproj(monkeypatch)
    # A byte-level ASCII scan can miss declarations in UTF-16 payloads.
    payload = '<?xml version="1.0" encoding="UTF-16"?><!DOCTYPE x [<!ENTITY e "x">]><FeatureCollection/>'.encode("utf-16")
    monkeypatch.setattr(download.urllib.request, "urlopen", lambda *a, **k: Response(payload))
    with pytest.raises(RuntimeError, match="UTF-8 encoding"):
        download.download_catastro_gml(
            "buildings", BoundingBox(-6.201, 40.201, -6.200, 40.202),
            tmp_path / "utf16.gml", zone_id="azabal", epsg=25829,
        )

def test_download_rejects_case_insensitive_spaced_dtd_declaration(tmp_path, monkeypatch):
    fake_pyproj(monkeypatch)
    payload = b'<?xml version="1.0"?><! dOcTyPe x [<! EnTiTy e "x">]><FeatureCollection/>'
    monkeypatch.setattr(download.urllib.request, "urlopen", lambda *a, **k: Response(payload))
    with pytest.raises(RuntimeError, match="DTD/entity"):
        download.download_catastro_gml(
            "buildings", BoundingBox(-6.201, 40.201, -6.200, 40.202),
            tmp_path / "spaced-dtd.gml", zone_id="azabal", epsg=25829,
        )


def test_download_rejects_invalid_utf8_xml(tmp_path, monkeypatch):
    fake_pyproj(monkeypatch)
    payload = b'<?xml version="1.0" encoding="UTF-8"?><FeatureCollection>\xff</FeatureCollection>'
    monkeypatch.setattr(download.urllib.request, "urlopen", lambda *a, **k: Response(payload))
    with pytest.raises(RuntimeError, match="UTF-8 encoding"):
        download.download_catastro_gml(
            "buildings", BoundingBox(-6.201, 40.201, -6.200, 40.202),
            tmp_path / "invalid-utf8.gml", zone_id="azabal", epsg=25829,
        )




def test_projected_bbox_includes_curved_edge_extrema(monkeypatch):
    class Transformer:
        @staticmethod
        def from_crs(source, target, *, always_xy):
            assert source == "EPSG:4326"
            assert target == "EPSG:25829"
            assert always_xy is True

            def transform(longitude, latitude):
                # Simulate a curved projected parallel whose midpoint extends
                # beyond the values obtained by transforming only the corners.
                curve = (0.0005 ** 2 - (longitude + 6.2005) ** 2) * 1_000_000_000
                return longitude * 100_000, latitude * 100_000 + curve

            return SimpleNamespace(transform=transform)

    monkeypatch.setitem(sys.modules, "pyproj", SimpleNamespace(Transformer=Transformer))
    projected = download._projected_bbox(
        BoundingBox(-6.201, 40.2, -6.2, 40.201), 25829
    )

    # The midpoint of the northern edge is 250 m north of either corner.
    assert projected[3] == pytest.approx(4_020_350)



@pytest.mark.parametrize("invalid_coordinate", [float("nan"), float("inf"), float("-inf")])
def test_projected_bbox_rejects_non_finite_coordinates(monkeypatch, invalid_coordinate):
    class Transformer:
        @staticmethod
        def from_crs(source, target, *, always_xy):
            return SimpleNamespace(
                transform=lambda longitude, latitude: (invalid_coordinate, latitude)
            )


@pytest.mark.parametrize("invalid_coordinate", [float("nan"), float("inf"), float("-inf")])
def test_projected_bbox_rejects_non_finite_coordinates(monkeypatch, invalid_coordinate):
    class Transformer:
        @staticmethod
        def from_crs(source, target, *, always_xy):
            return SimpleNamespace(
                transform=lambda longitude, latitude: (invalid_coordinate, latitude)
            )


def test_download_does_not_overwrite_concurrent_destination(tmp_path, monkeypatch):
    fake_pyproj(monkeypatch)
    payload = b"""<wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0">
      <wfs:member><bu:Building xmlns:bu="urn:test"/></wfs:member>
    </wfs:FeatureCollection>"""
    monkeypatch.setattr(download.urllib.request, "urlopen", lambda *a, **k: Response(payload))
    target = tmp_path / "raced.gml"
    original_open = Path.open

    def race_on_exclusive_create(path, mode="r", *args, **kwargs):
        if path == target and mode == "xb":
            with original_open(target, "wb") as concurrent:
                concurrent.write(b"created by another process")
        return original_open(path, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", race_on_exclusive_create)
    with pytest.raises(FileExistsError):
        download.download_catastro_gml(
            "buildings", BoundingBox(-6.201, 40.201, -6.200, 40.202),
            target, zone_id="azabal", epsg=25829,
        )

    assert target.read_bytes() == b"created by another process"
    assert not (tmp_path / "raced.manifest.json").exists()
    assert not list(tmp_path.glob(".raced.gml.*.download"))
