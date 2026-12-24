"""Read official per-file metadata from the CNIG download catalogue.

This is metadata inspection only. CNIG's page does not expose a stable public
direct-download URL in its server-rendered record, so this module never guesses
or constructs one.
"""
from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser
import re
import urllib.error
import urllib.request

CNIG_DETAIL_URL = "https://centrodedescargas.cnig.es/CentroDescargas/detalleArchivo?sec="
MAX_RESPONSE_BYTES = 512 * 1024
DEFAULT_TIMEOUT = 20


@dataclass(frozen=True, slots=True)
class PNOAFileRecord:
    record_id: int
    product: str
    filename: str
    published_date: str | None
    scale: str | None
    size_mb: float | None
    format: str
    reference_system: str | None
    download_unit: str | None
    detail_url: str
    direct_download_url: None = None


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if text:
            self.parts.append(text)


def _field(text: str, label: str) -> str | None:
    match = re.search(
        rf"(?:^|\s){re.escape(label)}\s*:\s*(.*?)(?=\s+(?:Producto|Fichero|Fecha|Escala|Tamaño|Formato|Sistema de Referencia Geodésico|Unidad de descarga)\s*:|$)",
        text,
        flags=re.IGNORECASE,
    )
    return match.group(1).strip() if match else None


def parse_pnoa_record(record_id: int, html: str) -> PNOAFileRecord:
    if isinstance(record_id, bool) or record_id <= 0:
        raise ValueError("CNIG record ID must be a positive integer.")
    if not isinstance(html, str) or not html.strip() or len(html.encode("utf-8")) > MAX_RESPONSE_BYTES:
        raise ValueError("CNIG detail response is empty or exceeds the 512 KiB limit.")

    parser = _TextExtractor()
    parser.feed(html)
    text = " ".join(parser.parts)
    product = _field(text, "Producto")
    filename = _field(text, "Fichero")
    if not product or "pnoa" not in product.casefold():
        raise ValueError("CNIG record is not identified as a PNOA product.")
    if not filename or not re.fullmatch(r"[A-Za-z0-9_.-]+\.(?:TIF|TIFF|XML|ZIP)", filename, re.IGNORECASE):
        raise ValueError("CNIG record has no safe, recognised PNOA filename.")

    date_value = _field(text, "Fecha")
    size_value = _field(text, "Tamaño")
    size_mb = None
    if size_value:
        numeric = re.search(r"([0-9]+(?:[.,][0-9]+)?)", size_value)
        if numeric:
            size_mb = float(numeric.group(1).replace(",", "."))
            if size_mb < 0:
                raise ValueError("CNIG record reports an invalid file size.")
    scale = _field(text, "Escala")
    fmt = _field(text, "Formato") or filename.rsplit(".", 1)[-1].upper()
    reference_system = _field(text, "Sistema de Referencia Geodésico")
    download_unit = _field(text, "Unidad de descarga")

    return PNOAFileRecord(
        record_id=record_id,
        product=product,
        filename=filename.replace("\\_", "_"),
        published_date=date_value,
        scale=scale,
        size_mb=size_mb,
        format=fmt,
        reference_system=reference_system,
        download_unit=download_unit,
        detail_url=CNIG_DETAIL_URL + str(record_id),
    )


def inspect_pnoa_record(record_id: int, *, timeout: int = DEFAULT_TIMEOUT) -> PNOAFileRecord:
    """Fetch one official CNIG record with bounded response and strict HTTPS."""
    if isinstance(record_id, bool) or record_id <= 0:
        raise ValueError("CNIG record ID must be a positive integer.")
    if not 1 <= timeout <= 120:
        raise ValueError("Timeout must be between 1 and 120 seconds.")
    request = urllib.request.Request(
        CNIG_DETAIL_URL + str(record_id),
        headers={"User-Agent": "EarthDetail/0.4 (official metadata inspection)"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            if response.geturl().split(":", 1)[0].lower() != "https":
                raise ValueError("CNIG redirected the metadata request away from HTTPS.")
            content_type = response.headers.get("Content-Type", "").lower()
            if "html" not in content_type and "text" not in content_type:
                raise ValueError("CNIG detail endpoint returned an unexpected content type.")
            payload = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Could not inspect CNIG PNOA record: {exc}") from exc
    if len(payload) > MAX_RESPONSE_BYTES:
        raise ValueError("CNIG detail response exceeds the 512 KiB limit.")
    try:
        html = payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("CNIG detail response is not valid UTF-8.") from exc
    return parse_pnoa_record(record_id, html)
