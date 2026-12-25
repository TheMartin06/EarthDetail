"""Validated geographic areas of interest using WGS84 longitude/latitude."""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True, slots=True)
class BoundingBox:
    west: float
    south: float
    east: float
    north: float

    def __post_init__(self) -> None:
        values = (self.west, self.south, self.east, self.north)
        if any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in values):
            raise ValueError("Bounding box coordinates must be numeric")
        if any(not isfinite(value) for value in values):
            raise ValueError("Bounding box coordinates must be finite numbers")
        if not (-180 <= self.west <= 180 and -180 <= self.east <= 180):
            raise ValueError("Longitude must be between -180 and 180")
        if not (-90 <= self.south <= 90 and -90 <= self.north <= 90):
            raise ValueError("Latitude must be between -90 and 90")
        if self.west >= self.east:
            raise ValueError("Antimeridian-crossing or zero-width bounds are not supported")
        if self.south >= self.north:
            raise ValueError("Bounding box must have positive height")

    def intersects(self, other: "BoundingBox") -> bool:
        """Return whether two closed geographic rectangles overlap or touch."""
        return not (
            self.east < other.west
            or other.east < self.west
            or self.north < other.south
            or other.north < self.south
        )

    def intersection(self, other: "BoundingBox") -> "BoundingBox | None":
        """Return rectangular overlap, including shared edges, or None."""
        if not self.intersects(other):
            return None
        west = max(self.west, other.west)
        south = max(self.south, other.south)
        east = min(self.east, other.east)
        north = min(self.north, other.north)
        if west >= east or south >= north:
            return None
        return BoundingBox(west, south, east, north)

    def to_dict(self) -> dict[str, float]:
        return {
            "west": self.west,
            "south": self.south,
            "east": self.east,
            "north": self.north,
        }


@dataclass(frozen=True, slots=True)
class AreaOfInterest:
    """Named analysis area. Coordinates are always WGS84 (EPSG:4326)."""

    area_id: str
    name: str
    bounds: BoundingBox
    crs: str = "EPSG:4326"

    def __post_init__(self) -> None:
        if not isinstance(self.area_id, str) or not self.area_id.strip():
            raise ValueError("area_id must be a non-empty string")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("name must be a non-empty string")
        if not isinstance(self.bounds, BoundingBox):
            raise ValueError("bounds must be a BoundingBox in EPSG:4326")
        if self.crs != "EPSG:4326":
            raise ValueError("AreaOfInterest bounds must use EPSG:4326")

    def to_dict(self) -> dict[str, object]:
        return {
            "area_id": self.area_id,
            "name": self.name,
            "crs": self.crs,
            "bounds": self.bounds.to_dict(),
        }
