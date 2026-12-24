"""Read-only inventory of local geospatial datasets for a project zone."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SUPPORTED_SUFFIXES = {".geojson", ".json", ".gml", ".parquet", ".gpkg", ".tif", ".tiff", ".las", ".laz"}


@dataclass(frozen=True, slots=True)
class InventoryItem:
    path: str
    filename: str
    format: str
    size_bytes: int
    sha256: str
    modified_at: str
    feature_count: int | None
    geometry_types: dict[str, int]
    provider: str | None
    product: str | None
    licence: str | None
    attribution: str | None
    acquired_at: str | None
    zone_id: str | None
    manifest_path: str | None
    manifest_verified: bool | None
    status: str
    notes: tuple[str, ...]


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _manifest_for(path: Path) -> tuple[Path | None, dict[str, Any] | None]:
    candidates = (path.with_suffix(path.suffix + ".manifest.json"),
                  path.with_suffix(".manifest.json"),
                  path.parent / f"{path.stem}.manifest.json")
    for candidate in candidates:
        if candidate.is_file():
            payload = json.loads(candidate.read_text(encoding="utf-8"))
            if not isinstance(payload, dict):
                raise ValueError(f"Manifest must contain a JSON object: {candidate}")
            return candidate, payload
    return None, None


def _geojson_summary(path: Path) -> tuple[int | None, dict[str, int]]:
    if path.suffix.casefold() not in {".geojson", ".json"}:
        return None, {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, {}
    if not isinstance(payload, dict) or payload.get("type") != "FeatureCollection":
        return None, {}
    features = payload.get("features")
    if not isinstance(features, list):
        return None, {}
    counts: Counter[str] = Counter()
    for feature in features:
        geometry = feature.get("geometry") if isinstance(feature, dict) else None
        kind = geometry.get("type", "Unknown") if isinstance(geometry, dict) else "No geometry"
        counts[str(kind)] += 1
    return len(features), dict(sorted(counts.items()))


def build_zone_inventory(zone_id: str, data_dir: str | Path, *,
                         include_unassigned: bool = True,
                         max_files: int = 5000) -> dict[str, Any]:
    """Inventory local files; never claim coverage from file presence alone."""
    if not isinstance(zone_id, str) or not zone_id.strip():
        raise ValueError("zone_id must be a non-empty string")
    root = Path(data_dir)
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Data directory does not exist: {root}")
    if isinstance(max_files, bool) or not isinstance(max_files, int) or not 1 <= max_files <= 50000:
        raise ValueError("max_files must be between 1 and 50000")
    paths = sorted((p for p in root.rglob("*") if p.is_file()
                    and p.suffix.casefold() in SUPPORTED_SUFFIXES
                    and not p.name.casefold().endswith(".manifest.json")),
                   key=lambda p: str(p).casefold())
    if len(paths) > max_files:
        raise ValueError(f"Dataset file count {len(paths)} exceeds inventory limit {max_files}")
    items: list[InventoryItem] = []
    skipped: list[dict[str, str]] = []
    for path in paths:
        try:
            manifest_path, manifest = _manifest_for(path)
            declared_zone = manifest.get("zone_id") if manifest else None
            if declared_zone and declared_zone != zone_id:
                continue
            if not declared_zone and not include_unassigned:
                continue
            feature_count, geometry_types = _geojson_summary(path)
            stat = path.stat()
            digest = _hash_file(path)
            notes: list[str] = []
            if not manifest:
                notes.append("No provenance manifest found.")
            if not declared_zone:
                notes.append("Zone assignment is unverified; this file is not confirmed to cover the selected zone.")
            if manifest and manifest.get("sha256"):
                manifest_verified = str(manifest["sha256"]).casefold() == digest.casefold()
                if not manifest_verified:
                    notes.append("Manifest SHA-256 does not match the current file.")
            else:
                manifest_verified = None
                if manifest:
                    notes.append("Manifest has no SHA-256 checksum.")
            items.append(InventoryItem(
                path=str(path.resolve()), filename=path.name, format=path.suffix.lstrip(".").casefold(),
                size_bytes=stat.st_size, sha256=digest,
                modified_at=datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
                feature_count=feature_count, geometry_types=geometry_types,
                provider=str(manifest.get("provider")) if manifest and manifest.get("provider") else None,
                product=str(manifest.get("product")) if manifest and manifest.get("product") else None,
                licence=str(manifest.get("licence")) if manifest and manifest.get("licence") else None,
                attribution=str(manifest.get("attribution")) if manifest and manifest.get("attribution") else None,
                acquired_at=(str(manifest.get("acquired_on") or manifest.get("acquired_at")) if manifest and (manifest.get("acquired_on") or manifest.get("acquired_at")) else None),
                zone_id=str(declared_zone) if declared_zone else None,
                manifest_path=str(manifest_path.resolve()) if manifest_path else None,
                manifest_verified=manifest_verified,
                status="manifest_verified" if manifest_verified else ("manifest_unverified" if manifest else "unassigned"),
                notes=tuple(notes)))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            skipped.append({"path": str(path), "reason": str(exc)})
    formats = Counter(item.format for item in items)
    providers = Counter(item.provider or "Sin identificar" for item in items)
    return {
        "schema_version": 1, "generated_at": datetime.now(timezone.utc).isoformat(),
        "zone_id": zone_id, "data_directory": str(root.resolve()),
        "inventory_scope": "local_files_only", "coverage_claim": False,
        "summary": {
            "files": len(items), "total_bytes": sum(item.size_bytes for item in items),
            "geojson_features": sum(item.feature_count or 0 for item in items),
            "manifest_verified": sum(item.manifest_verified is True for item in items),
            "manifest_unverified": sum(item.manifest_verified is False for item in items),
            "unassigned": sum(item.zone_id is None for item in items),
            "formats": dict(sorted(formats.items())), "providers": dict(sorted(providers.items()))},
        "items": [asdict(item) for item in items], "skipped": skipped,
        "limitations": [
            "This is a local file inventory, not a coverage or completeness assessment.",
            "Files without a matching manifest zone_id are marked unassigned.",
            "SHA-256 verifies file integrity against a manifest only; it does not prove licence or source authenticity.",
            "Non-GeoJSON formats are inventoried but not feature-counted by this module."]}
