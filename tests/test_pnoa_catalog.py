import pytest

from earthdetail.pnoa_catalog import (
    PNOACapability, get_product, list_products,
)


def test_pnoa_catalogue_has_unique_product_ids_and_https_links():
    products = list_products()
    ids = [item.product_id for item in products]
    assert len(ids) == len(set(ids))
    assert all(item.endpoint.startswith("https://") for item in products)


def test_pnoa_products_distinguish_preview_and_download_search():
    current = get_product("maximum-current")
    annual = get_product("annual-mosaics")
    assert current.capability is PNOACapability.DOWNLOAD_SEARCH
    assert current.preview_endpoint == "https://www.ign.es/wms-inspire/pnoa-ma"
    assert current.licence_url.startswith("https://www.ign.es/resources/licencia/")
    assert "IGN" in current.attribution
    assert annual.capability is PNOACapability.DOWNLOAD_SEARCH
    assert "MTN25" in current.download_unit
    assert {"COG", "SHP/ZIP", "XML"} <= set(current.formats)
    assert "per-pixel source date" in current.notes


def test_provisional_product_is_not_mislabelled_as_definitive():
    provisional = get_product("provisional")
    assert "provisional" in provisional.name.casefold()
    assert "Not definitive" in provisional.notes


def test_unknown_pnoa_product_is_rejected():
    with pytest.raises(KeyError, match="missing"):
        get_product("missing")



def test_extremadura_regional_status_is_dated_and_caveated():
    from earthdetail.pnoa_catalog import list_regional_status

    lots = {item.lot_id: item for item in list_regional_status()}
    assert {"EXT N", "EXT S"} <= set(lots)
    assert lots["EXT N"].flight_year == 2025
    assert lots["EXT N"].orthophoto_pixel_size_m == 0.25
    assert lots["EXT N"].flight_gsd_m == 0.35
    assert lots["EXT N"].flight_date == "2025-05-23"
    assert lots["EXT N"].download_available_on == "2026-03-27"
    assert lots["EXT S"].flight_date == "2025-05-24"
    assert lots["EXT S"].download_available_on == "2026-04-09"
    assert lots["EXT N"].maximum_current_available is True
    assert lots["EXT N"].status_checked_on == "2026-12-24"
    assert lots["EXT N"].mosaic_created_on == "2026-02"
    assert lots["EXT N"].dataset_metadata_url.startswith("https://datos.gob.es/")
    assert "exact MTN25 sheet" in lots["EXT N"].notes
