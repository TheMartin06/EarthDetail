from __future__ import annotations

import json

from earthdetail import cli


def test_zone_cli_add_and_list_preserves_existing_zones(tmp_path, monkeypatch, capsys):
    registry = tmp_path / "project" / "zones.json"
    monkeypatch.setattr("sys.argv", [
        "earthdetail", "zones", "--registry", str(registry), "add",
        "azabal-core", "Azabal core", "-6.32", "40.28", "-6.28", "40.32",
    ])
    assert cli.main() == 0
    assert "Saved zone: azabal-core" in capsys.readouterr().out

    monkeypatch.setattr("sys.argv", [
        "earthdetail", "zones", "--registry", str(registry), "add",
        "azabal-west", "Azabal west", "-6.34", "40.28", "-6.32", "40.32",
    ])
    assert cli.main() == 0
    capsys.readouterr()

    monkeypatch.setattr("sys.argv", [
        "earthdetail", "zones", "--registry", str(registry), "list",
    ])
    assert cli.main() == 0
    zones = json.loads(capsys.readouterr().out)
    assert [zone["zone_id"] for zone in zones] == ["azabal-core", "azabal-west"]
    assert zones[0]["bounds"] == [-6.32, 40.28, -6.28, 40.32]


def test_zone_cli_rejects_invalid_bounds(tmp_path, monkeypatch):
    monkeypatch.setattr("sys.argv", [
        "earthdetail", "zones", "--registry", str(tmp_path / "zones.json"), "add",
        "bad", "Bad zone", "10", "20", "5", "30",
    ])
    try:
        cli.main()
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("Invalid bounds should be rejected")
