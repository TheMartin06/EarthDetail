"""Feature inventory helpers for source comparison and review workflows."""
from __future__ import annotations

from typing import Any

from earthdetail.geojson import validate_geojson


def build_feature_inventory(left: dict[str, Any], right: dict[str, Any]) -> tuple[dict[str, Any], ...]:
    """Return validated individual features from A and B with stable display IDs."""
    inventory: list[dict[str, Any]] = []
    for side, payload in (("A", left), ("B", right)):
        if not isinstance(payload, dict) or payload.get("type") != "FeatureCollection":
            raise ValueError(f"Source {side} must be a GeoJSON FeatureCollection")
        findings = validate_geojson(payload)
        if findings:
            first = findings[0]
            raise ValueError(
                f"Source {side} failed validation ({first.code}): {first.message}"
            )
        features = payload.get("features")
        if not isinstance(features, list):
            raise ValueError(f"Source {side} features must be an array")
        for index, feature in enumerate(features):
            if not isinstance(feature, dict) or feature.get("type") != "Feature":
                raise ValueError(f"Source {side} feature {index} is not a GeoJSON Feature")
            feature_id = feature.get("id")
            if feature_id is None:
                feature_id = f"{side}-{index + 1}"
            geometry = feature.get("geometry") or {}
            inventory.append({
                "side": side,
                "feature_id": str(feature_id),
                "geometry_type": geometry.get("type", "Unknown"),
                "properties": feature.get("properties") or {},
                "feature": feature,
            })
    return tuple(inventory)
