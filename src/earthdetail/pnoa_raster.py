"""Bounded, read-only preview rendering for local georeferenced PNOA COG files."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import io
import math

MAX_RASTER_FILE_BYTES = 2 * 1024 * 1024 * 1024
MAX_PREVIEW_DIMENSION = 2048
MAX_PREVIEW_PIXELS = 4_194_304


@dataclass(frozen=True, slots=True)
class COGPreview:
    path: Path
    image_bytes: bytes
    bbox: tuple[float, float, float, float]
    width: int
    height: int
    crs: str
    band_count: int
    source_width: int
    source_height: int
    bounds_method: str = "rasterio WarpedVRT reprojection to EPSG:4326"


def render_cog_preview(
    source: str | Path,
    *,
    max_dimension: int = 1600,
) -> COGPreview:
    """Read a decimated, WGS84-warped local raster preview without altering the source.

    The output is a display preview, not an analytical derivative or a replacement
    for the original COG. Projected rasters (e.g. ETRS89 UTM) are warped into a
    north-up EPSG:4326 grid so pixels stay aligned with WGS84 vector layers.
    """
    path = Path(source)
    if path.suffix.lower() not in {".tif", ".tiff"}:
        raise ValueError("Select a GeoTIFF/COG file (.tif or .tiff).")
    if not path.is_file():
        raise FileNotFoundError(path)
    if path.stat().st_size <= 0 or path.stat().st_size > MAX_RASTER_FILE_BYTES:
        raise ValueError("Raster file is empty or exceeds the 2 GiB preview safety limit.")
    if isinstance(max_dimension, bool) or not 128 <= max_dimension <= MAX_PREVIEW_DIMENSION:
        raise ValueError(f"Preview dimension must be between 128 and {MAX_PREVIEW_DIMENSION} pixels.")

    try:
        import numpy as np
        import rasterio
        from rasterio.crs import CRS
        from rasterio.enums import Resampling
        from rasterio.transform import from_bounds
        from rasterio.vrt import WarpedVRT
        from rasterio.warp import transform_bounds
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError(
            "Local COG preview requires optional dependencies: "
            "pip install -e '.[pnoa-raster]'"
        ) from exc

    try:
        with rasterio.open(path) as dataset:
            if dataset.crs is None:
                raise ValueError("Raster has no declared CRS; refusing to guess its map position.")
            if dataset.count < 1 or dataset.width < 1 or dataset.height < 1:
                raise ValueError("Raster has no readable bands or dimensions.")
            wgs84 = CRS.from_epsg(4326)
            bounds = transform_bounds(dataset.crs, wgs84, *dataset.bounds, densify_pts=21)
            west, south, east, north = (float(value) for value in bounds)
            if not all(math.isfinite(value) for value in bounds):
                raise ValueError("Raster bounds cannot be transformed to finite WGS84 coordinates.")
            if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
                raise ValueError("Transformed raster bounds are not a valid WGS84 extent.")

            ratio = min(1.0, max_dimension / max(dataset.width, dataset.height))
            out_width = max(1, round(dataset.width * ratio))
            out_height = max(1, round(dataset.height * ratio))
            if out_width * out_height > MAX_PREVIEW_PIXELS:
                raise ValueError("Preview exceeds the 4.2 megapixel safety limit.")

            indexes = [1] if dataset.count == 1 else [1, 2, 3][:dataset.count]
            source_is_uint8 = all(dataset.dtypes[idx - 1] == "uint8" for idx in indexes)
            source_width, source_height = dataset.width, dataset.height
            crs_text = dataset.crs.to_string()
            band_count = dataset.count

            if dataset.crs == wgs84:
                data = dataset.read(
                    indexes=indexes,
                    out_shape=(len(indexes), out_height, out_width),
                    masked=True,
                    resampling=Resampling.bilinear,
                )
            else:
                target_transform = from_bounds(west, south, east, north, out_width, out_height)
                with WarpedVRT(
                    dataset,
                    crs=wgs84,
                    transform=target_transform,
                    width=out_width,
                    height=out_height,
                    resampling=Resampling.bilinear,
                ) as warped:
                    data = warped.read(indexes=indexes, masked=True)
    except ValueError:
        raise
    except Exception as exc:
        raise RuntimeError(f"Could not read local GeoTIFF/COG: {exc}") from exc

    rgb = []
    valid_mask = np.ones((out_height, out_width), dtype=bool)
    for band in data:
        masked_band = np.ma.asarray(band)
        band_mask = np.ma.getmaskarray(masked_band)
        valid_mask &= ~band_mask
        if source_is_uint8:
            filled = masked_band.filled(0)
            rgb.append(np.clip(filled, 0, 255).astype(np.uint8))
            continue

        values = np.ma.asarray(masked_band, dtype=np.float32)
        valid = values.compressed()
        valid = valid[np.isfinite(valid)]
        if valid.size == 0:
            rgb.append(np.zeros((out_height, out_width), dtype=np.uint8))
            continue
        low, high = np.percentile(valid, (2, 98))
        if not math.isfinite(float(low)) or not math.isfinite(float(high)) or high <= low:
            low = float(valid.min())
            high = float(valid.max())
        if high <= low:
            scaled = np.zeros(values.shape, dtype=np.uint8)
        else:
            filled = values.filled(float(low))
            scaled = np.clip((filled - low) * (255.0 / (high - low)), 0, 255).astype(np.uint8)
        rgb.append(scaled)

    if len(rgb) == 1:
        channels = (rgb[0], rgb[0], rgb[0])
    else:
        while len(rgb) < 3:
            rgb.append(rgb[-1])
        channels = (rgb[0], rgb[1], rgb[2])

    alpha = np.where(valid_mask, 255, 0).astype(np.uint8)
    pixels = np.stack((*channels, alpha), axis=-1)
    image = Image.fromarray(pixels, mode="RGBA")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return COGPreview(
        path=path.resolve(),
        image_bytes=buffer.getvalue(),
        bbox=(west, south, east, north),
        width=out_width,
        height=out_height,
        crs=crs_text,
        band_count=band_count,
        source_width=source_width,
        source_height=source_height,
    )
