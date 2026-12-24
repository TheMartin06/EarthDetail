"""Provider-neutral models for source discovery and acquisition capability.

A catalogue entry is not proof of live coverage or download capability. Keep those
states explicit so the UI cannot accidentally promise functionality that is absent.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from urllib.parse import urlparse

from earthdetail.area import BoundingBox


class SourceCapability(StrEnum):
    CATALOGUE_ONLY = "catalogue_only"
    DISCOVERED = "discovered"
    PREVIEW_AVAILABLE = "preview_available"
    DOWNLOAD_AVAILABLE = "download_available"
    ACQUIRED = "acquired"


class AccessMethod(StrEnum):
    CATALOGUE = "catalogue"
    WMS = "wms"
    WMTS = "wmts"
    WFS = "wfs"
    OGC_API_FEATURES = "ogc_api_features"
    ATOM = "atom"
    STAC = "stac"
    DIRECT_DOWNLOAD = "direct_download"
    LOCAL_FILE = "local_file"


@dataclass(frozen=True, slots=True)
class SourceProduct:
    """A specific provider product, not merely a source-family catalogue entry."""

    product_id: str
    provider: str
    name: str
    data_themes: tuple[str, ...]
    capability: SourceCapability
    access_method: AccessMethod
    access_url: str | None = None
    licence: str = "unknown"
    attribution: str | None = None
    edition: str | None = None
    updated_on: date | None = None
    resolution: str | None = None
    scale: str | None = None
    crs: tuple[str, ...] = ()
    coverage: BoundingBox | None = None
    estimated_size_bytes: int | None = None
    notes: str | None = None

    def __post_init__(self) -> None:
        for field_name in ("product_id", "provider", "name"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} must be a non-empty string")
        if not isinstance(self.data_themes, tuple) or any(
            not isinstance(item, str) or not item.strip() for item in self.data_themes
        ):
            raise ValueError("data_themes must be a tuple of non-empty strings")
        if not isinstance(self.capability, SourceCapability):
            raise ValueError("capability must be a SourceCapability")
        if not isinstance(self.access_method, AccessMethod):
            raise ValueError("access_method must be an AccessMethod")
        if self.access_url is not None:
            parsed = urlparse(self.access_url)
            if parsed.scheme not in {"https", "http"} or not parsed.netloc:
                raise ValueError("access_url must be an absolute HTTP(S) URL")
            if parsed.username or parsed.password:
                raise ValueError("access_url must not contain embedded credentials")
        if not isinstance(self.licence, str) or not self.licence.strip():
            raise ValueError("licence must be a non-empty string; use 'unknown' if unverified")
        if self.updated_on is not None and not isinstance(self.updated_on, date):
            raise ValueError("updated_on must be a date or None")
        if self.estimated_size_bytes is not None and (
            isinstance(self.estimated_size_bytes, bool)
            or not isinstance(self.estimated_size_bytes, int)
            or self.estimated_size_bytes < 0
        ):
            raise ValueError("estimated_size_bytes must be a non-negative integer or None")
        if not isinstance(self.crs, tuple) or any(
            not isinstance(item, str) or not item.strip() for item in self.crs
        ):
            raise ValueError("crs must be a tuple of non-empty strings")
        for field_name in ("attribution", "edition", "resolution", "scale", "notes"):
            value = getattr(self, field_name)
            if value is not None and not isinstance(value, str):
                raise ValueError(f"{field_name} must be a string or None")

        # A WMS image is a preview, not a dataset download.
        if self.access_method in {AccessMethod.WMS, AccessMethod.WMTS} and (
            self.capability == SourceCapability.DOWNLOAD_AVAILABLE
        ):
            raise ValueError("WMS/WMTS preview services must not be marked as dataset downloads")
