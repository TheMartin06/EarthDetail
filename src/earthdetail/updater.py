"""Verified GitHub-release updater for the frozen Windows desktop app.

The running executable is never overwritten. A verified newer executable is staged in the user's
LocalAppData folder; the old shortcut hands off to it on the next launch.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

REPO = "TheMartin06/EarthDetail"
API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
ASSET_NAME = "EarthDetail-Windows-x64.exe"
MAX_DOWNLOAD_BYTES = 500 * 1024 * 1024
HANDOFF_ENV = "EARTHDETAIL_UPDATE_HANDOFF"


class UpdateError(RuntimeError):
    """An update could not be safely checked or installed."""


def _version_key(value: str) -> tuple[int, int, int] | None:
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", str(value).strip())
    if not match:
        return None
    return tuple(int(part) for part in match.groups())


def current_version() -> str:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    try:
        value = (root / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        value = "0.0.0"
    return value if _version_key(value) else "0.0.0"


def _state_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
    if base:
        return Path(base) / "EarthDetail"
    return Path.home() / ".earthdetail"


def _state_path() -> Path:
    return _state_dir() / "update-state.json"


def check_latest_release(timeout: int = 12) -> dict[str, Any] | None:
    """Return a newer stable release with a verified-asset descriptor, or None."""
    request = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "EarthDetail-Updater", "Accept": "application/vnd.github+json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            release = json.loads(response.read(2 * 1024 * 1024).decode("utf-8"))
    except Exception as exc:
        raise UpdateError(f"No se pudo consultar GitHub: {exc}") from exc

    if not isinstance(release, dict) or release.get("draft") or release.get("prerelease"):
        return None
    tag = str(release.get("tag_name") or "")
    remote_key = _version_key(tag)
    local_key = _version_key(current_version())
    if remote_key is None or local_key is None or remote_key <= local_key:
        return None

    for asset in release.get("assets") or []:
        if asset.get("name") != ASSET_NAME:
            continue
        url = str(asset.get("browser_download_url") or "")
        digest = str(asset.get("digest") or "")
        size = asset.get("size")
        if (not url.startswith(f"https://github.com/{REPO}/releases/download/")
                or not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", digest)
                or not isinstance(size, int) or size <= 0 or size > MAX_DOWNLOAD_BYTES):
            raise UpdateError("La release no publica un ejecutable con tamaño y SHA-256 verificables.")
        return {"version": tag.lstrip("v"), "url": url, "sha256": digest.split(":", 1)[1].lower(), "size": size}
    raise UpdateError(f"La versión {tag} no contiene el archivo {ASSET_NAME}.")


def download_and_stage(release: dict[str, Any], timeout: int = 60) -> Path:
    """Download, verify size and SHA-256, then atomically stage the executable."""
    version = str(release.get("version") or "")
    if _version_key(version) is None:
        raise UpdateError("Versión de actualización no válida.")
    expected_hash = str(release.get("sha256") or "").lower()
    expected_size = release.get("size")
    url = str(release.get("url") or "")
    if (not re.fullmatch(r"[0-9a-f]{64}", expected_hash)
            or not isinstance(expected_size, int) or not 0 < expected_size <= MAX_DOWNLOAD_BYTES
            or not url.startswith(f"https://github.com/{REPO}/releases/download/")):
        raise UpdateError("Los metadatos de descarga no son válidos.")

    update_dir = _state_dir() / "updates"
    update_dir.mkdir(parents=True, exist_ok=True)
    destination = update_dir / f"EarthDetail-{version}.exe"
    fd, temporary = tempfile.mkstemp(prefix=".earthdetail-update-", suffix=".part", dir=update_dir)
    digest = hashlib.sha256()
    received = 0
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "EarthDetail-Updater"})
        with os.fdopen(fd, "wb") as output, urllib.request.urlopen(request, timeout=timeout) as response:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                received += len(chunk)
                if received > expected_size or received > MAX_DOWNLOAD_BYTES:
                    raise UpdateError("La descarga supera el tamaño publicado por GitHub.")
                digest.update(chunk)
                output.write(chunk)
        if received != expected_size:
            raise UpdateError(f"Descarga incompleta: {received} de {expected_size} bytes.")
        if digest.hexdigest() != expected_hash:
            raise UpdateError("El SHA-256 del ejecutable no coincide con el publicado por GitHub.")
        with open(temporary, "rb") as binary:
            if binary.read(2) != b"MZ":
                raise UpdateError("El archivo descargado no parece ser un ejecutable Windows válido.")
        # Link creation is atomic and fails if another process has already staged
        # this version; unlike os.replace(), it never overwrites an existing EXE.
        try:
            os.link(temporary, destination)
        except FileExistsError as exc:
            raise UpdateError("Esta versión ya está preparada; no se sobrescribirá.") from exc
        os.unlink(temporary)

        state = {"version": version, "executable": str(destination.resolve()), "sha256": expected_hash}
        state_path = _state_path()
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_fd, state_temporary = tempfile.mkstemp(
            prefix=".update-state-", suffix=".tmp", dir=state_path.parent
        )
        try:
            with os.fdopen(state_fd, "w", encoding="utf-8") as state_file:
                json.dump(state, state_file, ensure_ascii=False)
                state_file.flush()
                os.fsync(state_file.fileno())
            os.replace(state_temporary, state_path)
        finally:
            try:
                os.unlink(state_temporary)
            except OSError:
                pass
        return destination
    except UpdateError:
        raise
    except Exception as exc:
        raise UpdateError(f"No se pudo descargar la actualización: {exc}") from exc
    finally:
        try:
            if os.path.exists(temporary):
                os.unlink(temporary)
        except OSError:
            pass


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _staged_descriptor() -> tuple[Path, str] | None:
    """Return (executable_path, version) only when staged EXE is managed and verified."""
    try:
        state = json.loads(_state_path().read_text(encoding="utf-8"))
        if not isinstance(state, dict):
            return None
        version = str(state.get("version") or "")
        if _version_key(version) is None:
            return None
        candidate = Path(state["executable"]).resolve(strict=True)
        managed = (_state_dir() / "updates").resolve()
        if candidate.parent != managed or not candidate.is_file() or candidate.suffix.lower() != ".exe":
            return None
        recorded_hash = state.get("sha256")
        if recorded_hash is not None:
            if not isinstance(recorded_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", recorded_hash.lower()):
                return None
            if _sha256_file(candidate) != recorded_hash.lower():
                return None
        return candidate, version
    except (OSError, ValueError, KeyError, TypeError):
        return None


def staged_executable() -> Path | None:
    """Return the active staged executable only if it remains inside our managed update folder."""
    descriptor = _staged_descriptor()
    return descriptor[0] if descriptor is not None else None


def maybe_handoff() -> bool:
    """When an older shortcut is launched, start the staged executable and let this process exit."""
    if os.name != "nt" or not getattr(sys, "frozen", False) or os.environ.get(HANDOFF_ENV) == "1":
        return False
    descriptor = _staged_descriptor()
    if descriptor is None:
        return False
    candidate, staged_version = descriptor
    staged_key = _version_key(staged_version)
    local_key = _version_key(current_version())
    # Never downgrade a newer manually-launched executable to an older staged update.
    if staged_key is None or (local_key is not None and staged_key <= local_key):
        return False
    running = Path(sys.executable).resolve()
    if candidate == running:
        return False
    env = os.environ.copy()
    env[HANDOFF_ENV] = "1"
    try:
        subprocess.Popen([str(candidate)], cwd=str(candidate.parent), env=env, close_fds=True)
        return True
    except OSError:
        return False
