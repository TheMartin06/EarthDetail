from __future__ import annotations
import io
import pytest
from earthdetail import catastro

CAPABILITIES = b"""<?xml version="1.0"?>
<wfs:WFS_Capabilities xmlns:wfs="http://www.opengis.net/wfs/2.0" version="2.0.0">
 <ows:ServiceIdentification xmlns:ows="http://www.opengis.net/ows/1.1"><ows:Title>Catastro INSPIRE Buildings</ows:Title></ows:ServiceIdentification>
 <wfs:FeatureTypeList>
  <wfs:FeatureType><wfs:Name>BU.Building</wfs:Name><wfs:Title>Buildings</wfs:Title></wfs:FeatureType>
  <wfs:FeatureType><wfs:Name>BU.BuildingPart</wfs:Name><wfs:Title>Building parts</wfs:Title></wfs:FeatureType>
 </wfs:FeatureTypeList>
 <ows:OperationsMetadata xmlns:ows="http://www.opengis.net/ows/1.1">
  <ows:Operation name="GetCapabilities"/><ows:Operation name="GetFeature"/><ows:Operation name="DescribeFeatureType"/>
 </ows:OperationsMetadata>
 <wfs:OutputFormats><wfs:Format>application/gml+xml; version=3.2</wfs:Format></wfs:OutputFormats>
</wfs:WFS_Capabilities>"""

def test_inspect_catastro_wfs_parses_metadata(monkeypatch):
    captured = {}
    def fake(request, timeout):
        captured["url"], captured["timeout"] = request.full_url, timeout
        return io.BytesIO(CAPABILITIES)
    monkeypatch.setattr(catastro.urllib.request, "urlopen", fake)
    result = catastro.inspect_catastro_wfs("buildings", timeout=12)
    assert "wfsBU.aspx" in captured["url"] and "request=GetCapabilities" in captured["url"]
    assert captured["timeout"] == 12
    assert result.version == "2.0.0" and result.title == "Catastro INSPIRE Buildings"
    assert [f.name for f in result.feature_types] == ["BU.Building", "BU.BuildingPart"]
    assert "GetFeature" in result.operations
    assert any("gml" in f for f in result.output_formats)

def test_unknown_theme():
    with pytest.raises(ValueError, match="Unknown Catastro"):
        catastro.inspect_catastro_wfs("owners")

def test_invalid_xml(monkeypatch):
    monkeypatch.setattr(catastro.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"broken"))
    with pytest.raises(RuntimeError, match="invalid XML"):
        catastro.inspect_catastro_wfs("parcels")

def test_non_capabilities(monkeypatch):
    monkeypatch.setattr(catastro.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"<html/>"))
    with pytest.raises(RuntimeError, match="Not a WFS"):
        catastro.inspect_catastro_wfs("addresses")

def test_oversized_response(monkeypatch):
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self, size=-1): return b"x" * (catastro.MAX_CAPABILITIES_BYTES + 1)
    monkeypatch.setattr(catastro.urllib.request, "urlopen", lambda *a, **k: Response())
    with pytest.raises(RuntimeError, match="5 MiB"):
        catastro.inspect_catastro_wfs("buildings")

def test_dtd_and_entity_declarations_are_rejected(monkeypatch):
    payload = b'<!DOCTYPE x [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><Capabilities/>'
    monkeypatch.setattr(catastro.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(payload))
    with pytest.raises(RuntimeError, match="DTD/entity"):
        catastro.inspect_catastro_wfs("buildings")


def test_utf16_dtd_declarations_are_rejected(monkeypatch):
    payload = '<!DOCTYPE x [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><Capabilities/>'.encode("utf-16")
    monkeypatch.setattr(catastro.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(payload))
    with pytest.raises(RuntimeError, match="UTF-8"):
        catastro.inspect_catastro_wfs("buildings")
