"""Official PNOA imagery product catalogue metadata.

This is a product-level catalogue, not an AOI coverage assertion. Exact tile
availability and acquisition dates must be resolved from CNIG download search
or the PNOA project status map before a product is considered downloadable.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class PNOACapability(StrEnum):
    CATALOGUE = "catalogue"
    WMS_PREVIEW = "wms_preview"
    DOWNLOAD_SEARCH = "download_search"


@dataclass(frozen=True, slots=True)
class PNOAProduct:
    product_id: str
    name: str
    description: str
    download_unit: str
    formats: tuple[str, ...]
    crs: str
    coverage: str
    endpoint: str
    capability: PNOACapability
    notes: str
    preview_endpoint: str | None = None
    licence_url: str = "https://www.ign.es/resources/licencia/Condiciones_licenciaUso_IGN.pdf"
    attribution: str = "© Instituto Geográfico Nacional (IGN) / PNOA"


STATUS_PAGE = "https://pnoa.ign.es/pnoa-imagen/estado-del-proyecto"
PRODUCTS_PAGE = "https://pnoa.ign.es/pnoa-imagen/productos-a-descarga"

PRODUCTS: tuple[PNOAProduct, ...] = (
    PNOAProduct(
        "maximum-current", "PNOA Máxima Actualidad",
        "Latest definitive orthophoto mosaic available for each MTN25 sheet.",
        "One MTN25 sheet", ("COG", "SHP/ZIP", "XML"), "ETRS89 / UTM zone (REGCAN95 in Canary Islands)",
        "National programme; exact sheet availability must be checked per AOI.",
        "https://centrodedescargas.cnig.es/CentroDescargas/ortofoto-pnoa-maxima-actualidad",
        PNOACapability.DOWNLOAD_SEARCH,
        "Continuous maintenance. The COG is accompanied by XML metadata and a shapefile describing per-pixel source date and geometric resolution. WMS/WMTS is a separate preview/display service.",
        "https://www.ign.es/wms-inspire/pnoa-ma",
    ),
    PNOAProduct(
        "annual-mosaics", "PNOA annual orthophotos",
        "Definitive orthophoto mosaics grouped by flight year, available from 2004.",
        "One MTN25 sheet", ("COG", "ECW (older editions)"),
        "ETRS89 / UTM zone (REGCAN95 in Canary Islands)",
        "National programme; year and sheet availability vary.",
        "https://centrodedescargas.cnig.es/CentroDescargas/catalogo.do?Serie=PNOAH",
        PNOACapability.DOWNLOAD_SEARCH,
        "Useful for historical comparison; pixel size and capture date vary by edition.",
        "https://www.ign.es/wms/pnoa-historico",
    ),
    PNOAProduct(
        "provisional", "PNOA provisional orthophotos",
        "Expedited and rapid provisional orthophotos pending definitive products.",
        "One 1:5,000 sheet cut", ("COG",),
        "ETRS89 / UTM zone (REGCAN95 in Canary Islands)",
        "Regional flight lots; availability changes as flights are processed.",
        "https://centrodedescargas.cnig.es/CentroDescargas/catalogo.do?Serie=PNOAP",
        PNOACapability.DOWNLOAD_SEARCH,
        "Not definitive. Expedited and rapid products have different processing/accuracy characteristics.",
    ),
    PNOAProduct(
        "frames", "PNOA photogrammetric frames",
        "Original aerial frames from PNOA flights, available from 2004 onward.",
        "Individual frame", ("ECW", "COG"),
        "ETRS89 / UTM zone (REGCAN95 in Canary Islands)",
        "Flight blocks and years; not a continuous orthophoto mosaic.",
        "https://centrodedescargas.cnig.es/CentroDescargas/catalogo.do?Serie=FPNOA",
        PNOACapability.DOWNLOAD_SEARCH,
        "Rawer image material; requires photogrammetric processing and suitable overlap/control.",
    ),
    PNOAProduct(
        "true-ortho", "PNOA true orthophotos",
        "True orthophoto imagery in urban areas where published.",
        "Urban nucleus", ("COG",), "ETRS89 / UTM zone",
        "Selected urban areas only; do not assume coverage for rural AOIs.",
        PRODUCTS_PAGE,
        PNOACapability.DOWNLOAD_SEARCH,
        "Published pixel size is typically 0.15 m or 0.25 m; availability is location-specific.",
    ),
)


def list_products() -> tuple[PNOAProduct, ...]:
    """Return product definitions without claiming current AOI coverage."""
    return PRODUCTS


def get_product(product_id: str) -> PNOAProduct:
    for product in PRODUCTS:
        if product.product_id == product_id:
            return product
    raise KeyError(f"Unknown PNOA product: {product_id}")


@dataclass(frozen=True, slots=True)
class PNOALotStatus:
    """Published regional project status; not a precise AOI/tile coverage polygon."""
    lot_id: str
    region: str
    flight_year: int
    orthophoto_pixel_size_m: float
    flight_gsd_m: float
    flight_date: str
    maximum_current_available: bool
    source_url: str
    status_checked_on: str
    notes: str
    mosaic_created_on: str | None = None
    dataset_metadata_url: str | None = None
    download_available_on: str | None = None


# Snapshot of the official PNOA project-status table consulted on 2026-12-24.
# Extremadura is split into north/south lots; this does not prove which MTN25
# sheet or exact pixel footprint covers a particular village/property.
REGIONAL_STATUS_SNAPSHOT: tuple[PNOALotStatus, ...] = (
    PNOALotStatus(
        "EXT N", "Extremadura norte", 2025, 0.25, 0.35, "2025-05-23", True,
        STATUS_PAGE, "2026-12-24",
        "Flight GSD was 0.35 m; the definitive orthophoto mosaic is 0.25 m. Confirm the exact MTN25 sheet and per-pixel source date.",
        "2026-02",
        "https://datos.gob.es/es/catalogo/e0dat0002-ortofotos-pnoa-anual-de-2025-maxima-actualidad",
        "2026-03-27",
    ),
    PNOALotStatus(
        "EXT S", "Extremadura sur", 2025, 0.25, 0.35, "2025-05-24", True,
        STATUS_PAGE, "2026-12-24",
        "Flight GSD was 0.35 m; the definitive orthophoto mosaic is 0.25 m. Confirm the exact MTN25 sheet and per-pixel source date.",
        "2026-02",
        "https://datos.gob.es/es/catalogo/e0dat0002-ortofotos-pnoa-anual-de-2025-maxima-actualidad",
        "2026-04-09",
    ),
)


def list_regional_status() -> tuple[PNOALotStatus, ...]:
    """Return the dated regional status snapshot with its exact scope caveat."""
    return REGIONAL_STATUS_SNAPSHOT
