"""Catalogue of geospatial sources EarthDetail may query.

This module describes source families only. It deliberately contains no guessed
download endpoints and does not imply that coverage, access or reuse terms have
been verified for a particular area or product.
"""
from dataclasses import dataclass
from enum import StrEnum


class AccessMode(StrEnum):
    """How a source family is commonly made available."""

    API = "api"
    SERVICE = "web_service"
    CATALOGUE = "catalogue_or_download"
    MANUAL = "manual_import"


@dataclass(frozen=True, slots=True)
class SourceDefinition:
    """Stable metadata used by the future source discovery interface."""

    source_id: str
    name: str
    provider: str
    data_types: tuple[str, ...]
    access_modes: tuple[AccessMode, ...]
    global_or_regional: str
    automated_discovery: bool
    notes: str


SOURCE_CATALOGUE: tuple[SourceDefinition, ...] = (
    SourceDefinition("osm", "OpenStreetMap", "OpenStreetMap contributors",
        ("buildings", "roads", "paths", "landuse", "points_of_interest"),
        (AccessMode.API, AccessMode.CATALOGUE), "global", True,
        "Use documented read endpoints and respect service usage policies."),
    SourceDefinition("overture", "Overture Maps", "Overture Maps Foundation and contributors",
        ("buildings", "transportation", "addresses", "places", "land_use", "water"),
        (AccessMode.CATALOGUE, AccessMode.API), "global", True,
        "Latest release discovery and bounded GeoParquet acquisition are implemented; review source-specific licence exceptions."),
    SourceDefinition("pnoa-orthophoto", "PNOA orthophotography",
        "Instituto Geográfico Nacional (IGN)", ("orthophoto",),
        (AccessMode.API, AccessMode.CATALOGUE), "Spain", True,
        "Official product catalogue covers maximum-current, annual, provisional and frame products; product-level metadata is available, but exact tile coverage and direct download discovery remain to be implemented."),
    SourceDefinition("pnoa-lidar", "PNOA LiDAR",
        "Instituto Geográfico Nacional (IGN)",
        ("point_cloud", "terrain_model", "surface_model"),
        (AccessMode.CATALOGUE,), "Spain", True,
        "Discover tiles first; large point-cloud downloads must be selective."),
    SourceDefinition("catastro", "Catastro INSPIRE",
        "Dirección General del Catastro", ("cadastral_parcels", "buildings", "addresses"),
        (AccessMode.API, AccessMode.CATALOGUE), "Spain", True,
        "Read-only INSPIRE WFS metadata discovery, bounded raw GML acquisition and provenance-verified GeoJSON map conversion are implemented for parcels, buildings and addresses. Review product-specific terms and distinguish cadastral geometry from ground truth."),
    SourceDefinition("btn", "Base Topográfica Nacional",
        "Instituto Geográfico Nacional (IGN)",
        ("topographic_features", "transport", "hydrography"),
        (AccessMode.CATALOGUE,), "Spain", True,
        "Check scale, edition, coverage and product-specific licensing."),
    SourceDefinition("sigpac", "SIGPAC",
        "Ministerio de Agricultura and regional authorities",
        ("agricultural_parcels", "land_use"),
        (AccessMode.API, AccessMode.CATALOGUE), "Spain", True,
        "Coverage and service details may differ by campaign and region."),
)


def get_source(source_id: str) -> SourceDefinition:
    """Return one catalogue entry by its stable identifier."""
    for source in SOURCE_CATALOGUE:
        if source.source_id == source_id:
            return source
    raise KeyError(f"Unknown source_id: {source_id}")


def list_sources(*, region: str | None = None) -> tuple[SourceDefinition, ...]:
    """List source families, optionally filtered by their declared region."""
    if region is None:
        return SOURCE_CATALOGUE
    normalized = region.strip().casefold()
    if not normalized:
        raise ValueError("region must not be empty")
    return tuple(source for source in SOURCE_CATALOGUE
                 if source.global_or_regional.casefold() in {"global", normalized})
