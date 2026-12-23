"""Read-only WMS capabilities inspection for official PNOA services."""
from __future__ import annotations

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
    url = endpoint + ("&" if "?" in endpoint else "?") + query
    request = urllib.request.Request(
        url, headers={"User-Agent": "EarthDetail/0.1.0 (read-only geospatial QA)",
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
        root = ET.fromstring(payload)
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
