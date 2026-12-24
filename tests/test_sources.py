import pytest

from earthdetail.sources import AccessMode, SOURCE_CATALOGUE, get_source, list_sources


def test_catalogue_has_unique_stable_ids():
    ids = [source.source_id for source in SOURCE_CATALOGUE]
    assert len(ids) == len(set(ids))


def test_osm_is_global_and_read_discovery_only():
    source = get_source("osm")
    assert source.global_or_regional == "global"
    assert source.automated_discovery is True
    assert AccessMode.API in source.access_modes


def test_spain_filter_includes_global_and_spanish_sources():
    ids = {source.source_id for source in list_sources(region="Spain")}
    assert {"osm", "pnoa-lidar", "catastro"} <= ids


def test_unknown_source_raises_key_error():
    with pytest.raises(KeyError, match="missing"):
        get_source("missing")


def test_blank_region_is_rejected():
    with pytest.raises(ValueError, match="region"):
        list_sources(region=" ")

def test_overture_is_registered_as_global_source():
    source = get_source("overture")
    assert source.global_or_regional == "global"
    assert source.automated_discovery is True
    assert AccessMode.CATALOGUE in source.access_modes
