from datetime import date

import pytest

from earthdetail.discovery import AccessMethod, SourceCapability, SourceProduct


def test_catalogue_entry_does_not_claim_download():
    product = SourceProduct(
        product_id="pnoa-ortho",
        provider="IGN",
        name="PNOA orthophoto",
        data_themes=("orthophoto",),
        capability=SourceCapability.CATALOGUE_ONLY,
        access_method=AccessMethod.CATALOGUE,
    )
    assert product.capability is SourceCapability.CATALOGUE_ONLY
    assert product.licence == "unknown"


def test_wms_can_be_discovered_or_previewed_but_not_dataset_download():
    product = SourceProduct(
        product_id="sigpac-wms",
        provider="MAPA",
        name="SIGPAC WMS",
        data_themes=("agricultural_parcels",),
        capability=SourceCapability.PREVIEW_AVAILABLE,
        access_method=AccessMethod.WMS,
        access_url="https://example.test/wms",
        updated_on=date(2026, 1, 1),
    )
    assert product.access_method is AccessMethod.WMS
    with pytest.raises(ValueError, match="must not be marked"):
        SourceProduct(
            product_id="bad",
            provider="MAPA",
            name="Bad WMS",
            data_themes=("parcels",),
            capability=SourceCapability.DOWNLOAD_AVAILABLE,
            access_method=AccessMethod.WMS,
            access_url="https://example.test/wms",
        )


@pytest.mark.parametrize("url", ["file:///tmp/data", "https://user:pass@example.test/data", "/relative"])
def test_rejects_unsafe_access_urls(url):
    with pytest.raises(ValueError):
        SourceProduct(
            product_id="x",
            provider="provider",
            name="product",
            data_themes=("buildings",),
            capability=SourceCapability.DISCOVERED,
            access_method=AccessMethod.WFS,
            access_url=url,
        )


def test_rejects_negative_or_boolean_size():
    base = dict(
        product_id="x",
        provider="provider",
        name="product",
        data_themes=("buildings",),
        capability=SourceCapability.DISCOVERED,
        access_method=AccessMethod.WFS,
    )
    with pytest.raises(ValueError):
        SourceProduct(**base, estimated_size_bytes=-1)
    with pytest.raises(ValueError):
        SourceProduct(**base, estimated_size_bytes=True)
