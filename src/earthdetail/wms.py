"""Read-only WMS capabilities inspection for official PNOA services."""
from __future__ import annotations

import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass

PNOA_MAXIMUM_CURRENT_WMS = "https://www.ign.es/wms-inspire/pnoa-ma"
PNOA_HISTORICAL_WMS = "https://www.ign.es/wms/pnoa-historico"


@dataclass(frozen=True, slots=True)
class WMSLayer:
    name: str
    title: str


@dataclass(frozen=True, slots=True)
class WMSCapabilities:
    endpoint: str
    service_title: str
    version: str
    layers: tuple[WMSLayer, ...]


def inspect_wms(endpoint: str, *, timeout: int = 25) -> WMSCapabilities:
    """Fetch and parse WMS GetCapabilities; this does not prove AOI image coverage."""
    if not endpoint.startswith("https://") or "?" in endpoint or "#" in endpoint:
        raise ValueError("WMS endpoint must be a clean HTTPS URL.")
    if not 1 <= timeout <= 90:
        raise ValueError("timeout must be between 1 and 90 seconds.")
    query = urllib.parse.urlencode({
        "SERVICE": "WMS", "REQUEST": "GetCapabilities", "VERSION": "1.3.0",
    })
    url = endpoint + "?" + query
    request = urllib.request.Request(
        url, headers={"User-Agent": "EarthDetail/0.4 (read-only geospatial QA)",
                      "Accept": "application/xml,text/xml"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = response.read(5 * 1024 * 1024 + 1)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"WMS returned HTTP {exc.code}.") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"Could not reach WMS service: {exc}") from exc
    if len(payload) > 5 * 1024 * 1024:
        raise RuntimeError("WMS capabilities response exceeded 5 MiB.")
    try:
        xml_text = payload.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise RuntimeError("WMS capabilities XML must use UTF-8 encoding.") from exc
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", xml_text, flags=re.IGNORECASE):
        raise RuntimeError("WMS capabilities contain a prohibited DTD/entity declaration.")
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise RuntimeError("WMS returned invalid XML capabilities.") from exc

    def local_name(tag: str) -> str:
        return tag.rsplit("}", 1)[-1]

    def child_text(element: ET.Element, wanted: str) -> str:
        for child in element.iter():
            if local_name(child.tag) == wanted and child.text:
                return child.text.strip()
        return ""

    if local_name(root.tag) not in {"WMS_Capabilities", "WMT_MS_Capabilities"}:
        service_exception = child_text(root, "ServiceException")
        raise RuntimeError("Not a WMS capabilities document" +
                           (f": {service_exception}" if service_exception else "."))
    service_title = ""
    for element in root.iter():
        if local_name(element.tag) == "Service":
            service_title = child_text(element, "Title")
            break
    layers = []
    for element in root.iter():
        if local_name(element.tag) != "Layer":
            continue
        name = ""
        title = ""
        for child in element:
            if local_name(child.tag) == "Name" and child.text:
                name = child.text.strip()
            elif local_name(child.tag) == "Title" and child.text:
                title = child.text.strip()
        if name:
            layers.append(WMSLayer(name, title))
    version = root.attrib.get("version", "")
    return WMSCapabilities(endpoint, service_title, version, tuple(layers))


@dataclass(frozen=True, slots=True)
class WMSMapImage:
    """A bounded WMS GetMap response and the WGS84 extent it represents."""
    image_bytes: bytes
    content_type: str
    bbox: tuple[float, float, float, float]
    width: int
    height: int
    layer: str


def pnoa_layer_description(layer_name: str) -> str:
    """Explain what each advertised PNOA WMS layer is intended to display."""
    descriptions = {
        "OI.OrthoimageCoverage": "Ortofotografía PNOA / imagen Sentinel-2 según escala",
        "OI.MosaicElement": "Huellas de mosaicos y metadatos de las imágenes",
        "fondo": "Capa de contexto general; no sustituye a la ortofotografía detallada",
    }
    return descriptions.get(layer_name, "Capa WMS publicada por el servicio PNOA")


def wms_dimensions_for_zoom(base_width: int, base_height: int, zoom_factor: float) -> tuple[int, int]:
    """Return bounded WMS dimensions that add detail as the map is zoomed in."""
    import math

    if (not isinstance(base_width, int) or isinstance(base_width, bool)
            or not isinstance(base_height, int) or isinstance(base_height, bool)
            or base_width < 64 or base_height < 64):
        raise ValueError("Base WMS dimensions must be integers of at least 64 pixels.")
    if not isinstance(zoom_factor, (int, float)) or isinstance(zoom_factor, bool) or not math.isfinite(zoom_factor) or zoom_factor <= 0:
        raise ValueError("zoom_factor must be a finite positive number.")
    factor = max(1.0, min(float(zoom_factor), 8.0))
    scale = min(factor, 4096 / base_width, 4096 / base_height,
                math.sqrt(12_000_000 / (base_width * base_height)))
    width = max(64, min(4096, int(round(base_width * scale))))
    height = max(64, min(4096, int(round(base_height * scale))))
    while width * height > 12_000_000:
        if width >= height:
            width -= 1
        else:
            height -= 1
    return width, height


def fetch_wms_map(
    endpoint: str,
    layer: str,
    bbox: tuple[float, float, float, float],
    *,
    width: int = 1600,
    height: int = 1000,
    timeout: int = 30,
    max_bytes: int = 30 * 1024 * 1024,
) -> WMSMapImage:
    """Fetch one explicitly requested WMS image in WGS84 (CRS:84).

    The function is read-only and intentionally returns an in-memory image;
    callers decide whether and where to cache it. It does not claim that the
    image is an authoritative downloadable source dataset.
    """
    import math

    if not endpoint.startswith("https://") or "?" in endpoint or "#" in endpoint:
        raise ValueError("WMS endpoint must be a clean HTTPS URL.")
    if not isinstance(layer, str) or not layer.strip() or len(layer) > 256:
        raise ValueError("A named WMS layer is required.")
    if not isinstance(bbox, (tuple, list)) or len(bbox) != 4:
        raise ValueError("bbox must contain west, south, east, north.")
    west, south, east, north = bbox
    if any(not isinstance(value, (int, float)) or isinstance(value, bool)
           or not math.isfinite(value) for value in bbox):
        raise ValueError("bbox coordinates must be finite numbers.")
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
        raise ValueError("bbox must be a valid non-wrapping WGS84 extent.")
    if not (64 <= width <= 4096 and 64 <= height <= 4096):
        raise ValueError("WMS image dimensions must be between 64 and 4096 pixels.")
    if width * height > 12_000_000:
        raise ValueError("WMS image request exceeds the 12-megapixel limit.")
    if not 1 <= timeout <= 90:
        raise ValueError("timeout must be between 1 and 90 seconds.")
    if not 1024 <= max_bytes <= 100 * 1024 * 1024:
        raise ValueError("max_bytes must be between 1 KiB and 100 MiB.")

    query = urllib.parse.urlencode({
        "SERVICE": "WMS", "REQUEST": "GetMap", "VERSION": "1.3.0",
        "LAYERS": layer, "STYLES": "", "CRS": "CRS:84",
        "BBOX": ",".join(format(value, ".10g") for value in bbox),
        "WIDTH": str(width), "HEIGHT": str(height), "FORMAT": "image/png",
        "TRANSPARENT": "FALSE",
    })
    request = urllib.request.Request(
        endpoint + "?" + query,
        headers={"User-Agent": "EarthDetail/0.2.0 (read-only geospatial viewer)",
                 "Accept": "image/png"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            content_type = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            payload = response.read(max_bytes + 1)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"WMS GetMap returned HTTP {exc.code}.") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"Could not retrieve WMS map image: {exc}") from exc
    if len(payload) > max_bytes:
        raise RuntimeError(f"WMS map image exceeded the {max_bytes}-byte limit.")
    if content_type != "image/png" or not payload.startswith(b"\x89PNG\r\n\x1a\n"):
        # Service exception XML/HTML must never be treated as an image.
        raise RuntimeError("WMS did not return a valid PNG image.")
    return WMSMapImage(bytes(payload), content_type, tuple(float(v) for v in bbox),
                       width, height, layer)
