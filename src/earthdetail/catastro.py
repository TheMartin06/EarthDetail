"""Read-only inspection of official Spanish Catastro INSPIRE WFS services."""
from __future__ import annotations
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass

WFS_ENDPOINTS = {
    "parcels": "https://ovc.catastro.meh.es/INSPIRE/wfsCP.aspx",
    "addresses": "https://ovc.catastro.meh.es/INSPIRE/wfsAD.aspx",
    "buildings": "https://ovc.catastro.meh.es/INSPIRE/wfsBU.aspx",
}
MAX_CAPABILITIES_BYTES = 5 * 1024 * 1024

@dataclass(frozen=True, slots=True)
class WFSFeatureType:
    name: str
    title: str

@dataclass(frozen=True, slots=True)
class WFSCapabilities:
    theme: str
    endpoint: str
    version: str
    title: str
    feature_types: tuple[WFSFeatureType, ...]
    operations: tuple[str, ...]
    output_formats: tuple[str, ...]

def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]

def inspect_catastro_wfs(theme: str, *, timeout: int = 25) -> WFSCapabilities:
    """Fetch bounded GetCapabilities metadata; this does not download cadastral data."""
    if theme not in WFS_ENDPOINTS:
        raise ValueError(f"Unknown Catastro INSPIRE theme: {theme}")
    if not 1 <= timeout <= 90:
        raise ValueError("timeout must be between 1 and 90 seconds.")
    endpoint = WFS_ENDPOINTS[theme]
    query = urllib.parse.urlencode({"service": "WFS", "version": "2.0.0", "request": "GetCapabilities"})
    request = urllib.request.Request(endpoint + "?" + query, headers={
        "User-Agent": "EarthDetail/0.4 (read-only geospatial source discovery)",
        "Accept": "application/xml,text/xml",
    })
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = response.read(MAX_CAPABILITIES_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Catastro WFS returned HTTP {exc.code}.") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"Could not reach Catastro WFS: {exc}") from exc
    if len(payload) > MAX_CAPABILITIES_BYTES:
        raise RuntimeError("Catastro WFS capabilities exceeded the 5 MiB safety limit.")
    # Decode UTF-8 before scanning so UTF-16/UTF-32 payloads cannot hide DTD declarations.
    try:
        xml_text = payload.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise RuntimeError("Catastro WFS capabilities XML must use UTF-8 encoding.") from exc
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", xml_text, flags=re.IGNORECASE):
        raise RuntimeError("Catastro WFS capabilities contain a prohibited DTD/entity declaration.")
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise RuntimeError("Catastro WFS returned invalid XML capabilities.") from exc
    if _local_name(root.tag) not in {"WFS_Capabilities", "Capabilities"}:
        message = next((e.text.strip() for e in root.iter()
            if _local_name(e.tag) in {"ExceptionText", "ServiceException"} and e.text and e.text.strip()), "")
        raise RuntimeError("Not a WFS capabilities document" + (f": {message}" if message else "."))
    title = ""
    for element in root.iter():
        if _local_name(element.tag) == "ServiceIdentification":
            title = next((c.text.strip() for c in element if _local_name(c.tag) == "Title" and c.text), "")
            break
    feature_types = []
    for element in root.iter():
        if _local_name(element.tag) != "FeatureType":
            continue
        values = {_local_name(c.tag): c.text.strip() for c in element
                  if c.text and _local_name(c.tag) in {"Name", "Title"}}
        if values.get("Name"):
            feature_types.append(WFSFeatureType(values["Name"], values.get("Title", "")))
    operations = tuple(dict.fromkeys(e.attrib["name"] for e in root.iter()
        if _local_name(e.tag) == "Operation" and e.attrib.get("name")))
    formats = []
    for element in root.iter():
        if _local_name(element.tag) in {"Value", "Format"} and element.text:
            value = element.text.strip()
            if value and any(token in value.casefold() for token in ("gml", "json", "geojson")):
                formats.append(value)
    return WFSCapabilities(theme, endpoint, root.attrib.get("version", ""), title,
        tuple(feature_types), operations, tuple(dict.fromkeys(formats)))
