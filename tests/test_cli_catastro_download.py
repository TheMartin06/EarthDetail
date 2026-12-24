import json

from earthdetail import cli
from earthdetail.zones import ZoneRecord, ZoneRegistry


def test_catastro_download_uses_saved_zone_and_infers_utm(monkeypatch, tmp_path, capsys):
    registry_path = tmp_path / "zones.json"
    registry = ZoneRegistry(registry_path)
    registry.upsert(ZoneRecord("azabal", "Azabal", (-6.21, 40.20, -6.20, 40.21)))

    calls = {}
    def fake_download(theme, bounds, destination, *, zone_id, epsg, timeout):
        calls.update(theme=theme, bounds=bounds, destination=destination,
                     zone_id=zone_id, epsg=epsg, timeout=timeout)
        manifest = tmp_path / "buildings.manifest.json"
        return destination, manifest, 18, "b" * 64

    monkeypatch.setattr(cli, "download_catastro_gml", fake_download)
    output = tmp_path / "buildings.gml"
    monkeypatch.setattr("sys.argv", [
        "earthdetail", "catastro", "download", "buildings",
        "--registry", str(registry_path), "--zone", "azabal", "--output", str(output),
    ])

    assert cli.main() == 0
    payload = json.loads(capsys.readouterr().out)
    assert calls["epsg"] == 25829
    assert calls["zone_id"] == "azabal"
    assert payload["features"] == 18
    assert payload["raw_gml_preserved"] is True


def test_catastro_download_rejects_unknown_zone(monkeypatch, tmp_path):
    registry_path = tmp_path / "zones.json"
    ZoneRegistry(registry_path)
    monkeypatch.setattr("sys.argv", [
        "earthdetail", "catastro", "download", "buildings",
        "--registry", str(registry_path), "--zone", "missing",
        "--output", str(tmp_path / "x.gml"),
    ])
    try:
        cli.main()
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("Expected unknown zone to be rejected")
