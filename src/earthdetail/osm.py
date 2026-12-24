"""Small, bounded, read-only OpenStreetMap discovery via Overpass."""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any

DEFAULT_ENDPOINT = "https://overpass-api.de/api/interpreter"
MAX_BBOX_AREA_DEGREES = 0.05
MAX_RESPONSE_BYTES = 20 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class OSMDiscovery:
    endpoint: str
    osm_base_timestamp: str | None
    element_count: int
    node_count: int
    way_count: int
    relation_count: int
    buildings: int
    roads: int
    paths: int
    water_features: int
    raw: dict[str, Any]


def build_query(bounds: tuple[float, float, float, float]) -> str:
    west, south, east, north = bounds
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
        raise ValueError("Invalid WGS84 bounds: expected west,south,east,north.")
    if (east - west) * (north - south) > MAX_BBOX_AREA_DEGREES:
        raise ValueError(
            f"Area too large for interactive discovery (limit {MAX_BBOX_AREA_DEGREES} square degrees)."
        )
    bbox = f"{south},{west},{north},{east}"
    return (
        "[out:json][timeout:25];"
        "("
        f"nwr[building]({bbox});"
        f"way[highway]({bbox});"
        f"nwr[waterway]({bbox});"
        f"nwr[natural=water]({bbox});"
        ");out body geom;"
    )


def discover_osm(
    bounds: tuple[float, float, float, float],
    *,
    endpoint: str = DEFAULT_ENDPOINT,
    timeout: int = 45,
) -> OSMDiscovery:
    """Fetch a small bbox feature sample. Never edits OSM or writes files."""
    if not endpoint.startswith("https://") or "?" in endpoint or "#" in endpoint:
        raise ValueError("Overpass endpoint must be a clean HTTPS URL.")
    if not 1 <= timeout <= 120:
        raise ValueError("timeout must be between 1 and 120 seconds.")
    query = build_query(bounds)
    request = urllib.request.Request(
        endpoint,
        data=urllib.parse.urlencode({"data": query}).encode("utf-8"),
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "EarthDetail/0.1.0 (read-only geospatial QA)",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Overpass returned HTTP {exc.code}; retry later, do not loop.") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"Could not reach Overpass: {exc}") from exc
    if len(payload) > MAX_RESPONSE_BYTES:
        raise RuntimeError("Overpass response exceeded the 20 MiB safety limit.")
    try:
        data = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("Overpass returned invalid JSON.") from exc
    if not isinstance(data, dict) or not isinstance(data.get("elements"), list):
        raise RuntimeError("Overpass response has no elements array.")
    elements = data["elements"]
    if any(not isinstance(item, dict) for item in elements):
        raise RuntimeError("Overpass elements array contains an invalid entry.")
    osm3s = data.get("osm3s")
    timestamp = osm3s.get("timestamp_osm_base") if isinstance(osm3s, dict) else None
    tags = [item.get("tags", {}) for item in elements]
    if any(not isinstance(item, dict) for item in tags):
        raise RuntimeError("Overpass returned invalid element tags.")

    def count(predicate):
        return sum(1 for item in tags if predicate(item))

    return OSMDiscovery(
        endpoint=endpoint,
        osm_base_timestamp=timestamp,
        element_count=len(elements),
        node_count=sum(1 for item in elements if item.get("type") == "node"),
        way_count=sum(1 for item in elements if item.get("type") == "way"),
        relation_count=sum(1 for item in elements if item.get("type") == "relation"),
        buildings=count(lambda t: "building" in t and t["building"] not in ("no", "false")),
        roads=count(
            lambda t: "highway" in t
            and t["highway"] not in ("footway", "path", "track", "cycleway", "steps")
        ),
        paths=count(lambda t: t.get("highway") in ("footway", "path", "track", "cycleway", "steps")),
        water_features=count(lambda t: "waterway" in t or t.get("natural") == "water"),
        raw=data,
    )



def format_osm_error(error: object) -> str:
    """Return a concise Spanish explanation for common Overpass failures."""
    message = str(error)
    if "HTTP 502" in message or "HTTP 503" in message or "HTTP 504" in message:
        return (
            f"Consulta no disponible: Overpass ha respondido {message.split(';', 1)[0]}. "
            "El servidor público está temporalmente saturado o no disponible. "
            "No se ha guardado ningún dato. Espera unos minutos antes de volver a intentarlo; "
            "no pulses repetidamente."
        )
    if "HTTP 429" in message:
        return (
            "Overpass ha limitado temporalmente las consultas (HTTP 429). "
            "Espera antes de volver a intentarlo."
        )
    if "Could not reach Overpass" in message:
        return (
            "No se ha podido conectar con Overpass. Comprueba tu conexión a Internet "
            "y vuelve a intentarlo más tarde."
        )
    if "invalid JSON" in message:
        return "Overpass ha devuelto una respuesta que no se puede interpretar. Inténtalo más tarde."
    return f"No se ha podido consultar OpenStreetMap: {message}"
