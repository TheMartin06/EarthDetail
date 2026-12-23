import hashlib
import json

import pytest

from earthdetail.cli import main
from earthdetail.manifest import DatasetManifest, write_manifest
from datetime import date


def test_hash_command_prints_sha256(monkeypatch, tmp_path, capsys):
    source = tmp_path / "source.bin"
    source.write_bytes(b"earthdetail")
    monkeypatch.setattr("sys.argv", ["earthdetail", "hash", str(source)])
    assert main() == 0
    assert capsys.readouterr().out.strip() == hashlib.sha256(b"earthdetail").hexdigest()


def test_manifest_verify_command_accepts_matching_file(monkeypatch, tmp_path, capsys):
    source = tmp_path / "source.bin"
    source.write_bytes(b"verified source")
    manifest = DatasetManifest(
        dataset_id="dataset-1",
        provider="Example provider",
        product="Example product",
        source_url=None,
        licence="unknown",
        attribution=None,
        acquired_on=date(2026, 12, 1),
        source_crs=None,
        coverage=None,
        sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
    )
    manifest_path = tmp_path / "manifest.json"
    write_manifest(manifest, manifest_path)
    monkeypatch.setattr(
        "sys.argv",
        ["earthdetail", "manifest", "verify", str(manifest_path), str(source)],
    )
    assert main() == 0
    assert "Verified:" in capsys.readouterr().out


def test_manifest_verify_command_returns_error_for_changed_file(
    monkeypatch, tmp_path, capsys
):
    source = tmp_path / "source.bin"
    source.write_bytes(b"changed")
    manifest = DatasetManifest(
        dataset_id="dataset-2",
        provider="Example provider",
        product="Example product",
        source_url=None,
        licence="unknown",
        attribution=None,
        acquired_on=date(2026, 12, 1),
        source_crs=None,
        coverage=None,
        sha256="a" * 64,
    )
    manifest_path = tmp_path / "manifest.json"
    write_manifest(manifest, manifest_path)
    monkeypatch.setattr(
        "sys.argv",
        ["earthdetail", "manifest", "verify", str(manifest_path), str(source)],
    )
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
    assert "checksum mismatch" in capsys.readouterr().err


def test_manifest_show_command_prints_json(monkeypatch, tmp_path, capsys):
    source = tmp_path / "source.bin"
    source.write_bytes(b"manifest display")
    manifest = DatasetManifest(
        dataset_id="dataset-3",
        provider="Example provider",
        product="Example product",
        source_url=None,
        licence="unknown",
        attribution=None,
        acquired_on=date(2026, 12, 1),
        source_crs=None,
        coverage=None,
        sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
    )
    manifest_path = tmp_path / "manifest.json"
    write_manifest(manifest, manifest_path)
    monkeypatch.setattr(
        "sys.argv", ["earthdetail", "manifest", "show", str(manifest_path)]
    )
    assert main() == 0
    assert json.loads(capsys.readouterr().out)["dataset_id"] == "dataset-3"
