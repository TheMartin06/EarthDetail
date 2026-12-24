"""Persistent, source-independent map layer catalogue.

The registry stores layer configuration only. It never copies, edits or deletes source data.
"""
from __future__ import annotations

import json
import math
import os
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class LayerRecord:
    layer_id: str
    name: str
    source_type: str
    source_path: str
    visible: bool = True
    opacity: float = 1.0
    order: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for key in ("layer_id", "name", "source_type", "source_path"):
            value = getattr(self, key)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{key} must be a non-empty string")
        if not isinstance(self.visible, bool):
            raise ValueError("visible must be a boolean")
        if isinstance(self.opacity, bool) or not isinstance(self.opacity, (int, float)):
            raise ValueError("opacity must be a number between 0 and 1")
        if not math.isfinite(self.opacity) or not 0 <= self.opacity <= 1:
            raise ValueError("opacity must be a finite number between 0 and 1")
        if isinstance(self.order, bool) or not isinstance(self.order, int) or self.order < 0:
            raise ValueError("order must be a non-negative integer")
        if not isinstance(self.metadata, dict):
            raise ValueError("metadata must be an object")
        try:
            json.dumps(self.metadata, allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise ValueError("metadata must contain finite JSON values") from exc


class LayerRegistry:
    """JSON-backed layer catalogue with atomic writes and stable IDs."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def list(self) -> tuple[LayerRecord, ...]:
        if not self.path.exists():
            return ()
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Cannot read layer registry: {exc}") from exc
        if not isinstance(payload, dict) or payload.get("schema_version") != 1:
            raise ValueError("Unsupported layer registry format")
        raw_layers = payload.get("layers")
        if not isinstance(raw_layers, list):
            raise ValueError("Layer registry layers must be a list")
        records = tuple(_record_from_dict(item) for item in raw_layers)
        ids = [record.layer_id for record in records]
        if len(ids) != len(set(ids)):
            raise ValueError("Layer registry contains duplicate layer_id values")
        return tuple(sorted(records, key=lambda record: (record.order, record.layer_id)))

    def upsert(self, record: LayerRecord) -> None:
        existing = {item.layer_id: item for item in self.list()}
        existing[record.layer_id] = record
        self._write(tuple(existing.values()))

    def set_visibility(self, layer_id: str, visible: bool) -> None:
        if not isinstance(visible, bool):
            raise ValueError("visible must be a boolean")
        records = {item.layer_id: item for item in self.list()}
        if layer_id not in records:
            raise KeyError(layer_id)
        item = records[layer_id]
        records[layer_id] = LayerRecord(
            item.layer_id, item.name, item.source_type, item.source_path,
            visible, item.opacity, item.order, item.metadata,
        )
        self._write(tuple(records.values()))

    def set_opacity(self, layer_id: str, opacity: float) -> None:
        records = {item.layer_id: item for item in self.list()}
        if layer_id not in records:
            raise KeyError(layer_id)
        item = records[layer_id]
        records[layer_id] = LayerRecord(
            item.layer_id, item.name, item.source_type, item.source_path,
            item.visible, opacity, item.order, item.metadata,
        )
        self._write(tuple(records.values()))

    def move(self, layer_id: str, direction: int) -> None:
        if direction not in {-1, 1}:
            raise ValueError("direction must be -1 (up) or 1 (down)")
        ordered = list(self.list())
        index = next((i for i, item in enumerate(ordered) if item.layer_id == layer_id), None)
        if index is None:
            raise KeyError(layer_id)
        target = index + direction
        if not 0 <= target < len(ordered):
            return
        ordered[index], ordered[target] = ordered[target], ordered[index]
        self._write(tuple(
            LayerRecord(
                item.layer_id, item.name, item.source_type, item.source_path,
                item.visible, item.opacity, order, item.metadata,
            )
            for order, item in enumerate(ordered)
        ))

    def remove(self, layer_id: str) -> None:
        records = {item.layer_id: item for item in self.list()}
        if layer_id not in records:
            raise KeyError(layer_id)
        del records[layer_id]
        self._write(tuple(records.values()))

    def _write(self, records: tuple[LayerRecord, ...]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": 1,
            "layers": [asdict(item) for item in sorted(
                records, key=lambda item: (item.order, item.layer_id)
            )],
        }
        text = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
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


def _record_from_dict(value: object) -> LayerRecord:
    if not isinstance(value, dict):
        raise ValueError("Layer registry entries must be objects")
    try:
        return LayerRecord(
            layer_id=value["layer_id"],
            name=value["name"],
            source_type=value["source_type"],
            source_path=value["source_path"],
            visible=value.get("visible", True),
            opacity=value.get("opacity", 1.0),
            order=value.get("order", 0),
            metadata=value.get("metadata", {}),
        )
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Invalid layer registry entry: {exc}") from exc
