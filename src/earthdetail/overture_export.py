"""Create an auditable, map-ready GeoJSON derivative from an acquired Overture GeoParquet file.

The raw GeoParquet is never modified. The derivative is written separately and
receives its own manifest linked to the source file's SHA-256.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from earthdetail.manifest import DatasetManifest, sha256_file, write_manifest

MAX_SOURCE_BYTES = 2 * 1024 * 1024 * 1024
MAX_FEATURES = 1_000_000


@dataclass_placeholder = None


def export_overture_geojson(
    source: str | Path,
    destination: str | Path,
    *,
    max_features: int = MAX_FEATURES,
) -> tuple[Path, Path, int, str]:
    """Export a GeoParquet extract to WGS84 GeoJSON without altering its source."""
    source_path = Path(source)
    target = Path(destination)
    if source_path.suffix.lower() != ".parquet" or not source_path.is_file():
        raise ValueError("Source must be an existing .parquet file.")
    if target.suffix.lower() != ".geojson":
        raise ValueError("Derived map layer must use a .geojson destination.")
    if source_path.resolve() == target.resolve():
        raise ValueError("Source and destination must be different files.")
    if target.exists():
        raise FileExistsError(f"Refusing to overwrite derived data: {target}")
    if source_path.stat().st_size > MAX_SOURCE_BYTES:
        raise ValueError("Source exceeds the 2 GiB safety limit.")
    if not isinstance(max_features, int) or isinstance(max_features, bool) or not 1 <= max_features <= MAX_FEATURES:
        raise ValueError(f"max_features must be between 1 and {MAX_FEATURES}.")

    try:
        import geopandas as gpd
    except ImportError as exc:
        raise RuntimeError(
            "GeoParquet map export requires the optional dependencies. "
            "Install EarthDetail with: pip install -e '.[overture-map]'"
        ) from exc

    try:
        frame = gpd.read_parquet(source_path)
    except Exception as exc:
        raise RuntimeError(f"Could not read the GeoParquet source: {exc}") from exc
    if len(frame) > max_features:
        raise ValueError(
            f"Source contains {len(frame)} features; limit is {max_features}. "
            "Acquire a smaller area or export a narrower feature type."
        )
    if frame.empty:
        raise ValueError("GeoParquet source contains no features.")
    if frame.geometry.name not in frame.columns:
        raise ValueError("GeoParquet source has no active geometry column.")
    if frame.crs is None:
        raise ValueError("GeoParquet source has no declared CRS; refusing to guess.")
    try:
        frame = frame.to_crs("EPSG:4326")
    except Exception as exc:
        raise RuntimeError(f"Could not transform source geometry to EPSG:4326: {exc}") from exc

    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.stem}.tmp.geojson")
    if temporary.exists():
        raise FileExistsError(f"Temporary export path already exists: {temporary}")
    try:
        frame.to_file(temporary, driver="GeoJSON", index=False)
        # Ensure a standards-compatible FeatureCollection and valid JSON before publish.
        with temporary.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        if payload.get("type") != "FeatureCollection" or not isinstance(payload.get("features"), list):
            raise RuntimeError("GeoParquet export did not produce a valid GeoJSON FeatureCollection.")
        temporary.replace(target)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise

    source_digest = sha256_file(source_path)
    target_digest = sha256_file(target)
    manifest = DatasetManifest(
        dataset_id=f"derived-{target.stem}",
        provider="EarthDetail",
        product=f"Derived map layer from {source_path.name}",
        source_url=None,
        licence="Inherited from source dataset; consult the source manifest before redistribution.",
        attribution="Derived by EarthDetail; original source attribution must be retained.",
        acquired_on=date.today(),
        source_crs="EPSG:4326",
        coverage="Inherited from source GeoParquet acquisition manifest.",
        sha256=target_digest,
        processing=(
            f"Source file: {source_path.name}",
            f"Source SHA-256: {source_digest}",
            "Read GeoParquet using GeoPandas.",
            "Reprojected to EPSG:4326 for RFC 7946 GeoJSON mapping.",
            f"Exported {len(frame)} features without intentional simplification.",
            "This is a derived view; the raw GeoParquet remains unchanged.",
        ),
    )
    manifest_path = target.with_name(target.stem + ".manifest.json")
    try:
        write_manifest(manifest, manifest_path)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return target, manifest_path, len(frame), target_digest
