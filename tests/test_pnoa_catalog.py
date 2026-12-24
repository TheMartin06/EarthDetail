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
    assert current.capability is PNOACapability.WMS_PREVIEW
    assert annual.capability is PNOACapability.DOWNLOAD_SEARCH
    assert "MTN25" in current.download_unit


def test_provisional_product_is_not_mislabelled_as_definitive():
    provisional = get_product("provisional")
    assert "provisional" in provisional.name.casefold()
    assert "Not definitive" in provisional.notes


def test_unknown_pnoa_product_is_rejected():
    with pytest.raises(KeyError, match="missing"):
        get_product("missing")
