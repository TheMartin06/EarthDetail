import io
from email.message import Message
from urllib.error import URLError

import pytest

from earthdetail import pnoa_records
from earthdetail.pnoa_records import parse_pnoa_record


HTML = """
<html><body>
<p>Producto: Ortofotos PNOA Máxima Actualidad</p>
<p>Fichero: PNOA_MA_OF_ETRS89_HU29_H25_0001_2.TIF</p>
<p>Fecha: 09/2023</p>
<p>Escala: 0,15 M</p>
<p>Tamaño: 351.89 (Mb)</p>
<p>Formato: COG</p>
<p>Sistema de Referencia Geodésico: ETRS89 en la península; proyección UTM.</p>
<p>Unidad de descarga: Cada mosaico cubre una hoja del MTN25.</p>
</body></html>
"""


def test_parse_cnig_pnoa_file_record():
    record = parse_pnoa_record(11547121, HTML)
    assert record.record_id == 11547121
    assert record.filename == "PNOA_MA_OF_ETRS89_HU29_H25_0001_2.TIF"
    assert record.product == "Ortofotos PNOA Máxima Actualidad"
    assert record.published_date == "09/2023"
    assert record.size_mb == 351.89
    assert record.scale == "0,15 M"
    assert record.format == "COG"
    assert "MTN25" in record.download_unit
    assert record.direct_download_url is None
    assert record.detail_url.endswith("sec=11547121")


def test_rejects_non_pnoa_record_and_unsafe_filename():
    with pytest.raises(ValueError, match="not identified"):
        parse_pnoa_record(1, "<p>Producto: Mapa topográfico</p><p>Fichero: mapa.tif</p>")
    bad = HTML.replace("PNOA_MA_OF_ETRS89_HU29_H25_0001_2.TIF", "../../secret.TIF")
    with pytest.raises(ValueError, match="safe"):
        parse_pnoa_record(1, bad)


def test_rejects_invalid_record_ids_and_oversized_html():
    with pytest.raises(ValueError, match="positive"):
        parse_pnoa_record(0, HTML)
    with pytest.raises(ValueError, match="512 KiB"):
        parse_pnoa_record(1, HTML + (" " * (512 * 1024)))


def test_inspect_uses_https_and_parses_bounded_response(monkeypatch):
    message = Message()
    message["Content-Type"] = "text/html; charset=utf-8"

    class Response(io.BytesIO):
        headers = message
        def geturl(self):
            return "https://centrodedescargas.cnig.es/CentroDescargas/detalleArchivo?sec=11547121"
        def __enter__(self):
            return self
        def __exit__(self, *args):
            self.close()

    seen = {}
    def fake_urlopen(request, timeout):
        seen["url"] = request.full_url
        seen["timeout"] = timeout
        return Response(HTML.encode("utf-8"))

    monkeypatch.setattr(pnoa_records.urllib.request, "urlopen", fake_urlopen)
    record = pnoa_records.inspect_pnoa_record(11547121, timeout=12)
    assert record.size_mb == 351.89
    assert seen["url"].startswith("https://")
    assert seen["timeout"] == 12


def test_rejects_redirect_to_http(monkeypatch):
    message = Message()
    message["Content-Type"] = "text/html"
    class Response(io.BytesIO):
        headers = message
        def geturl(self):
            return "http://example.test/unsafe"
        def __enter__(self):
            return self
        def __exit__(self, *args):
            self.close()
    monkeypatch.setattr(pnoa_records.urllib.request, "urlopen", lambda *a, **k: Response(HTML.encode()))
    with pytest.raises(ValueError, match="away from HTTPS"):
        pnoa_records.inspect_pnoa_record(1)


def test_wraps_network_errors(monkeypatch):
    monkeypatch.setattr(
        pnoa_records.urllib.request, "urlopen",
        lambda *a, **k: (_ for _ in ()).throw(URLError("offline")),
    )
    with pytest.raises(RuntimeError, match="Could not inspect"):
        pnoa_records.inspect_pnoa_record(1)
