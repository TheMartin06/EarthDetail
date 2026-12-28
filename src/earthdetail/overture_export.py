"""Create an auditable, map-ready GeoJSON derivative from an acquired Overture GeoParquet file.

The raw GeoParquet is never modified. The derivative is written separately and
receives its own manifest linked to the source file's SHA-256.
"""
from __future__ import annotations

from pathlib import Path
import shutil
import tempfile

from earthdetail.manifest import (
    DatasetManifest, read_manifest, sha256_file, verify_source, write_manifest,
)

MAX_SOURCE_BYTES = 2 * 1024 * 1024 * 1024
MAX_FEATURES = 1_000_000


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
    manifest_path = target.with_name(target.stem + ".manifest.json")
    if manifest_path.exists():
        raise FileExistsError(f"Refusing to overwrite derived manifest: {manifest_path}")
    source_manifest_path = source_path.with_name(source_path.stem + ".manifest.json")
    if not source_manifest_path.is_file():
        raise ValueError("Raw Overture source has no provenance manifest; refusing conversion.")
    source_manifest = read_manifest(source_manifest_path)
    verify_source(source_manifest, source_path)
    if source_path.stat().st_size > MAX_SOURCE_BYTES:
        raise ValueError("Source exceeds the 2 GiB safety limit.")
    if not isinstance(max_features, int) or isinstance(max_features, bool) or not 1 <= max_features <= MAX_FEATURES:
        raise ValueError(f"max_features must be between 1 and {MAX_FEATURES}.")

    try:
        import geopandas as gpd
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise RuntimeError(
            "GeoParquet map export requires the optional dependencies. "
            "Install EarthDetail with: pip install -e '.[overture-map]'"
        ) from exc

    try:
        parquet_metadata = pq.ParquetFile(source_path).metadata
        if parquet_metadata.num_rows > max_features:
            raise ValueError(
                f"Source contains {parquet_metadata.num_rows} features (Parquet rows); limit is {max_features}. "
                "Acquire a smaller area or export a narrower feature type."
            )
    except ValueError:
        raise
    except Exception as exc:
        raise RuntimeError(f"Could not inspect GeoParquet metadata: {exc}") from exc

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
    if frame.crs is None:
        raise ValueError("GeoParquet source has no declared CRS; refusing to guess.")
    try:
        frame = frame.to_crs("EPSG:4326")
    except Exception as exc:
        raise RuntimeError(f"Could not transform source geometry to EPSG:4326: {exc}") from exc

    target.parent.mkdir(parents=True, exist_ok=True)
    # A private temporary directory gives GeoPandas a fresh, absent output
    # path with the required .geojson suffix, avoiding a predictable filename
    # and symlink/TOCTOU window without relying on driver overwrite semantics.
    temporary_dir = Path(tempfile.mkdtemp(
        prefix=f".{target.stem}.", suffix=".export", dir=target.parent
    ))
    temporary = temporary_dir / target.name
    created_target = False
    try:
        frame.to_file(temporary, driver="GeoJSON", index=False)
        # GeoPandas raises on write failures. Avoid parsing the entire output
        # back into memory just to validate it; check that a non-empty file was
        # actually produced before copying it into an exclusively created destination.
        if not temporary.is_file() or temporary.stat().st_size == 0:
            raise RuntimeError("GeoParquet export did not produce a non-empty GeoJSON file.")
        # Exclusive creation prevents a concurrent destination from being
        # silently replaced after the initial exists() check.
        with target.open("xb") as output:
            created_target = True
            with temporary.open("rb") as source_file:
                shutil.copyfileobj(source_file, output)
    except Exception:
        # Remove only a destination this invocation created; an xb failure
        # leaves any concurrently-created destination untouched.
        if created_target:
            target.unlink(missing_ok=True)
        shutil.rmtree(temporary_dir, ignore_errors=True)
        raise
    shutil.rmtree(temporary_dir, ignore_errors=True)

    source_digest = source_manifest.sha256.lower()
    target_digest = sha256_file(target)
    manifest = DatasetManifest(
        dataset_id=f"derived-{target.stem}",
        provider="EarthDetail",
        product=f"Derived map layer from {source_path.name}",
        source_url=source_manifest.source_url,
        licence=source_manifest.licence,
        attribution=source_manifest.attribution,
        acquired_on=source_manifest.acquired_on,
        source_crs="EPSG:4326",
        coverage=source_manifest.coverage,
        sha256=target_digest,
        processing=(
            f"Source file: {source_path.name}",
            f"Source SHA-256: {source_digest}",
            "Source manifest was verified before conversion.",
            f"Source licence: {source_manifest.licence}",
            "Read GeoParquet using GeoPandas.",
            "Reprojected to EPSG:4326 for RFC 7946 GeoJSON mapping.",
            f"Exported {len(frame)} features without intentional simplification.",
            "This is a derived view; the raw GeoParquet remains unchanged.",
        ),
        zone_id=source_manifest.zone_id,
    )
    try:
        write_manifest(manifest, manifest_path)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return target, manifest_path, len(frame), target_digest
