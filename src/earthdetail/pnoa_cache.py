"""Save explicitly requested WMS images as georeferenced PNG + world file."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from earthdetail.manifest import DatasetManifest, sha256_file, write_manifest
from earthdetail.wms import WMSMapImage


def save_wms_image(
    image: WMSMapImage,
    destination: str | Path,
    *,
    endpoint: str,
    attribution: str,
    licence: str,
) -> tuple[Path, Path, Path, str]:
    """Save PNG, PGW world file and provenance manifest without overwriting."""
    if not isinstance(image, WMSMapImage):
        raise TypeError("image must be a WMSMapImage")
    if not endpoint.startswith("https://"):
        raise ValueError("WMS endpoint must use HTTPS.")
    if not isinstance(attribution, str) or not attribution.strip():
        raise ValueError("A source attribution is required.")
    if not isinstance(licence, str) or not licence.strip():
        raise ValueError("Licence/terms status must be recorded.")
    west, south, east, north = image.bbox
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
        raise ValueError("Image extent is not a valid WGS84 bounding box.")
    if image.width < 1 or image.height < 1 or not image.image_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Image payload or dimensions are invalid.")
    if len(image.image_bytes) < 24:
        raise ValueError("PNG payload is truncated.")
    png_width = int.from_bytes(image.image_bytes[16:20], "big")
    png_height = int.from_bytes(image.image_bytes[20:24], "big")
    if (png_width, png_height) != (image.width, image.height):
        raise ValueError("PNG IHDR dimensions do not match the WMS response metadata.")

    target = Path(destination)
    if target.suffix.lower() != ".png":
        raise ValueError("WMS image destination must use .png.")
    world_path = target.with_suffix(".pgw")
    manifest_path = target.with_name(target.stem + ".manifest.json")
    for path in (target, world_path, manifest_path):
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite existing PNOA cache file: {path}")

    pixel_x = (east - west) / image.width
    pixel_y = -(north - south) / image.height
    world_text = "\n".join((
        format(pixel_x, ".15g"), "0", "0", format(pixel_y, ".15g"),
        format(west + pixel_x / 2, ".15g"),
        format(north + pixel_y / 2, ".15g"),
    )) + "\n"

    target.parent.mkdir(parents=True, exist_ok=True)
    temporary_png = target.with_name("." + target.name + ".tmp")
    temporary_world = world_path.with_name("." + world_path.name + ".tmp")
    try:
        temporary_png.write_bytes(image.image_bytes)
        temporary_world.write_text(world_text, encoding="ascii")
        temporary_png.replace(target)
        temporary_world.replace(world_path)
        digest = sha256_file(target)
        manifest = DatasetManifest(
            dataset_id=f"wms-{target.stem}-{date.today().isoformat()}",
            provider="Instituto Geográfico Nacional (IGN) / PNOA WMS",
            product=f"PNOA WMS image layer {image.layer}",
            source_url=endpoint,
            licence=licence,
            attribution=attribution,
            acquired_on=date.today(),
            source_crs="CRS:84 / EPSG:4326",
            coverage=(
                "WGS84 west,south,east,north: "
                + ",".join(format(value, ".12g") for value in image.bbox)
            ),
            sha256=digest,
            processing=(
                "Explicit WMS 1.3.0 GetMap request; display/cache image, not source vector data.",
                f"Advertised layer: {image.layer}",
                f"Image dimensions: {image.width} x {image.height} pixels.",
                "PNG saved unchanged; PGW world file maps pixel centres to WGS84.",
                "Check current IGN/PNOA service terms before reuse or redistribution.",
            ),
        )
        write_manifest(manifest, manifest_path)
    except Exception:
        temporary_png.unlink(missing_ok=True)
        temporary_world.unlink(missing_ok=True)
        target.unlink(missing_ok=True)
        world_path.unlink(missing_ok=True)
        manifest_path.unlink(missing_ok=True)
        raise
    return target, world_path, manifest_path, digest
