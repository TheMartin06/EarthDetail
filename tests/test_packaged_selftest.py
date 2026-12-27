from earthdetail.packaged_selftest import run_gis_self_test


def test_gis_self_test_runs_offline_round_trips():
    checks = run_gis_self_test()

    assert {
        "pyproj", "shapely", "geopandas", "pyogrio",
        "pyarrow", "rasterio", "numpy", "pillow",
    } <= set(checks)
