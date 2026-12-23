"""Small, dependency-free data models used throughout EarthDetail."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any


@dataclass(frozen=True)
class Provenance:
    source_name: str
    source_url: str | None = None
    licence: str = "unknown"
    acquired_on: date | None = None
    source_crs: str | None = None
    processing: tuple[str, ...] = ()
    notes: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        if self.acquired_on is not None:
            data["acquired_on"] = self.acquired_on.isoformat()
        data["processing"] = list(self.processing)
        return data


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str
    message: str
    feature_id: str | None = None
    evidence: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.severity not in {"info", "warning", "error"}:
            raise ValueError("severity must be info, warning, or error")
