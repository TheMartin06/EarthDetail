"""Persistence helpers for explicitly saved OSM discovery snapshots."""
from __future__ import annotations

import re
from datetime import date, datetime, timezone
import json
import os
import tempfile
from pathlib import Path

from earthdetail.manifest import DatasetManifest, sha256_file, write_manifest
from earthdetail.osm import OSMDiscovery


def save_osm_snapshot(
    discovery: OSMDiscovery,
    destination_dir: str | Path,
    *,
    zone_id: str,
    bounds: tuple[float, float, float, float],
) -> tuple[Path, Path]:
    """Save raw Overpass JSON and a provenance manifest; never edits source data."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", zone_id):
        raise ValueError("zone_id must contain only letters, numbers, dot, underscore or hyphen.")
    if len(bounds) != 4:
        raise ValueError("bounds must contain west, south, east, north.")
    folder = Path(destination_dir)
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    source = folder / f"osm-{zone_id}-{stamp}.json"
    manifest_path = folder / f"osm-{zone_id}-{stamp}.manifest.json"
    payload = discovery.raw
    import json
    source.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n",
                      encoding="utf-8")
    manifest = DatasetManifest(
        dataset_id=f"osm-{zone_id}-{stamp}",
        provider="OpenStreetMap contributors",
        product="Overpass API read-only zone snapshot",
        source_url=discovery.endpoint,
        licence="ODbL 1.0",
        attribution="© OpenStreetMap contributors",
        acquired_on=date.today(),
        source_crs="EPSG:4326",
        coverage="WGS84 bbox west,south,east,north: " + ",".join(str(v) for v in bounds),
        sha256=sha256_file(source),
        processing=("Fetched read-only from Overpass API", "Stored raw response unchanged as JSON"),
    )
    write_manifest(manifest, manifest_path)
    return source, manifest_path
