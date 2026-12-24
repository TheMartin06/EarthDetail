import json
import sys
from pathlib import Path

from earthdetail import cli
from earthdetail.overture import OvertureAcquisition, OvertureRelease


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
    monkeypatch.setattr(sys, "argv", [
        "earthdetail", "overture", "download", "building",
        "--zone", "azabal",
        "--bounds", "-6.2,40.2,-6.1,40.3",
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


def test_overture_download_rejects_bad_bounds(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", [
        "earthdetail", "overture", "download", "building",
        "--zone", "azabal", "--bounds", "bad,bounds",
        "--output", "out.parquet",
    ])
    try:
        cli.main()
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("CLI should reject malformed bounds")
    assert "--bounds" in capsys.readouterr().err
