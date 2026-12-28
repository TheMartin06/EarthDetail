from __future__ import annotations

import io

import pytest

from earthdetail import wms


CAPABILITIES = b"""<?xml version="1.0"?>
<WMS_Capabilities version="1.3.0" xmlns="http://www.opengis.net/wms">
  <Service><Title>PNOA Maxima Actualidad</Title></Service>
  <Capability><Layer>
    <Title>Root</Title>
    <Layer><Name>OI.OrthoimageCoverage</Name><Title>Ortofoto</Title></Layer>
    <Layer><Name>IGNBaseTodo</Name><Title>Base</Title></Layer>
  </Layer></Capability>
</WMS_Capabilities>
"""


def test_inspect_wms_parses_named_layers(monkeypatch):
    def fake_urlopen(request, timeout):
        assert request.full_url.startswith(wms.PNOA_MAXIMUM_CURRENT_WMS + "?")
        assert "REQUEST=GetCapabilities" in request.full_url
        assert timeout == 15
        return io.BytesIO(CAPABILITIES)

    monkeypatch.setattr(wms.urllib.request, "urlopen", fake_urlopen)
    result = wms.inspect_wms(wms.PNOA_MAXIMUM_CURRENT_WMS, timeout=15)
    assert result.version == "1.3.0"
    assert result.service_title == "PNOA Maxima Actualidad"
    assert [layer.name for layer in result.layers] == ["OI.OrthoimageCoverage", "IGNBaseTodo"]


def test_inspect_wms_rejects_non_https_and_invalid_xml(monkeypatch):
    with pytest.raises(ValueError):
        wms.inspect_wms("http://example.test/wms")

    monkeypatch.setattr(wms.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"not xml"))
    with pytest.raises(RuntimeError, match="invalid XML"):
        wms.inspect_wms(wms.PNOA_MAXIMUM_CURRENT_WMS)


def test_fetch_wms_map_builds_bounded_crs84_request(monkeypatch):
    import io
    from email.message import Message
    from urllib.parse import urlparse, parse_qs

    from earthdetail.wms import fetch_wms_map

    png = b"\x89PNG\r\n\x1a\n" + b"test-image"
    captured = {}

    class Response:
        headers = Message()
        def __enter__(self):
            self.headers["Content-Type"] = "image/png"
            return self
        def __exit__(self, *args):
            return False
        def read(self, size=-1):
            return png

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    result = fetch_wms_map(
        "https://example.invalid/wms", "pnoa", (-6.4, 40.1, -6.2, 40.3),
        width=800, height=600,
    )
    query = parse_qs(urlparse(captured["url"]).query)
    assert query["REQUEST"] == ["GetMap"]
    assert query["CRS"] == ["CRS:84"]
    assert query["BBOX"] == ["-6.4,40.1,-6.2,40.3"]
    assert result.image_bytes == png
    assert result.bbox == (-6.4, 40.1, -6.2, 40.3)


@pytest.mark.parametrize("bbox", [
    (-6.4, 40.3, -6.2, 40.1),
    (-181, 40.1, -6.2, 40.3),
    (-6.4, 40.1, -6.2, float("nan")),
])
def test_fetch_wms_map_rejects_invalid_bbox(bbox):
    from earthdetail.wms import fetch_wms_map

    with pytest.raises(ValueError, match="bbox"):
        fetch_wms_map("https://example.invalid/wms", "pnoa", bbox)


def test_fetch_wms_map_rejects_oversized_image_request():
    from earthdetail.wms import fetch_wms_map

    with pytest.raises(ValueError, match="12-megapixel"):
        fetch_wms_map(
            "https://example.invalid/wms", "pnoa", (-6.4, 40.1, -6.2, 40.3),
            width=4096, height=4096,
        )


def test_fetch_wms_map_rejects_service_exception_payload(monkeypatch):
    from email.message import Message
    from earthdetail.wms import fetch_wms_map

    class Response:
        headers = Message()
        def __enter__(self):
            self.headers["Content-Type"] = "text/xml"
            return self
        def __exit__(self, *args):
            return False
        def read(self, size=-1):
            return b"<ServiceException>Unknown layer</ServiceException>"

    monkeypatch.setattr("urllib.request.urlopen", lambda *args, **kwargs: Response())
    with pytest.raises(RuntimeError, match="valid PNG"):
        fetch_wms_map(
            "https://example.invalid/wms", "missing-layer",
            (-6.4, 40.1, -6.2, 40.3),
        )



@pytest.mark.parametrize(
    ("zoom", "expected"),
    [
        (0.5, (1600, 1000)),
        (1.0, (1600, 1000)),
        (2.0, (3200, 2000)),
        (8.0, (4096, 2560)),
        (20.0, (4096, 2560)),
    ],
)
def test_wms_dimensions_for_zoom_are_bounded_and_add_detail(zoom, expected):
    from earthdetail.wms import wms_dimensions_for_zoom

    width, height = wms_dimensions_for_zoom(1600, 1000, zoom)
    assert (width, height) == expected
    assert width * height <= 12_000_000


@pytest.mark.parametrize("zoom", [0, -1, float("nan"), float("inf"), True])
def test_wms_dimensions_for_zoom_rejects_invalid_zoom(zoom):
    from earthdetail.wms import wms_dimensions_for_zoom

    with pytest.raises(ValueError, match="zoom_factor"):
        wms_dimensions_for_zoom(1600, 1000, zoom)



def test_pnoa_layer_descriptions_distinguish_orthophoto_mosaic_and_global_background():
    from earthdetail.wms import pnoa_layer_description

    assert "Ortofotografía" in pnoa_layer_description("OI.OrthoimageCoverage")
    assert "Huellas" in pnoa_layer_description("OI.MosaicElement")
    assert "contexto general" in pnoa_layer_description("fondo")


def test_inspect_wms_rejects_dtd_declarations(monkeypatch):
    payload = b'<!DOCTYPE x [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><WMS_Capabilities/>'
    monkeypatch.setattr(wms.urllib.request, "urlopen", lambda *args, **kwargs: io.BytesIO(payload))
    with pytest.raises(RuntimeError, match="DTD/entity"):
        wms.inspect_wms("https://example.invalid/wms")
