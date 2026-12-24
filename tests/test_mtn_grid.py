from pathlib import Path
import zipfile

import pytest

from earthdetail.area import BoundingBox
from earthdetail.mtn_grid import _shapefile_members, discover_mtn25_sheets


def make_archive(path: Path, names: tuple[str, ...]) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        for name in names:
            archive.writestr(name, b"placeholder")
    return path


def test_selects_single_current_mtn25_layer(tmp_path):
    archive = make_archive(tmp_path / "grid.zip", (
        "mtn25_actual.shp", "mtn25_actual.dbf", "mtn25_actual.shx",
        "mtn50_actual.shp", "mtn50_actual.dbf",
    ))
    assert _shapefile_members(archive, None) == ["mtn25_actual.shp"]


def test_requires_explicit_layer_when_current_and_official_grids_coexist(tmp_path):
    archive = make_archive(tmp_path / "grid.zip", (
        "mtn25_actual.shp", "mtn25_oficial.shp", "mtn50_actual.shp",
    ))
    with pytest.raises(ValueError, match="Specify --layer"):
        _shapefile_members(archive, None)
    assert _shapefile_members(archive, "mtn25_actual.shp") == ["mtn25_actual.shp"]


def test_rejects_archive_path_traversal_and_oversized_member(tmp_path):
    archive = make_archive(tmp_path / "grid.zip", ("../outside.shp",))
    with pytest.raises(ValueError, match="no safe"):
        _shapefile_members(archive, None)
    huge = tmp_path / "huge.zip"
    with zipfile.ZipFile(huge, "w") as handle:
        handle.writestr("mtn25.shp", b"x" * (20 * 1024 * 1024 + 1))
    with pytest.raises(ValueError, match="exceeds|oversized"):
        _shapefile_members(huge, None)


def test_discovery_refuses_missing_source_and_wrong_output_extension(tmp_path):
    with pytest.raises(FileNotFoundError):
        discover_mtn25_sheets(
            tmp_path / "missing.zip", BoundingBox(-6.3, 40.2, -6.2, 40.3),
            tmp_path / "sheets.geojson",
        )
    source = make_archive(tmp_path / "grid.zip", ("mtn25_actual.shp",))
    with pytest.raises(ValueError, match="geojson"):
        discover_mtn25_sheets(
            source, BoundingBox(-6.3, 40.2, -6.2, 40.3), tmp_path / "sheets.csv",
        )


def test_discovery_requires_optional_geo_dependencies(tmp_path, monkeypatch):
    import builtins
    source = make_archive(tmp_path / "grid.zip", ("mtn25_actual.shp",))
    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        if name in {"geopandas", "shapely.geometry"}:
            raise ImportError("mock optional dependency missing")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    with pytest.raises(RuntimeError, match="mtn-grid"):
        discover_mtn25_sheets(
            source, BoundingBox(-6.3, 40.2, -6.2, 40.3), tmp_path / "sheets.geojson",
        )



def test_does_not_assume_generic_single_shapefile_is_mtn25(tmp_path):
    archive = make_archive(tmp_path / "generic.zip", ("grid.shp",))
    with pytest.raises(ValueError, match="Could not identify"):
        _shapefile_members(archive, None)
    assert _shapefile_members(archive, "grid.shp") == ["grid.shp"]



def test_discovers_actual_intersecting_sheet_polygons(tmp_path):
    geopandas = pytest.importorskip("geopandas")
    shapely_geometry = pytest.importorskip("shapely.geometry")
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    shp_path = source_dir / "mtn25_actual.shp"
    frame = geopandas.GeoDataFrame(
        {"HOJA": ["0575-2", "9999-1"], "NOMBRE": ["Azabal", "Far away"]},
        geometry=[
            shapely_geometry.box(-6.4, 40.2, -6.2, 40.4),
            shapely_geometry.box(-3.0, 40.0, -2.8, 40.2),
        ],
        crs="EPSG:4258",
    )
    frame.to_file(shp_path, driver="ESRI Shapefile")
    archive_path = tmp_path / "CUADRICULAS.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        for path in source_dir.iterdir():
            archive.write(path, path.name)
    output = tmp_path / "processed" / "sheets.geojson"
    result = discover_mtn25_sheets(
        archive_path, BoundingBox(-6.31, 40.28, -6.29, 40.31), output,
    )
    assert len(result.sheets) == 1
    assert result.sheets[0].properties["HOJA"] == "0575-2"
    assert output.is_file() and result.manifest.is_file()
