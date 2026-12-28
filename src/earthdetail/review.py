"""Human-reviewed local candidate queue; never writes to OSM or external services."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from earthdetail.geojson import validate_geojson

STATUSES = {"proposed", "accepted", "rejected"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _json_value(value: Any) -> None:
    try:
        json.dumps(value, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError("Candidate properties and geometry must be finite JSON values") from exc


@dataclass(frozen=True, slots=True)
class ReviewEvent:
    status: str
    at: str
    note: str = ""


@dataclass(frozen=True, slots=True)
class Candidate:
    candidate_id: str
    zone_id: str
    source: str
    properties: dict[str, Any]
    geometry: dict[str, Any]
    status: str = "proposed"
    created_at: str = ""
    updated_at: str = ""
    history: tuple[ReviewEvent, ...] = field(default_factory=tuple)
    source_metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in ("candidate_id", "zone_id", "source"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if self.status not in STATUSES:
            raise ValueError(f"status must be one of: {', '.join(sorted(STATUSES))}")
        if not isinstance(self.properties, dict) or not isinstance(self.geometry, dict):
            raise ValueError("properties and geometry must be JSON objects")
        _json_value(self.properties)
        _json_value(self.geometry)
        if not isinstance(self.source_metadata, dict):
            raise ValueError("source_metadata must be a JSON object")
        _json_value(self.source_metadata)
        geom_type = self.geometry.get("type")
        if not geom_type or (
            geom_type == "GeometryCollection"
            and not isinstance(self.geometry.get("geometries"), list)
        ) or (geom_type != "GeometryCollection" and "coordinates" not in self.geometry):
            raise ValueError("geometry must contain type and coordinates (or geometries for GeometryCollection)")


class ReviewQueue:
    """Atomic JSON-backed queue. Decisions are recorded locally with an audit trail."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def list(self, status: str | None = None) -> tuple[Candidate, ...]:
        if status is not None and status not in STATUSES:
            raise ValueError(f"Unknown status: {status}")
        if not self.path.exists():
            return ()
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Cannot read review queue: {exc}") from exc
        if not isinstance(payload, dict) or payload.get("schema_version") != 1:
            raise ValueError("Unsupported review queue format")
        raw = payload.get("candidates")
        if not isinstance(raw, list):
            raise ValueError("Review queue candidates must be a list")
        records = tuple(_candidate_from_dict(item) for item in raw)
        ids = [item.candidate_id for item in records]
        if len(ids) != len(set(ids)):
            raise ValueError("Review queue contains duplicate candidate IDs")
        selected = [item for item in records if status is None or item.status == status]
        return tuple(sorted(selected, key=lambda item: item.candidate_id))

    def import_geojson(self, payload: dict[str, Any], zone_id: str, source: str) -> int:
        if not isinstance(payload, dict) or payload.get("type") != "FeatureCollection":
            raise ValueError("Candidate import requires a GeoJSON FeatureCollection")
        features = payload.get("features")
        if not isinstance(features, list):
            raise ValueError("FeatureCollection features must be an array")
        findings = validate_geojson(payload)
        if findings:
            first = findings[0]
            raise ValueError(
                f"Candidate GeoJSON failed validation ({first.code}): {first.message}"
            )
        existing = {item.candidate_id: item for item in self.list()}
        added = 0
        for index, feature in enumerate(features):
            if not isinstance(feature, dict):
                raise ValueError(f"Feature {index} must be an object")
            if feature.get("type") != "Feature":
                raise ValueError(f"Feature {index} must have type 'Feature'")
            geometry = feature.get("geometry")
            properties = feature.get("properties") or {}
            if not isinstance(geometry, dict) or not isinstance(properties, dict):
                raise ValueError(f"Feature {index} must have object geometry and properties")
            _json_value(geometry)
            _json_value(properties)
            geom_type = geometry.get("type")
            if not geom_type or (
                geom_type == "GeometryCollection"
                and not isinstance(geometry.get("geometries"), list)
            ) or (geom_type != "GeometryCollection" and "coordinates" not in geometry):
                raise ValueError(f"Feature {index} has an incomplete geometry")
            stable_payload = json.dumps(
                [zone_id, source, geometry, properties], sort_keys=True,
                separators=(",", ":"), ensure_ascii=False, allow_nan=False,
            )
            candidate_id = hashlib.sha256(stable_payload.encode("utf-8")).hexdigest()[:20]
            if candidate_id in existing:
                continue
            now = _now()
            existing[candidate_id] = Candidate(
                candidate_id, zone_id, source, properties, geometry,
                created_at=now, updated_at=now,
                history=(ReviewEvent("proposed", now, "Imported for human review"),),
            )
            added += 1
        self._write(tuple(existing.values()))
        return added

    def import_feature(
        self, feature: dict[str, Any], zone_id: str, source: str,
        source_metadata: dict[str, Any] | None = None,
    ) -> Candidate:
        """Import one validated GeoJSON Feature for explicit human review.

        Re-importing the same feature for the same zone/source returns the existing
        candidate and preserves its decision history.
        """
        if not isinstance(feature, dict) or feature.get("type") != "Feature":
            raise ValueError("Single-candidate import requires a GeoJSON Feature")
        payload = {"type": "FeatureCollection", "features": [feature]}
        findings = validate_geojson(payload)
        if findings:
            first = findings[0]
            raise ValueError(
                f"Candidate feature failed validation ({first.code}): {first.message}"
            )
        geometry = feature.get("geometry")
        properties = feature.get("properties") or {}
        if not isinstance(geometry, dict) or not isinstance(properties, dict):
            raise ValueError("Candidate feature must have object geometry and properties")
        _json_value(geometry)
        _json_value(properties)
        stable_payload = json.dumps(
            [zone_id, source, geometry, properties], sort_keys=True,
            separators=(",", ":"), ensure_ascii=False, allow_nan=False,
        )
        candidate_id = hashlib.sha256(stable_payload.encode("utf-8")).hexdigest()[:20]
        existing = {item.candidate_id: item for item in self.list()}
        if candidate_id in existing:
            return existing[candidate_id]
        now = _now()
        candidate = Candidate(
            candidate_id, zone_id, source, properties, geometry,
            created_at=now, updated_at=now,
            history=(ReviewEvent("proposed", now, "Imported as a single feature for human review"),),
            source_metadata=source_metadata or {},
        )
        existing[candidate_id] = candidate
        self._write(tuple(existing.values()))
        return candidate

    def decide(self, candidate_id: str, status: str, note: str = "") -> Candidate:
        if status not in {"accepted", "rejected"}:
            raise ValueError("A review decision must be accepted or rejected")
        if not isinstance(note, str):
            raise ValueError("Review note must be text")
        records = {item.candidate_id: item for item in self.list()}
        if candidate_id not in records:
            raise KeyError(f"Candidate not found: {candidate_id}")
        current = records[candidate_id]
        if current.status != "proposed":
            raise ValueError("Only proposed candidates can receive a decision")
        now = _now()
        updated = Candidate(
            current.candidate_id, current.zone_id, current.source,
            current.properties, current.geometry, status,
            current.created_at, now,
            current.history + (ReviewEvent(status, now, note.strip()),),
            current.source_metadata,
        )
        records[candidate_id] = updated
        self._write(tuple(records.values()))
        return updated

    def export_accepted(self, destination: str | Path) -> int:
        accepted = self.list("accepted")
        payload = {
            "type": "FeatureCollection",
            "name": "EarthDetail human-reviewed accepted candidates",
            "features": [
                {"type": "Feature", "id": item.candidate_id,
                 "properties": {**item.properties, "_earthdetail": {
                     "candidate_id": item.candidate_id, "zone_id": item.zone_id,
                     "source": item.source, "source_metadata": item.source_metadata,
                     "review_status": item.status,
                     "reviewed_at": item.updated_at,
                     "review_history": [asdict(event) for event in item.history],
                 }}, "geometry": item.geometry}
                for item in accepted
            ],
        }
        target = Path(destination)
        target.parent.mkdir(parents=True, exist_ok=True)
        _atomic_json(target, payload)
        return len(accepted)

    def _write(self, records: tuple[Candidate, ...]) -> None:
        _atomic_json(self.path, {
            "schema_version": 1,
            "candidates": [
                {**asdict(item), "history": [asdict(event) for event in item.history]}
                for item in sorted(records, key=lambda value: value.candidate_id)
            ],
        })


def _atomic_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def _candidate_from_dict(value: object) -> Candidate:
    if not isinstance(value, dict):
        raise ValueError("Review queue entries must be objects")
    try:
        history_raw = value.get("history", [])
        if not isinstance(history_raw, list):
            raise ValueError("Candidate history must be a list")
        history = tuple(ReviewEvent(**event) for event in history_raw)
        return Candidate(
            value["candidate_id"], value["zone_id"], value["source"],
            value["properties"], value["geometry"], value.get("status", "proposed"),
            value.get("created_at", ""), value.get("updated_at", ""), history,
            value.get("source_metadata", {}),
        )
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Invalid review queue entry: {exc}") from exc
