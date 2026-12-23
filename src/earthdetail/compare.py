"""Conservative, read-only comparison of two WGS84 GeoJSON FeatureCollections.

The first comparator intentionally uses exact geometry and bounding-box overlap only.
It never claims semantic equivalence or positional accuracy.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from typing import Any

from earthdetail.geojson import validate_geojson


@dataclass(frozen=True, slots=True)
class ComparisonMatch:
    left_id: str
    right_id: str
    match_type: str
    overlap_ratio: float
    envelope_distance_m: float | None = None


@dataclass(frozen=True, slots=True)
class ComparisonResult:
    left_count: int
    right_count: int
    exact_matches: tuple[ComparisonMatch, ...]
    possible_matches: tuple[ComparisonMatch, ...]
    left_only: tuple[str, ...]
    right_only: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "left_count": self.left_count,
            "right_count": self.right_count,
            "exact_matches": [asdict(item) for item in self.exact_matches],
            "possible_matches": [asdict(item) for item in self.possible_matches],
            "left_only": list(self.left_only),
            "right_only": list(self.right_only),
            "limitations": [
                "Comparison uses geometry fingerprints and bounding boxes only.",
                "Possible matches require human review; they are not confirmed duplicates.",
                "Zero-area line/point envelopes use approximate envelope separation, not line or point geometry distance.",
                "No CRS transformation, topology repair or semantic equivalence is inferred.",
                "A feature listed as only-in-one-source may exist under a different geometry or representation.",
            ],
        }


def _feature_id(feature: dict[str, Any], index: int, side: str) -> str:
    value = feature.get("id")
    if value is not None:
        return str(value)
    raw = json.dumps(feature, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return f"{side}-{index}-{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:10]}"


def _category(properties: dict[str, Any]) -> str:
    for key in ("building", "highway", "waterway", "natural", "landuse", "leisure", "amenity"):
        value = properties.get(key)
        if value not in (None, "", "no"):
            return f"{key}:{value}"
    return "unclassified"


def _positions(value: Any):
    if not isinstance(value, list):
        return
    if len(value) >= 2 and all(isinstance(item, (int, float)) and not isinstance(item, bool) for item in value[:2]):
        yield float(value[0]), float(value[1])
        return
    for child in value:
        yield from _positions(child)


def _bounds(feature: dict[str, Any]):
    geometry = feature.get("geometry")
    if not isinstance(geometry, dict):
        return None
    if geometry.get("type") == "GeometryCollection":
        points = []
        for child in geometry.get("geometries", []):
            if isinstance(child, dict):
                points.extend(_positions(child.get("coordinates")))
    else:
        points = list(_positions(geometry.get("coordinates")))
    if not points:
        return None
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    return min(xs), min(ys), max(xs), max(ys)


def _overlap_ratio(a, b) -> float:
    aw, ah = a[2] - a[0], a[3] - a[1]
    bw, bh = b[2] - b[0], b[3] - b[1]
    # Degenerate envelopes (points/lines) are not fuzzily matched.
    area_a, area_b = aw * ah, bw * bh
    if area_a <= 0 or area_b <= 0:
        return 0.0
    width = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    height = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    intersection = width * height
    return intersection / min(area_a, area_b) if intersection else 0.0


def _bbox_distance_m(a, b) -> float:
    """Approximate minimum envelope separation in metres near the feature latitude."""
    lat = (a[1] + a[3] + b[1] + b[3]) / 4.0
    metres_lat = 111_320.0
    metres_lon = metres_lat * max(0.01, abs(__import__("math").cos(__import__("math").radians(lat))))
    dx = max(0.0, a[0] - b[2], b[0] - a[2]) * metres_lon
    dy = max(0.0, a[1] - b[3], b[1] - a[3]) * metres_lat
    return (dx * dx + dy * dy) ** 0.5


def _fingerprint(feature: dict[str, Any]) -> str:
    geometry = feature.get("geometry")
    canonical = json.dumps(geometry, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def compare_geojson(
    left: dict[str, Any], right: dict[str, Any], threshold: float = 0.5,
    max_distance_m: float = 12.0,
) -> ComparisonResult:
    if not 0 < threshold <= 1:
        raise ValueError("threshold must be greater than 0 and at most 1")
    if not 0 <= max_distance_m <= 1000:
        raise ValueError("max_distance_m must be between 0 and 1000 metres")
    for label, payload in (("left", left), ("right", right)):
        if not isinstance(payload, dict) or payload.get("type") != "FeatureCollection":
            raise ValueError(f"{label} input must be a GeoJSON FeatureCollection")
        findings = validate_geojson(payload)
        if findings:
            first = findings[0]
            raise ValueError(f"{label} GeoJSON failed validation ({first.code}): {first.message}")

    left_items = [
        {"id": _feature_id(item, i, "left"), "feature": item,
         "category": _category(item.get("properties") or {}), "bounds": _bounds(item),
         "fingerprint": _fingerprint(item)}
        for i, item in enumerate(left["features"])
    ]
    right_items = [
        {"id": _feature_id(item, i, "right"), "feature": item,
         "category": _category(item.get("properties") or {}), "bounds": _bounds(item),
         "fingerprint": _fingerprint(item)}
        for i, item in enumerate(right["features"])
    ]
    used_left, used_right = set(), set()
    exact = []
    by_fingerprint: dict[str, list[int]] = {}
    for j, item in enumerate(right_items):
        by_fingerprint.setdefault(item["fingerprint"], []).append(j)
    for i, item in enumerate(left_items):
        if item["bounds"] is None:
            continue
        candidates = by_fingerprint.get(item["fingerprint"], [])
        match = next((j for j in candidates if j not in used_right and
                      right_items[j]["category"] == item["category"]), None)
        if match is not None:
            used_left.add(i); used_right.add(match)
            exact.append(ComparisonMatch(item["id"], right_items[match]["id"], "exact_geometry", 1.0))

    possible_candidates = []
    for i, a in enumerate(left_items):
        if i in used_left or a["bounds"] is None:
            continue
        for j, b in enumerate(right_items):
            if j in used_right or b["bounds"] is None or a["category"] != b["category"]:
                continue
            ratio = _overlap_ratio(a["bounds"], b["bounds"])
            distance = _bbox_distance_m(a["bounds"], b["bounds"])
            if ratio >= threshold or (
                (a["bounds"][2] == a["bounds"][0] or a["bounds"][3] == a["bounds"][1]
                 or b["bounds"][2] == b["bounds"][0] or b["bounds"][3] == b["bounds"][1])
                and distance <= max_distance_m
            ):
                possible_candidates.append((max(ratio, 0.0), distance, i, j))
    possible = []
    for ratio, distance, i, j in sorted(possible_candidates, key=lambda item: (-item[0], item[1])):
        if i in used_left or j in used_right:
            continue
        used_left.add(i); used_right.add(j)
        possible.append(ComparisonMatch(
            left_items[i]["id"], right_items[j]["id"], "spatial_candidate", round(ratio, 6), round(distance, 2)
        ))

    return ComparisonResult(
        len(left_items), len(right_items), tuple(exact), tuple(possible),
        tuple(item["id"] for i, item in enumerate(left_items) if i not in used_left),
        tuple(item["id"] for j, item in enumerate(right_items) if j not in used_right),
    )
