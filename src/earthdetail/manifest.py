"""Dataset manifest validation and persistence.

Manifests describe provenance; they do not grant redistribution or OSM-import rights.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Any

_SHA256 = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True)
class DatasetManifest:
    dataset_id: str
    provider: str
    product: str
    source_url: str | None
    licence: str
    attribution: str | None
    acquired_on: date
    source_crs: str | None
    coverage: str | None
    sha256: str
    processing: tuple[str, ...] = ()
    zone_id: str | None = None

    def __post_init__(self) -> None:
        for field_name in ("dataset_id", "provider", "product", "licence"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} must be a non-empty string")
        for field_name in ("source_url", "attribution", "source_crs", "coverage"):
            value = getattr(self, field_name)
            if value is not None and not isinstance(value, str):
                raise ValueError(f"{field_name} must be a string or null")
        if not isinstance(self.sha256, str) or not _SHA256.fullmatch(self.sha256.lower()):
            raise ValueError("sha256 must be a 64-character hexadecimal digest")
        if not isinstance(self.acquired_on, date):
            raise ValueError("acquired_on must be a date")
        if self.acquired_on > date.today():
            raise ValueError("acquired_on cannot be in the future")
        if self.zone_id is not None and (not isinstance(self.zone_id, str) or not self.zone_id.strip()):
            raise ValueError("zone_id must be a non-empty string or null")
        if not isinstance(self.processing, tuple):
            raise ValueError("processing must be a tuple of strings")
        if any(not isinstance(step, str) or not step.strip() for step in self.processing):
            raise ValueError("processing entries must be non-empty strings")

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["acquired_on"] = self.acquired_on.isoformat()
        result["processing"] = list(self.processing)
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DatasetManifest":
        if not isinstance(data, dict):
            raise ValueError("Manifest root must be a JSON object")
        required = {"dataset_id", "provider", "product", "licence", "acquired_on", "sha256"}
        missing = sorted(required - data.keys())
        if missing:
            raise ValueError("Manifest missing required fields: " + ", ".join(missing))
        allowed = required | {
            "source_url", "attribution", "source_crs", "coverage", "processing", "zone_id"
        }
        unknown = sorted(data.keys() - allowed)
        if unknown:
            raise ValueError("Manifest contains unknown fields: " + ", ".join(unknown))
        try:
            acquired = date.fromisoformat(data["acquired_on"])
        except (TypeError, ValueError) as exc:
            raise ValueError("acquired_on must use YYYY-MM-DD format") from exc
        processing = data.get("processing", [])
        if not isinstance(processing, list):
            raise ValueError("processing must be a JSON array")
        return cls(
            dataset_id=data["dataset_id"],
            provider=data["provider"],
            product=data["product"],
            source_url=data.get("source_url"),
            licence=data["licence"],
            attribution=data.get("attribution"),
            acquired_on=acquired,
            source_crs=data.get("source_crs"),
            coverage=data.get("coverage"),
            sha256=data["sha256"].lower() if isinstance(data["sha256"], str) else data["sha256"],
            processing=tuple(processing),
            zone_id=data.get("zone_id"),
        )


def sha256_file(path: str | Path, chunk_size: int = 1024 * 1024) -> str:
    """Calculate a file digest without loading the complete dataset into memory."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_manifest(manifest: DatasetManifest, path: str | Path) -> None:
    """Write a provenance sidecar without replacing a concurrently-created file."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(manifest.to_dict(), ensure_ascii=False, indent=2) + "\n"
    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent
    )
    temporary = Path(temporary_name)
    created_destination = False
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(payload)
        # Reserve the final name exclusively. Path.replace() would silently
        # overwrite a sidecar created after a caller's earlier exists() check.
        with destination.open("xb") as output:
            created_destination = True
            with temporary.open("rb") as source:
                shutil.copyfileobj(source, output)
    except Exception:
        if created_destination:
            destination.unlink(missing_ok=True)
        raise
    finally:
        temporary.unlink(missing_ok=True)


def read_manifest(path: str | Path) -> DatasetManifest:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid manifest JSON: {exc}") from exc
    return DatasetManifest.from_dict(data)


def verify_source(manifest: DatasetManifest, path: str | Path) -> bool:
    """Return True only when a source file matches its recorded SHA-256 digest."""
    actual = sha256_file(path)
    if actual != manifest.sha256.lower():
        raise ValueError(
            f"Source checksum mismatch for {manifest.dataset_id}: "
            f"expected {manifest.sha256.lower()}, got {actual}"
        )
    return True


def build_source_metadata(path: str | Path, source_side: str) -> dict[str, Any]:
    """Build auditable source identity and verify an optional manifest sidecar.

    The sidecar for a GeoJSON file named dataset.geojson is
    dataset.manifest.json. Missing sidecars remain explicitly unknown;
    invalid or mismatched sidecars raise rather than attaching unverified data.
    """
    if source_side not in {"A", "B"}:
        raise ValueError("source_side must be 'A' or 'B'")
    source_file = Path(path).resolve()
    metadata: dict[str, Any] = {
        "source_side": source_side,
        "source_file": str(source_file),
        "source_sha256": sha256_file(source_file),
        "manifest_file": None,
        "manifest": None,
    }
    manifest_path = source_file.with_suffix(".manifest.json")
    if manifest_path.is_file():
        manifest = read_manifest(manifest_path)
        verify_source(manifest, source_file)
        metadata["manifest_file"] = str(manifest_path)
        metadata["manifest"] = manifest.to_dict()
    return metadata
