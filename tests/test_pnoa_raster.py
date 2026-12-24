import numpy as np
import pytest

rasterio = pytest.importorskip("rasterio")
from rasterio.transform import from_bounds

from earthdetail.pnoa_raster import render_cog_preview


def make_raster(path, *, crs="EPSG:4326", width=64, height=48, count=3):
    profile = {
        "driver": "GTiff",
        "width": width,
        "height": height,
        "count": count,
        "dtype": "uint16",
        "transform": from_bounds(-6.5, 40.0, -6.1, 40.4, width, height),
    }
    if crs is not None:
        profile["crs"] = crs
    with rasterio.open(path, "w", **profile) as dataset:
        for index in range(1, count + 1):
            values = np.arange(width * height, dtype=np.uint16).reshape(height, width)
            dataset.write(values + index * 100, index)


def test_render_cog_preview_returns_wgs84_png_and_preserves_source(tmp_path):
    source = tmp_path / "source.tif"
    make_raster(source)
    before = source.read_bytes()
    result = render_cog_preview(source, max_dimension=512)
    assert result.path == source.resolve()
    assert result.bbox == pytest.approx((-6.5, 40.0, -6.1, 40.4))
    assert result.width == 64 and result.height == 48
    assert result.source_width == 64 and result.source_height == 48
    assert result.crs == "EPSG:4326"
    assert result.band_count == 3
    assert result.image_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    assert source.read_bytes() == before


def test_preview_is_decimated_to_requested_dimension(tmp_path):
    source = tmp_path / "large.tif"
    make_raster(source, width=512, height=256)
    result = render_cog_preview(source, max_dimension=128)
    assert max(result.width, result.height) == 128
    assert result.width * result.height <= 4_194_304


def test_single_band_raster_becomes_grayscale_rgb_preview(tmp_path):
    source = tmp_path / "single.tif"
    make_raster(source, count=1)
    result = render_cog_preview(source)
    assert result.band_count == 1
    assert result.image_bytes.startswith(b"\x89PNG")


def test_rejects_raster_without_crs(tmp_path):
    source = tmp_path / "no-crs.tif"
    make_raster(source, crs=None)
    with pytest.raises(ValueError, match="no declared CRS"):
        render_cog_preview(source)


def test_rejects_unsupported_and_invalid_inputs(tmp_path):
    with pytest.raises(ValueError, match="GeoTIFF/COG"):
        render_cog_preview(tmp_path / "file.png")
    source = tmp_path / "bad.tif"
    source.write_bytes(b"not a raster")
    with pytest.raises(RuntimeError, match="Could not read"):
        render_cog_preview(source)
    valid = tmp_path / "valid.tif"
    make_raster(valid)
    with pytest.raises(ValueError, match="between 128"):
        render_cog_preview(valid, max_dimension=64)
