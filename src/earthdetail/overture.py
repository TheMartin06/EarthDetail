"""Selective, provenance-preserving acquisition from Overture Maps.

Uses the official overturemaps Python client and its STAC index. Only bounded
areas are accepted; the complete global dataset is never requested.
"""
from __future__ import annotations

import json
import math
import os
import shutil
import tempfile
import warnings
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.request import Request, urlopen

from earthdetail.area import BoundingBox
from earthdetail.manifest import DatasetManifest, sha256_file, write_manifest

STAC_CATALOG_URL = "https://stac.overturemaps.org/catalog.json"
STAC_MAX_BYTES = 2 * 1024 * 1024
STAC_TIMEOUT_SECONDS = 20
MAX_BBOX_WIDTH_DEGREES = 2.0
MAX_BBOX_HEIGHT_DEGREES = 2.0
MAX_BBOX_AREA_M2 = 100_000_000  # 100 km²; keep local extracts operationally bounded.
SUPPORTED_TYPES = frozenset({
    "address", "building", "building_part", "connector", "division",
    "division_area", "division_boundary", "infrastructure", "land",
    "land_cover", "land_use", "place", "segment", "water",
})


@dataclass(frozen=True, slots=True)
class OvertureRelease:
    release_id: str
    catalog_url: str = STAC_CATALOG_URL


@dataclass(frozen=True, slots=True)
class OvertureAcquisition:
    data_path: Path
    manifest_path: Path
    release_id: str
    feature_type: str
    sha256: str
    size_bytes: int


def _bbox_area_m2(bounds: BoundingBox) -> float:
    """Approximate WGS84 bbox area on a mean-radius sphere."""
    earth_radius_m = 6_371_008.8
    longitude_span = math.radians(bounds.east - bounds.west)
    latitude_span = math.sin(math.radians(bounds.north)) - math.sin(math.radians(bounds.south))
    return earth_radius_m ** 2 * longitude_span * latitude_span


def discover_latest_release(*, timeout: int = STAC_TIMEOUT_SECONDS) -> OvertureRelease:
    """Read the authoritative Overture STAC root and return its latest release."""
    request = Request(
        STAC_CATALOG_URL,
        headers={"Accept": "application/json", "User-Agent": "EarthDetail/0.4"},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = response.read(STAC_MAX_BYTES + 1)
    except OSError as exc:
        raise RuntimeError(f"Could not access Overture STAC catalogue: {exc}") from exc
    if len(payload) > STAC_MAX_BYTES:
        raise RuntimeError("Overture STAC catalogue exceeded the 2 MiB safety limit.")
    try:
        catalog = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("Overture STAC catalogue returned invalid JSON.") from exc
    release_id = catalog.get("latest") if isinstance(catalog, dict) else None
    if not isinstance(release_id, str) or not release_id.strip():
        raise RuntimeError("Overture STAC catalogue does not declare a latest release.")
    if len(release_id) > 40 or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-" for c in release_id):
        raise RuntimeError("Overture STAC latest release identifier is invalid.")
    return OvertureRelease(release_id=release_id)


def download_overture(
    feature_type: str,
    bounds: BoundingBox,
    destination: str | Path,
    *,
    zone_id: str,
    release: OvertureRelease | None = None,
) -> OvertureAcquisition:
    """Acquire one Overture feature type for a bounded AOI as GeoParquet.

    The official Python client receives the exact release identifier discovered
    from STAC. The acquired extract is retained unchanged; no GeoJSON conversion
    or map-layer transformation is performed here.
    """
    if feature_type not in SUPPORTED_TYPES:
        raise ValueError(f"Unsupported Overture feature type: {feature_type}")
    if not isinstance(bounds, BoundingBox):
        raise TypeError("bounds must be a BoundingBox")
    if bounds.east - bounds.west > MAX_BBOX_WIDTH_DEGREES:
        raise ValueError("AOI is too wide for a single Overture acquisition (max 2 degrees).")
    if bounds.north - bounds.south > MAX_BBOX_HEIGHT_DEGREES:
        raise ValueError("AOI is too tall for a single Overture acquisition (max 2 degrees).")
    area_m2 = _bbox_area_m2(bounds)
    if not math.isfinite(area_m2) or area_m2 <= 0 or area_m2 > MAX_BBOX_AREA_M2:
        raise ValueError(
            "AOI exceeds the 100 km² Overture acquisition limit; "
            "select a smaller local area."
        )
    if not isinstance(zone_id, str) or not zone_id.strip():
        raise ValueError("zone_id must be a non-empty string")

    target = Path(destination)
    if target.suffix.lower() != ".parquet":
        raise ValueError("Overture raw acquisition must use a .parquet destination.")
    if target.exists():
        raise FileExistsError(f"Refusing to overwrite existing source data: {target}")

    manifest_path = target.with_name(target.name.removesuffix(".parquet") + ".manifest.json")
    if manifest_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing provenance manifest: {manifest_path}")

    selected_release = release or discover_latest_release()
    if not isinstance(selected_release, OvertureRelease):
        raise TypeError("release must be an OvertureRelease")
    release_id = selected_release.release_id
    if (
        not isinstance(release_id, str)
        or not release_id.strip()
        or len(release_id) > 40
        or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-" for c in release_id)
    ):
        raise ValueError("Overture release identifier is invalid.")

    try:
        from overturemaps import record_batch_reader
        from overturemaps.core import StacIndexWarning
        from overturemaps.writers import copy, get_writer
    except ImportError as exc:
        raise RuntimeError(
            "Overture acquisition requires the optional dependency. "
            "Install EarthDetail with: pip install -e '.[overture]'"
        ) from exc

    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{target.stem}.", suffix=".parquet", dir=target.parent
    )
    os.close(fd)
    temporary = Path(temporary_name)
    temporary.unlink()

    bbox = (bounds.west, bounds.south, bounds.east, bounds.north)
    created_target = False
    try:
        # Do not let the official client silently fall back to scanning every
        # file of a global feature type if its spatial STAC index is unavailable.
        with warnings.catch_warnings():
            warnings.simplefilter("error", StacIndexWarning)
            reader = record_batch_reader(
                feature_type, bbox=bbox, release=release_id,
                connect_timeout=15, request_timeout=120, stac=True,
            )
        if reader is None:
            raise RuntimeError(
                f"Overture returned no data reader for {feature_type} in this AOI."
            )
        with get_writer("geoparquet", str(temporary), schema=reader.schema) as writer:
            copy(reader, writer)
        if not temporary.is_file():
            raise RuntimeError("Overture client did not produce the expected GeoParquet file.")
        if temporary.stat().st_size == 0:
            raise RuntimeError("Overture returned an empty GeoParquet file.")
        # Exclusive creation closes the race between the initial existence
        # check and promotion. Unlike os.replace(), "xb" never overwrites a
        # destination created concurrently by another process.
        with temporary.open("rb") as source_file:
            with target.open("xb") as target_file:
                created_target = True
                shutil.copyfileobj(source_file, target_file)
        temporary.unlink()
    except Exception:
        if created_target:
            target.unlink(missing_ok=True)
        temporary.unlink(missing_ok=True)
        raise

    digest = sha256_file(target)
    manifest = DatasetManifest(
        dataset_id=f"overture-{zone_id}-{release_id}-{feature_type}",
        provider="Overture Maps Foundation and contributing data sources",
        product=f"Overture {feature_type} extract, release {release_id}",
        source_url=f"https://stac.overturemaps.org/{release_id}/catalog.json",
        licence=(
            "CDLA-Permissive-2.0 by default; source-specific exceptions may apply, "
            "including ODbL 1.0 for qualifying OpenStreetMap-derived database content. "
            "Review the release and feature-level attribution before redistribution."
        ),
        attribution="© Overture Maps Foundation and its data contributors",
        acquired_on=date.today(),
        zone_id=zone_id,
        source_crs="EPSG:4326 (verify source schema before downstream transformation)",
        coverage=(
            "WGS84 bbox west,south,east,north: "
            + ",".join(str(value) for value in bbox)
        ),
        sha256=digest,
        processing=(
            "Queried the official Overture STAC-indexed GeoParquet release",
            f"Selected feature type: {feature_type}",
            "Spatially filtered to the saved EarthDetail area of interest",
            "Stored acquired extract as GeoParquet without geometry simplification",
        ),
    )
    try:
        write_manifest(manifest, manifest_path)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return OvertureAcquisition(
        data_path=target,
        manifest_path=manifest_path,
        release_id=selected_release.release_id,
        feature_type=feature_type,
        sha256=digest,
        size_bytes=target.stat().st_size,
    )
