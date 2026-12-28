"""Persistent registry for cumulative, independently processed geographic zones."""
from __future__ import annotations

import json
import math
import os
import tempfile
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

VALID_STATUSES = {"planned", "acquired", "analysed", "reviewed", "exported"}


@dataclass(frozen=True, slots=True)
class ZoneRecord:
    zone_id: str
    name: str
    bounds: tuple[float, float, float, float]
    status: str = "planned"
    notes: str = ""
    updated_at: str = ""

    def __post_init__(self) -> None:
        if (
            not isinstance(self.zone_id, str)
            or not self.zone_id.strip()
            or "/" in self.zone_id
            or "\\" in self.zone_id
            or ".." in self.zone_id
        ):
            raise ValueError("zone_id must be a non-empty safe identifier without path separators")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("name must be a non-empty string")
        if self.status not in VALID_STATUSES:
            raise ValueError(f"status must be one of: {', '.join(sorted(VALID_STATUSES))}")
        if len(self.bounds) != 4:
            raise ValueError("bounds must contain west, south, east, north")
        west, south, east, north = self.bounds
        if any(
            isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
            for value in self.bounds
        ):
            raise ValueError("bounds coordinates must be finite numbers")
        if not (-180 <= west <= 180 and -180 <= east <= 180):
            raise ValueError("longitude bounds must be between -180 and 180")
        if not (-90 <= south <= 90 and -90 <= north <= 90):
            raise ValueError("latitude bounds must be between -90 and 90")
        if west >= east or south >= north:
            raise ValueError("bounds must have positive width and height")


class ZoneRegistry:
    """JSON-backed registry that preserves all other registered zones."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def list(self) -> tuple[ZoneRecord, ...]:
        if not self.path.exists():
            return ()
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Cannot read zone registry: {exc}") from exc
        if not isinstance(payload, dict) or payload.get("schema_version") != 1:
            raise ValueError("Unsupported zone registry format")
        raw_zones = payload.get("zones")
        if not isinstance(raw_zones, list):
            raise ValueError("Zone registry zones must be a list")
        records = tuple(_record_from_dict(item) for item in raw_zones)
        ids = [record.zone_id for record in records]
        if len(ids) != len(set(ids)):
            raise ValueError("Zone registry contains duplicate zone_id values")
        return tuple(sorted(records, key=lambda record: record.zone_id))

    def upsert(self, record: ZoneRecord) -> None:
        existing = {item.zone_id: item for item in self.list()}
        existing[record.zone_id] = ZoneRecord(
            zone_id=record.zone_id, name=record.name, bounds=record.bounds,
            status=record.status, notes=record.notes,
            updated_at=datetime.now(timezone.utc).isoformat(),
        )
        self._write(tuple(existing.values()))

    def _write(self, records: tuple[ZoneRecord, ...]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"schema_version": 1,
                   "zones": [asdict(item) for item in sorted(records, key=lambda item: item.zone_id)]}
        text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        fd, temporary = tempfile.mkstemp(prefix=f".{self.path.name}.", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
        except Exception:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
            raise


def _record_from_dict(value: object) -> ZoneRecord:
    if not isinstance(value, dict):
        raise ValueError("Zone registry entries must be objects")
    try:
        bounds = value["bounds"]
        if not isinstance(bounds, list) or len(bounds) != 4:
            raise ValueError("bounds must be a four-item array")
        return ZoneRecord(value["zone_id"], value["name"], tuple(bounds),
                          value.get("status", "planned"), value.get("notes", ""),
                          value.get("updated_at", ""))
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Invalid zone registry entry: {exc}") from exc
