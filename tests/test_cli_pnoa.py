import json
import sys

from earthdetail import cli
from earthdetail.mtn_grid import MTN25Discovery, MTN25Sheet
from earthdetail.zones import ZoneRecord, ZoneRegistry


def test_pnoa_sheets_uses_saved_zone_and_exports_manifest(monkeypatch, tmp_path, capsys):
    registry = tmp_path / "zones.json"
    ZoneRegistry(registry).upsert(
        ZoneRecord("azabal", "Azabal", (-6.31, 40.28, -6.29, 40.31))
    )
    grid = tmp_path / "CUADRICULAS.zip"
    grid.write_bytes(b"official grid archive")
    output = tmp_path / "processed" / "azabal-mtn25.geojson"
    manifest = output.with_name("azabal-mtn25.manifest.json")

    def fake_discover(source, bounds, destination, *, layer=None):
        assert source == grid
        assert bounds.to_dict() == {
            "west": -6.31, "south": 40.28, "east": -6.29, "north": 40.31,
        }
        assert layer is None
        return MTN25Discovery(
            grid, output, manifest,
            (MTN25Sheet("mtn25_actual.shp", {"HOJA": "0575-2"}, (-6.4, 40.2, -6.2, 40.4)),),
            "d" * 64,
        )

    monkeypatch.setattr(cli, "discover_mtn25_sheets", fake_discover)
    monkeypatch.setattr(sys, "argv", [
        "earthdetail", "pnoa", "sheets",
        "--registry", str(registry), "--zone", "azabal",
        "--grid", str(grid), "--output", str(output),
    ])
    assert cli.main() == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["zone"] == "azabal"
    assert payload["count"] == 1
    assert payload["intersecting_sheets"][0]["properties"]["HOJA"] == "0575-2"
    assert payload["download_links_resolved"] is False
    assert payload["source_preserved"] is True


def test_pnoa_sheets_rejects_unknown_zone(monkeypatch, tmp_path, capsys):
    registry = tmp_path / "zones.json"
    ZoneRegistry(registry).upsert(
        ZoneRecord("other", "Other", (-6.31, 40.28, -6.29, 40.31))
    )
    monkeypatch.setattr(sys, "argv", [
        "earthdetail", "pnoa", "sheets", "--registry", str(registry),
        "--zone", "azabal", "--grid", str(tmp_path / "grid.zip"),
        "--output", str(tmp_path / "out.geojson"),
    ])
    try:
        cli.main()
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("CLI should reject an unknown saved zone")
    assert "Unknown project zone" in capsys.readouterr().err
