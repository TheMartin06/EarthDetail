import json
import sys
from pathlib import Path

from earthdetail import cli
from earthdetail.overture import OvertureAcquisition, OvertureRelease
from earthdetail.zones import ZoneRecord, ZoneRegistry


def test_overture_latest_command(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["earthdetail", "overture", "latest"])
    monkeypatch.setattr(
        cli, "discover_latest_release",
        lambda: OvertureRelease("2026-12-16.0"),
    )
    assert cli.main() == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["release"] == "2026-12-16.0"
    assert payload["capability"] == "discovered"


def test_overture_download_command(monkeypatch, tmp_path, capsys):
    output = tmp_path / "buildings.parquet"
    manifest = tmp_path / "buildings.manifest.json"
    registry_path = tmp_path / "zones.json"
    ZoneRegistry(registry_path).upsert(
        ZoneRecord("azabal", "Azabal", (-6.2, 40.2, -6.1, 40.3))
    )
    monkeypatch.setattr(sys, "argv", [
        "earthdetail", "overture", "download", "building",
        "--registry", str(registry_path),
        "--zone", "azabal",
        "--output", str(output),
    ])

    def fake_download(feature_type, bounds, destination, *, zone_id):
        assert feature_type == "building"
        assert zone_id == "azabal"
        assert bounds.to_dict() == {
            "west": -6.2, "south": 40.2, "east": -6.1, "north": 40.3
        }
        return OvertureAcquisition(
            data_path=output, manifest_path=manifest, release_id="2026-12-16.0",
            feature_type="building", sha256="a" * 64, size_bytes=123,
        )

    monkeypatch.setattr(cli, "download_overture", fake_download)
    assert cli.main() == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["release"] == "2026-12-16.0"
    assert payload["size_bytes"] == 123


def test_overture_download_rejects_unknown_saved_zone(monkeypatch, tmp_path, capsys):
    registry_path = tmp_path / "zones.json"
    ZoneRegistry(registry_path).upsert(
        ZoneRecord("other", "Other", (-6.2, 40.2, -6.1, 40.3))
    )
    monkeypatch.setattr(sys, "argv", [
        "earthdetail", "overture", "download", "building",
        "--registry", str(registry_path),
        "--zone", "azabal",
        "--output", str(tmp_path / "out.parquet"),
    ])
    try:
        cli.main()
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("CLI should reject an unknown saved zone")
    assert "Unknown project zone" in capsys.readouterr().err



def test_overture_export_geojson_command(monkeypatch, tmp_path, capsys):
    source = tmp_path / "source.parquet"
    output = tmp_path / "processed.geojson"
    manifest = tmp_path / "processed.manifest.json"
    source.write_bytes(b"PAR1")
    monkeypatch.setattr(sys, "argv", [
        "earthdetail", "overture", "export-geojson", str(source),
        "--output", str(output),
    ])

    def fake_export(actual_source, actual_output):
        assert actual_source == source
        assert actual_output == output
        return output, manifest, 42, "b" * 64

    monkeypatch.setattr(cli, "export_overture_geojson", fake_export)
    assert cli.main() == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["features"] == 42
    assert payload["raw_source_preserved"] is True
