"""Offline smoke checks for GIS dependencies inside the frozen Windows executable."""
from __future__ import annotations

import tempfile
from pathlib import Path


def run_gis_self_test() -> tuple[str, ...]:
    """Exercise imports and small local round-trips across the optional GIS stack."""
    import geopandas as gpd
    import numpy as np
    import pyarrow.parquet as pq
    import pyogrio
    import rasterio
    import shapely
    from PIL import Image
    from pyproj import Transformer
    from rasterio.io import MemoryFile
    from rasterio.transform import from_origin
    from shapely.geometry import Point

    checks: list[str] = []
    transformer = Transformer.from_crs("EPSG:4326", "EPSG:25830", always_xy=True)
    x, y = transformer.transform(-6.5, 40.1)
    if not (np.isfinite(x) and np.isfinite(y)):
        raise RuntimeError("PyProj produced non-finite projected coordinates.")
    checks.append("pyproj")

    point = Point(-6.5, 40.1)
    if point.is_empty or point.geom_type != "Point":
        raise RuntimeError("Shapely geometry construction failed.")
    checks.append("shapely")

    with tempfile.TemporaryDirectory(prefix="earthdetail-gis-selftest-") as directory:
        root = Path(directory)
        frame = gpd.GeoDataFrame(
            {"feature_id": [1], "label": ["synthetic"]},
            geometry=[point],
            crs="EPSG:4326",
        )
        geojson_path = root / "roundtrip.geojson"
        frame.to_file(geojson_path, driver="GeoJSON", engine="pyogrio", index=False)
        restored = gpd.read_file(geojson_path, engine="pyogrio")
        if len(restored) != 1 or restored.crs is None or restored.geometry.iloc[0].geom_type != "Point":
            raise RuntimeError("GeoPandas/Pyogrio GeoJSON round-trip failed.")
        checks.extend(("geopandas", "pyogrio"))

        parquet_path = root / "roundtrip.parquet"
        frame.to_parquet(parquet_path, index=False)
        metadata = pq.read_metadata(parquet_path)
        restored_parquet = gpd.read_parquet(parquet_path)
        if metadata.num_rows != 1 or len(restored_parquet) != 1:
            raise RuntimeError("GeoPandas/PyArrow GeoParquet round-trip failed.")
        checks.append("pyarrow")

    raster_data = np.array([[7]], dtype="uint8")
    with MemoryFile() as memory_file:
        with memory_file.open(
            driver="GTiff",
            height=1,
            width=1,
            count=1,
            dtype="uint8",
            crs="EPSG:4326",
            transform=from_origin(-7.0, 41.0, 0.01, 0.01),
        ) as dataset:
            dataset.write(raster_data, 1)
        with memory_file.open() as dataset:
            if int(dataset.read(1)[0, 0]) != 7 or dataset.crs is None:
                raise RuntimeError("Rasterio in-memory GeoTIFF round-trip failed.")
    checks.extend(("rasterio", "numpy"))

    image = Image.new("RGB", (1, 1), (12, 34, 56))
    if image.getpixel((0, 0)) != (12, 34, 56):
        raise RuntimeError("Pillow image operation failed.")
    checks.append("pillow")

    # Referencing the imported package version ensures the frozen Shapely module
    # itself is initialized, not merely present in the archive.
    if not getattr(shapely, "__version__", None):
        raise RuntimeError("Shapely version metadata is unavailable.")
    print("EarthDetail GIS self-test passed: " + ", ".join(checks))
    return tuple(checks)
