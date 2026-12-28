import json

from earthdetail.cli import main


def test_inventory_cli_reports_selected_zone(tmp_path, monkeypatch, capsys):
    registry = tmp_path / "zones.json"
    registry.parent.mkdir(exist_ok=True)
    registry.write_text(json.dumps({"schema_version": 1, "zones": [
        {"zone_id": "azabal", "name": "Azabal", "bounds": [-6.31, 40.29, -6.29, 40.31],
         "status": "planned", "notes": "", "updated_at": ""}
    ]}), encoding="utf-8")
    data = tmp_path / "data"
    data.mkdir()
    (data / "building.geojson").write_text(json.dumps({
        "type": "FeatureCollection",
        "features": [{"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": []}}],
    }), encoding="utf-8")
    monkeypatch.setattr("sys.argv", [
        "earthdetail", "inventory", "--registry", str(registry), "--zone", "azabal",
        "--data-dir", str(data),
    ])
    assert main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["zone_id"] == "azabal"
    assert result["coverage_claim"] is False
    assert result["summary"]["files"] == 1
    assert result["summary"]["unassigned"] == 1


def test_inventory_cli_refuses_unknown_zone(tmp_path, monkeypatch):
    registry = tmp_path / "zones.json"
    registry.write_text(json.dumps({"schema_version": 1, "zones": []}), encoding="utf-8")
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setattr("sys.argv", [
        "earthdetail", "inventory", "--registry", str(registry), "--zone", "missing",
        "--data-dir", str(data),
    ])
    try:
        main()
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("unknown zone should fail")


def test_inventory_cli_refuses_report_overwrite(tmp_path, monkeypatch):
    registry = tmp_path / "zones.json"
    registry.write_text(json.dumps({"schema_version": 1, "zones": [
        {"zone_id": "azabal", "name": "Azabal", "bounds": [-6.31, 40.29, -6.29, 40.31],
         "status": "planned", "notes": "", "updated_at": ""}
    ]}), encoding="utf-8")
    data = tmp_path / "data"
    data.mkdir()
    output = tmp_path / "report.json"
    output.write_text("keep", encoding="utf-8")
    monkeypatch.setattr("sys.argv", [
        "earthdetail", "inventory", "--registry", str(registry), "--zone", "azabal",
        "--data-dir", str(data), "--output", str(output),
    ])
    try:
        main()
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("existing report should not be overwritten")
    assert output.read_text(encoding="utf-8") == "keep"


def test_inventory_cli_writes_valid_json_report_to_new_output(tmp_path, monkeypatch, capsys):
    registry = tmp_path / "zones.json"
    registry.write_text(json.dumps({"schema_version": 1, "zones": [
        {"zone_id": "azabal", "name": "Azabal", "bounds": [-6.31, 40.29, -6.29, 40.31],
         "status": "planned", "notes": "", "updated_at": ""}
    ]}), encoding="utf-8")
    data = tmp_path / "data"
    data.mkdir()
    output = tmp_path / "reports" / "inventory.json"
    monkeypatch.setattr("sys.argv", [
        "earthdetail", "inventory", "--registry", str(registry), "--zone", "azabal",
        "--data-dir", str(data), "--output", str(output),
    ])
    assert main() == 0
    capsys.readouterr()
    raw = output.read_text(encoding="utf-8")
    assert not raw.endswith("\\n")
    parsed = json.loads(raw)
    assert parsed["zone_id"] == "azabal"
