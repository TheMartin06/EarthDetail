import hashlib
import io

import pytest

from earthdetail import updater
from earthdetail.updater import UpdateError, _version_key, download_and_stage


def test_version_key_accepts_semver_triplet():
    assert _version_key("v0.1.2") == (0, 1, 2)
    assert _version_key("1.12.0") == (1, 12, 0)


def test_version_key_rejects_unexpected_versions():
    assert _version_key("latest") is None
    assert _version_key("1.2") is None
    assert _version_key("1.2.3-beta") is None


class FakeResponse:
    def __init__(self, payload: bytes):
        self.payload = io.BytesIO(payload)

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, size=-1):
        return self.payload.read(size)


def valid_release(payload: bytes) -> dict:
    return {
        "version": "0.2.0",
        "url": "https://github.com/TheMartin06/EarthDetail/releases/download/v0.2.0/EarthDetail-Windows-x64.exe",
        "sha256": hashlib.sha256(payload).hexdigest(),
        "size": len(payload),
    }


def test_download_and_stage_verifies_and_atomically_stages_executable(
    monkeypatch, tmp_path
):
    payload = b"MZ" + b"test executable bytes"
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(
        updater.urllib.request, "urlopen", lambda *_args, **_kwargs: FakeResponse(payload)
    )

    result = download_and_stage(valid_release(payload))

    assert result.read_bytes() == payload
    assert result.parent == tmp_path / "EarthDetail" / "updates"
    state = (tmp_path / "EarthDetail" / "update-state.json").read_text(
        encoding="utf-8"
    )
    assert '"version": "0.2.0"' in state


def test_download_and_stage_rejects_hash_mismatch(monkeypatch, tmp_path):
    payload = b"MZ" + b"tampered executable"
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(
        updater.urllib.request, "urlopen", lambda *_args, **_kwargs: FakeResponse(payload)
    )
    release = valid_release(payload)
    release["sha256"] = "0" * 64

    with pytest.raises(UpdateError, match="SHA-256"):
        download_and_stage(release)

    update_dir = tmp_path / "EarthDetail" / "updates"
    assert not list(update_dir.glob("*.exe"))
    assert not list(update_dir.glob("*.part"))


def test_download_and_stage_rejects_non_executable(monkeypatch, tmp_path):
    payload = b"not a windows executable"
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(
        updater.urllib.request, "urlopen", lambda *_args, **_kwargs: FakeResponse(payload)
    )

    with pytest.raises(UpdateError, match="Windows"):
        download_and_stage(valid_release(payload))

    update_dir = tmp_path / "EarthDetail" / "updates"
    assert not list(update_dir.glob("*.exe"))


def test_download_and_stage_rejects_untrusted_release_url(tmp_path):
    payload = b"MZ" + b"test"
    release = valid_release(payload)
    release["url"] = "https://example.com/EarthDetail-Windows-x64.exe"

    with pytest.raises(UpdateError, match="metadatos"):
        download_and_stage(release)



def test_download_and_stage_does_not_overwrite_concurrent_executable(
    monkeypatch, tmp_path
):
    payload = b"MZ" + b"verified executable"
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(
        updater.urllib.request, "urlopen", lambda *_args, **_kwargs: FakeResponse(payload)
    )
    release = valid_release(payload)
    destination = tmp_path / "EarthDetail" / "updates" / "EarthDetail-0.2.0.exe"
    original_link = updater.os.link

    def create_racing_destination(source, target):
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(b"concurrent file")
        return original_link(source, target)

    monkeypatch.setattr(updater.os, "link", create_racing_destination)

    with pytest.raises(UpdateError, match="ya está preparada"):
        download_and_stage(release)

    assert destination.read_bytes() == b"concurrent file"
    assert not list(destination.parent.glob("*.part"))
    assert not (tmp_path / "EarthDetail" / "update-state.json").exists()


def test_staged_executable_rejects_tampered_binary_hash(monkeypatch, tmp_path):
    payload = b"MZ" + b"original binary"
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(
        updater.urllib.request, "urlopen", lambda *_args, **_kwargs: FakeResponse(payload)
    )
    staged = download_and_stage(valid_release(payload))
    assert updater.staged_executable() == staged.resolve()
    staged.write_bytes(b"MZ" + b"tampered binary")
    assert updater.staged_executable() is None


def test_maybe_handoff_refuses_to_downgrade_newer_executable(monkeypatch, tmp_path):
    payload = b"MZ" + b"older staged binary"
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(
        updater.urllib.request, "urlopen", lambda *_args, **_kwargs: FakeResponse(payload)
    )
    staged = download_and_stage(valid_release(payload))
    launched = []
    monkeypatch.setattr(updater, "Path", type(tmp_path))
    monkeypatch.setattr(updater.os, "name", "nt")
    monkeypatch.setattr(updater.sys, "frozen", True, raising=False)
    monkeypatch.setattr(updater.subprocess, "Popen", lambda *args, **kwargs: launched.append(args))

    # Running 0.3.0 must NOT hand off to staged 0.2.0
    monkeypatch.setattr(updater, "current_version", lambda: "0.3.0")
    assert updater.maybe_handoff() is False
    assert launched == []

    # Running 0.1.0 SHOULD hand off to verified staged 0.2.0
    monkeypatch.setattr(updater, "current_version", lambda: "0.1.0")
    assert updater.maybe_handoff() is True
    assert launched == [([str(staged.resolve())],)]
