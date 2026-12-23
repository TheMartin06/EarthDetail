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
