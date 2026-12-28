"""Convert verified raw Catastro GML into a separate WGS84 map layer."""
from __future__ import annotations

from pathlib import Path
import shutil
import tempfile

from earthdetail.manifest import (
    DatasetManifest, read_manifest, sha256_file, verify_source, write_manifest,
)

MAX_SOURCE_BYTES = 100 * 1024 * 1024
MAX_FEATURES = 5_000


def export_catastro_geojson(
    source: str | Path,
    destination: str | Path,
    *,
    max_features: int = MAX_FEATURES,
) -> tuple[Path, Path, int, str]:
    """Export a raw GML acquisition to GeoJSON after verifying its provenance."""
    source_path = Path(source)
    target = Path(destination)
    if source_path.suffix.lower() not in {".gml", ".xml"} or not source_path.is_file():
        raise ValueError("Source must be an existing Catastro .gml or .xml file.")
    if target.suffix.lower() != ".geojson":
        raise ValueError("Derived map layer must use a .geojson destination.")
    if source_path.resolve() == target.resolve():
        raise ValueError("Source and destination must be different files.")
    if target.exists():
        raise FileExistsError(f"Refusing to overwrite derived data: {target}")
    manifest_path = source_path.with_name(source_path.stem + ".manifest.json")
    if not manifest_path.is_file():
        raise ValueError("Raw Catastro source has no provenance manifest; refusing conversion.")
    derived_manifest_path = target.with_name(target.stem + ".manifest.json")
    if derived_manifest_path.exists():
        raise FileExistsError(f"Refusing to overwrite derived manifest: {derived_manifest_path}")
    if source_path.stat().st_size > MAX_SOURCE_BYTES:
        raise ValueError("Catastro GML source exceeds the 100 MiB safety limit.")
    if not isinstance(max_features, int) or isinstance(max_features, bool) or not 1 <= max_features <= MAX_FEATURES:
        raise ValueError(f"max_features must be between 1 and {MAX_FEATURES}.")

    source_manifest = read_manifest(manifest_path)
    verify_source(source_manifest, source_path)

    try:
        import geopandas as gpd
    except ImportError as exc:
        raise RuntimeError(
            "Catastro map conversion requires GeoPandas. "
            "Install EarthDetail with: pip install -e '.[catastro-map]'"
        ) from exc
    try:
        frame = gpd.read_file(source_path)
    except Exception as exc:
        raise RuntimeError(f"Could not parse Catastro GML: {exc}") from exc
    if frame.empty:
        raise ValueError("Catastro GML contains no map features.")
    if len(frame) > max_features:
        raise ValueError(
            f"Catastro GML contains {len(frame)} features; limit is {max_features}."
        )
    if frame.crs is None:
        raise ValueError("Catastro GML has no declared CRS; refusing to guess.")
    try:
        frame = frame.to_crs("EPSG:4326")
    except Exception as exc:
        raise RuntimeError(f"Could not transform Catastro geometry to EPSG:4326: {exc}") from exc

    target.parent.mkdir(parents=True, exist_ok=True)
    # Keep the temporary path unpredictable and private, while preserving the
    # .geojson suffix required by GDAL/GeoPandas. Do not parse the entire output
    # back into memory just to validate it.
    temporary_dir = Path(tempfile.mkdtemp(
        prefix=f".{target.stem}.", suffix=".export", dir=target.parent
    ))
    temporary = temporary_dir / target.name
    created_target = False
    try:
        frame.to_file(temporary, driver="GeoJSON", index=False)
        if not temporary.is_file() or temporary.stat().st_size == 0:
            raise RuntimeError("Catastro conversion did not produce a non-empty GeoJSON file.")
        # Exclusive creation prevents a concurrent destination from being
        # silently overwritten after the earlier existence check.
        with target.open("xb") as output:
            created_target = True
            with temporary.open("rb") as source_file:
                shutil.copyfileobj(source_file, output)
    except Exception:
        if created_target:
            target.unlink(missing_ok=True)
        shutil.rmtree(temporary_dir, ignore_errors=True)
        raise
    shutil.rmtree(temporary_dir, ignore_errors=True)

    digest = sha256_file(target)
    derived_manifest = DatasetManifest(
        dataset_id=f"derived-{source_manifest.dataset_id}",
        provider="EarthDetail",
        product=f"Map-ready derivative of {source_manifest.product}",
        source_url=source_manifest.source_url,
        licence=source_manifest.licence,
        attribution=source_manifest.attribution,
        acquired_on=source_manifest.acquired_on,
        source_crs="EPSG:4326",
        coverage=source_manifest.coverage,
        sha256=digest,
        processing=(
            f"Source file: {source_path.name}",
            f"Source SHA-256: {source_manifest.sha256}",
            "Source manifest was verified before conversion.",
            "Parsed raw Catastro INSPIRE GML using GeoPandas.",
            "Reprojected geometries to EPSG:4326 for GeoJSON mapping.",
            f"Exported {len(frame)} features without intentional simplification.",
            "Raw GML source remains unchanged; licence and attribution inherited from source manifest.",
        ),
        zone_id=source_manifest.zone_id,
    )
    try:
        write_manifest(derived_manifest, derived_manifest_path)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return target, derived_manifest_path, len(frame), digest
