"""GeoJSON loading and conservative RFC 7946 structural validation."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from earthdetail.models import Finding

SUPPORTED_GEOMETRIES = {
    "Point", "MultiPoint", "LineString", "MultiLineString",
    "Polygon", "MultiPolygon", "GeometryCollection",
}


def load_geojson(path: str | Path) -> dict[str, Any]:
    source = Path(path)
    with source.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict) or payload.get("type") not in {"FeatureCollection", "Feature"}:
        raise ValueError("Expected a GeoJSON FeatureCollection or Feature")
    return payload


def features(payload: dict[str, Any]) -> list[dict[str, Any]]:
    if payload.get("type") == "Feature":
        return [payload]
    raw = payload.get("features")
    if not isinstance(raw, list):
        raise ValueError("FeatureCollection.features must be a list")
    return raw


def _position(value: Any) -> bool:
    """A valid RFC 7946 position: finite longitude/latitude and optional numeric altitude."""
    return (
        isinstance(value, list)
        and len(value) >= 2
        and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in value)
        and -180 <= value[0] <= 180
        and -90 <= value[1] <= 90
    )


def _positions(value: Any, depth: int) -> bool:
    if depth == 0:
        return _position(value)
    return isinstance(value, list) and len(value) > 0 and all(_positions(item, depth - 1) for item in value)


def _geometry_problem(geometry: dict[str, Any]) -> str | None:
    kind = geometry.get("type")
    if kind == "GeometryCollection":
        children = geometry.get("geometries")
        if not isinstance(children, list):
            return "GeometryCollection.geometries must be a list"
        for child in children:
            if not isinstance(child, dict):
                return "GeometryCollection contains a non-geometry entry"
            problem = _geometry_problem(child)
            if problem:
                return problem
        return None

    if kind not in SUPPORTED_GEOMETRIES:
        return "Unsupported or missing geometry type"
    coordinates = geometry.get("coordinates")
    depths = {
        "Point": 0, "MultiPoint": 1, "LineString": 1,
        "MultiLineString": 2, "Polygon": 2, "MultiPolygon": 3,
    }
    if kind == "Point":
        return None if _position(coordinates) else "Point coordinates must be a valid longitude/latitude position"
    if not _positions(coordinates, depths[kind]):
        return f"{kind} coordinates have an invalid or empty coordinate structure"

    if kind == "LineString" and len(coordinates) < 2:
        return "LineString must contain at least two positions"
    if kind == "MultiLineString" and any(len(line) < 2 for line in coordinates):
        return "Every MultiLineString member must contain at least two positions"
    if kind == "Polygon":
        if any(len(ring) < 4 for ring in coordinates):
            return "Every Polygon ring must contain at least four positions"
        if any(ring[0] != ring[-1] for ring in coordinates):
            return "Polygon rings must be closed (first position equals last position)"
    if kind == "MultiPolygon":
        for polygon in coordinates:
            if any(len(ring) < 4 for ring in polygon):
                return "Every MultiPolygon ring must contain at least four positions"
            if any(ring[0] != ring[-1] for ring in polygon):
                return "MultiPolygon rings must be closed (first position equals last position)"
    return None


def validate_geojson(payload: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    if payload.get("type") == "FeatureCollection" and not isinstance(payload.get("features"), list):
        return [Finding("collection.invalid", "error", "FeatureCollection.features must be a list")]
    for index, feature in enumerate(features(payload)):
        if not isinstance(feature, dict):
            findings.append(Finding("feature.invalid", "error", "Entry is not a GeoJSON Feature", str(index)))
            continue
        feature_id = str(feature.get("id", index))
        if feature.get("type") != "Feature":
            findings.append(Finding("feature.invalid", "error", "Entry is not a GeoJSON Feature", feature_id))
            continue
        if "geometry" not in feature:
            findings.append(
                Finding("geometry.missing", "error", "Feature has no geometry member", feature_id)
            )
        else:
            geometry = feature["geometry"]
            if geometry is None:
                findings.append(
                    Finding(
                        "geometry.null",
                        "warning",
                        "Feature geometry is null; it has no spatial location",
                        feature_id,
                    )
                )
            elif not isinstance(geometry, dict):
                findings.append(
                    Finding("geometry.invalid", "error", "Feature geometry must be an object or null", feature_id)
                )
            else:
                problem = _geometry_problem(geometry)
                if problem:
                    findings.append(Finding("geometry.invalid", "error", problem, feature_id))
        if "properties" not in feature:
            findings.append(
                Finding("properties.missing", "error", "Feature has no properties member", feature_id)
            )
        else:
            properties = feature["properties"]
            if properties is not None and not isinstance(properties, dict):
                findings.append(
                    Finding(
                        "properties.invalid",
                        "error",
                        "Feature properties must be an object or null",
                        feature_id,
                    )
                )
    return findings
