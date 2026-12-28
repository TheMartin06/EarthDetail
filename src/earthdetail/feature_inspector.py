"""Read-only per-feature attribute inspection for GeoJSON map sources."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class FeatureDetails:
    index: int
    feature_id: str
    geometry_type: str
    properties: dict[str, Any]
    source_path: str
    source_manifest: dict[str, Any] | None


def inspect_geojson_features(source: str | Path, *, limit: int = 10000) -> tuple[FeatureDetails, ...]:
    """Read feature IDs, geometry types, properties and adjacent provenance manifest.

    This is inspection only. It never rewrites the source. A sidecar manifest is
    optional and is never fabricated when absent.
    """
    path = Path(source)
    if not path.is_file():
        raise FileNotFoundError(path)
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100000:
        raise ValueError("limit must be an integer between 1 and 100000")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or payload.get("type") != "FeatureCollection":
        raise ValueError("Source must be a GeoJSON FeatureCollection")
    raw_features = payload.get("features")
    if not isinstance(raw_features, list):
        raise ValueError("GeoJSON FeatureCollection features must be a list")
    if len(raw_features) > limit:
        raise ValueError(f"Feature count {len(raw_features)} exceeds inspection limit {limit}")

    manifest = None
    for manifest_path in (
        path.with_name(path.stem + ".manifest.json"),
        path.with_suffix(path.suffix + ".manifest.json"),
    ):
        if manifest_path.is_file():
            loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                manifest = loaded
                break

    results = []
    for index, feature in enumerate(raw_features):
        if not isinstance(feature, dict) or feature.get("type") != "Feature":
            continue
        properties = feature.get("properties") or {}
        if not isinstance(properties, dict):
            properties = {"_invalid_properties": str(properties)}
        geometry = feature.get("geometry")
        geometry_type = geometry.get("type", "Unknown") if isinstance(geometry, dict) else "No geometry"
        raw_id = feature.get("id")
        feature_id = str(raw_id) if raw_id is not None else f"feature-{index + 1}"
        results.append(FeatureDetails(
            index=index,
            feature_id=feature_id,
            geometry_type=str(geometry_type),
            properties=properties,
            source_path=str(path.resolve()),
            source_manifest=manifest,
        ))
    return tuple(results)
