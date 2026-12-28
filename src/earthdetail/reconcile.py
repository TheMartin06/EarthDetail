"""Conservative cross-source feature grouping.

Only explicit, configured identifier properties are considered. Geometry
similarity and coincidental equal values are deliberately not treated as proof
that two records describe the same real-world object.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


@dataclass(frozen=True, slots=True)
class SourceFeature:
    source_name: str
    source_path: str
    feature_id: str
    identifier_namespace: str
    identifier_value: str
    geometry_type: str
    properties: dict[str, Any]
    manifest: dict[str, Any] | None


@dataclass(frozen=True, slots=True)
class ReconciledGroup:
    identifier_namespace: str
    identifier_value: str
    members: tuple[SourceFeature, ...]

    @property
    def source_count(self) -> int:
        return len({member.source_name for member in self.members})


def read_identifier_features(
    source: str | Path,
    *,
    source_name: str,
    identifier_property: str,
    identifier_namespace: str,
    limit: int = 10000,
) -> tuple[SourceFeature, ...]:
    path = Path(source)
    if not path.is_file():
        raise FileNotFoundError(path)
    if not source_name.strip() or not identifier_property.strip() or not identifier_namespace.strip():
        raise ValueError("Source name, identifier property and namespace are required")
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
            value = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(value, dict):
                manifest = value
                break

    result = []
    for index, feature in enumerate(raw_features):
        if not isinstance(feature, dict) or feature.get("type") != "Feature":
            continue
        props = feature.get("properties") or {}
        if not isinstance(props, dict):
            continue
        identifier = props.get(identifier_property)
        if identifier is None or isinstance(identifier, (dict, list, bool)):
            continue
        normalized = str(identifier).strip()
        if not normalized:
            continue
        geometry = feature.get("geometry")
        geometry_type = geometry.get("type", "Unknown") if isinstance(geometry, dict) else "No geometry"
        raw_id = feature.get("id")
        feature_id = str(raw_id) if raw_id is not None else f"feature-{index + 1}"
        result.append(SourceFeature(
            source_name=source_name,
            source_path=str(path.resolve()),
            feature_id=feature_id,
            identifier_namespace=identifier_namespace,
            identifier_value=normalized,
            geometry_type=str(geometry_type),
            properties=props,
            manifest=manifest,
        ))
    return tuple(result)


def reconcile_by_identifier(
    sources: Iterable[Iterable[SourceFeature]],
) -> tuple[ReconciledGroup, ...]:
    """Group records only when namespace and explicit ID are equal across sources."""
    grouped: dict[tuple[str, str], list[SourceFeature]] = {}
    for source_features in sources:
        for feature in source_features:
            key = (feature.identifier_namespace, feature.identifier_value)
            grouped.setdefault(key, []).append(feature)

    results = []
    for (namespace, value), members in sorted(grouped.items()):
        source_names = {member.source_name for member in members}
        if len(source_names) < 2:
            continue
        results.append(ReconciledGroup(namespace, value, tuple(members)))
    return tuple(results)
