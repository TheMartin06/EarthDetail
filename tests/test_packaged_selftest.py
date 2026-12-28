import pytest

from earthdetail.packaged_selftest import run_gis_self_test


def test_gis_self_test_runs_offline_round_trips():
    for module in ("geopandas", "pyogrio", "pyarrow", "rasterio", "shapely", "pyproj", "numpy", "PIL"):
        pytest.importorskip(module)
    checks = run_gis_self_test()

    assert {
        "pyproj", "shapely", "geopandas", "pyogrio",
        "pyarrow", "rasterio", "numpy", "pillow",
    } <= set(checks)
