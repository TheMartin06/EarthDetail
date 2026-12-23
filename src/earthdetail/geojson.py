"""GeoJSON loading and conservative validation without modifying input files."""

from __future__ import annotations

import json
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


def validate_geojson(payload: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    for index, feature in enumerate(features(payload)):
        if not isinstance(feature, dict):
            findings.append(Finding("feature.invalid", "error", "Entry is not a GeoJSON Feature", str(index)))
            continue
        feature_id = str(feature.get("id", index))
        if feature.get("type") != "Feature":
            findings.append(Finding("feature.invalid", "error", "Entry is not a GeoJSON Feature", feature_id))
            continue
        geometry = feature.get("geometry")
        if not isinstance(geometry, dict):
            findings.append(Finding("geometry.missing", "error", "Feature has no geometry", feature_id))
            continue
        if geometry.get("type") not in SUPPORTED_GEOMETRIES:
            findings.append(Finding("geometry.unsupported", "error", "Unsupported or missing geometry type", feature_id))
        if not isinstance(feature.get("properties", {}), dict):
            findings.append(Finding("properties.invalid", "error", "Feature properties must be an object", feature_id))
    return findings
