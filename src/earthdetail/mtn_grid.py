"""Locate current MTN25 map sheets intersecting a saved project AOI.

The input grid is the official CNIG 2025 cartographic grid archive. The module
never guesses sheet identifiers from coordinates: it intersects the AOI with
the supplied official geometries and preserves their source attributes.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import json
import math
from pathlib import Path
import zipfile

from earthdetail.area import BoundingBox
from earthdetail.manifest import DatasetManifest, sha256_file, write_manifest

GRID_PRODUCT_URL = "https://centrodedescargas.cnig.es/CentroDescargas/cuadriculas-cartograficas-mtn25-mtn50"
GRID_DETAIL_URL = "https://centrodedescargas.cnig.es/CentroDescargas/detalleArchivo?sec=9000003"
GRID_ATTRIBUTION = "© Organismo Autónomo Centro Nacional de Información Geográfica (CNIG)"
GRID_LICENCE = (
    "IGN/CNIG download conditions under Orden FOM/2807/2015; compatible with CC-BY 4.0. "
    "Retain attribution and review the current licence before redistribution."
)
MAX_ARCHIVE_BYTES = 20 * 1024 * 1024
MAX_ARCHIVE_MEMBERS = 100


@dataclass(frozen=True, slots=True)
class MTN25Sheet:
    source_layer: str
    properties: dict[str, object]
    bounds: tuple[float, float, float, float]


@dataclass(frozen=True, slots=True)
class MTN25Discovery:
    source: Path
    output: Path
    manifest: Path
    sheets: tuple[MTN25Sheet, ...]
    sha256: str


def _shapefile_members(source: Path, layer: str | None) -> list[str | None]:
    if source.suffix.lower() == ".shp":
        if layer not in (None, source.name):
            raise ValueError("For a .shp input, --layer must be omitted or match its filename.")
        return [None]
    if source.suffix.lower() != ".zip":
        raise ValueError("MTN grid source must be a .zip archive or a .shp file.")
    if source.stat().st_size > MAX_ARCHIVE_BYTES:
        raise ValueError("MTN grid archive exceeds the 20 MiB safety limit.")
    with zipfile.ZipFile(source) as archive:
        members = archive.infolist()
        if len(members) > MAX_ARCHIVE_MEMBERS:
            raise ValueError("MTN grid archive contains too many entries.")
        if any(item.file_size > MAX_ARCHIVE_BYTES for item in members):
            raise ValueError("MTN grid archive contains an oversized member.")
        if sum(item.file_size for item in members) > MAX_ARCHIVE_BYTES:
            raise ValueError("MTN grid archive expands beyond the 20 MiB safety limit.")
        shapefiles = [
            item.filename for item in members
            if item.filename.lower().endswith(".shp")
            and not item.filename.startswith("/")
            and ".." not in Path(item.filename).parts
        ]
    if layer:
        match = [name for name in shapefiles if name == layer or Path(name).name == layer]
        if len(match) != 1:
            raise ValueError(f"Requested shapefile layer not found or ambiguous: {layer}")
        return match
    if not shapefiles:
        raise ValueError("The archive contains no safe .shp layer.")
    preferred = [
        name for name in shapefiles
        if "25" in Path(name).stem.casefold() or "mtn25" in Path(name).stem.casefold()
    ]
    if len(preferred) == 1:
        return preferred
    if len(shapefiles) == 1 and "25" in Path(shapefiles[0]).stem.casefold():
        return shapefiles
    raise ValueError(
        "Could not identify the current MTN25 shapefile from archive member names. Specify "
        "--layer with the exact current MTN25 shapefile name; do not use the official/old grid by accident."
    )


def discover_mtn25_sheets(
    source: str | Path,
    bounds: BoundingBox,
    destination: str | Path,
    *,
    layer: str | None = None,
) -> MTN25Discovery:
    """Intersect WGS84 AOI with official MTN25 grid polygons and export results."""
    source_path = Path(source)
    target = Path(destination)
    if not source_path.is_file():
        raise FileNotFoundError(source_path)
    if target.suffix.lower() != ".geojson":
        raise ValueError("MTN25 discovery output must use .geojson.")
    manifest_path = target.with_name(target.stem + ".manifest.json")
    if target.exists() or manifest_path.exists():
        raise FileExistsError("Refusing to overwrite an existing MTN25 discovery output.")
    members = _shapefile_members(source_path, layer)

    try:
        import geopandas as gpd
        from shapely.geometry import box, mapping
    except ImportError as exc:
        raise RuntimeError(
            "MTN25 grid discovery requires the optional dependencies: "
            "pip install -e '.[mtn-grid]'"
        ) from exc

    aoi = box(bounds.west, bounds.south, bounds.east, bounds.north)
    matched: list[dict[str, object]] = []
    sheet_records: list[MTN25Sheet] = []
    input_crs: set[str] = set()

    for member in members:
        if member is None:
            frame = gpd.read_file(source_path)
            layer_name = source_path.name
        else:
            frame = gpd.read_file(f"zip://{source_path.resolve()}!{member}")
            layer_name = Path(member).name
        if frame.empty:
            continue
        if frame.crs is None:
            raise ValueError(f"MTN grid layer {layer_name} has no declared CRS.")
        input_crs.add(str(frame.crs))
        geographic = frame.to_crs("EPSG:4326")
        selected = geographic[geographic.geometry.intersects(aoi)]
        for _, row in selected.iterrows():
            geometry = row.geometry
            properties: dict[str, object] = {}
            for key, raw_value in row.drop(labels=[geographic.geometry.name]).items():
                value = raw_value.item() if hasattr(raw_value, "item") else raw_value
                if value is None:
                    properties[str(key)] = None
                elif isinstance(value, float) and not math.isfinite(value):
                    properties[str(key)] = None
                elif isinstance(value, (str, int, float, bool)):
                    properties[str(key)] = value
                elif hasattr(value, "isoformat"):
                    properties[str(key)] = value.isoformat()

            feature = {
                "type": "Feature",
                "geometry": mapping(geometry),
                "properties": properties,
            }
            matched.append(feature)
            sheet_records.append(MTN25Sheet(
                layer_name, properties,
                tuple(float(value) for value in geometry.bounds),
            ))

    if not matched:
        raise ValueError("No MTN25 grid polygons intersect the selected AOI.")

    payload = {"type": "FeatureCollection", "features": matched}
    target.parent.mkdir(parents=True, exist_ok=True)
    rendered = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    created_target = False
    try:
        with target.open("x", encoding="utf-8", newline="\n") as handle:
            created_target = True
            handle.write(rendered)
        digest = sha256_file(target)
        manifest = DatasetManifest(
            dataset_id=f"cnig-mtn25-grid-{date.today().isoformat()}",
            provider="Centro Nacional de Información Geográfica (CNIG)",
            product="Cuadrículas cartográficas MTN25 y MTN50 (2025), current MTN25 layer",
            source_url=GRID_DETAIL_URL,
            licence=GRID_LICENCE,
            attribution=GRID_ATTRIBUTION,
            acquired_on=date.today(),
            source_crs="; ".join(sorted(input_crs)) + " (output EPSG:4326)",
            coverage="WGS84 AOI: " + ",".join(str(v) for v in (
                bounds.west, bounds.south, bounds.east, bounds.north
            )),
            sha256=digest,
            processing=(
                f"Intersected {len(matched)} current MTN25 grid polygon(s) with the supplied AOI.",
                "Source CRS(s): " + "; ".join(sorted(input_crs)),
                "Source grid SHA-256: " + sha256_file(source_path),
                "Reprojected grid geometry to EPSG:4326 for AOI intersection.",
                "Original CNIG ZIP/SHP source was not modified.",
                "Grid sheet identity and geometry are copied from source attributes; no sheet number is inferred.",
            ),
        )
        write_manifest(manifest, manifest_path)
    except Exception:
        if created_target:
            target.unlink(missing_ok=True)
        raise
    return MTN25Discovery(source_path, target, manifest_path, tuple(sheet_records), digest)
