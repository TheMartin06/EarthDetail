import json

from earthdetail import cli


def test_catastro_export_geojson_cli(monkeypatch, tmp_path, capsys):
    source = tmp_path / "buildings.gml"
    source.write_text("<FeatureCollection/>", encoding="utf-8")
    output = tmp_path / "processed" / "buildings.geojson"
    manifest = output.with_name("buildings.manifest.json")

    def fake_export(actual_source, actual_output):
        assert actual_source == source
        assert actual_output == output
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text('{"type":"FeatureCollection","features":[]}', encoding="utf-8")
        manifest.write_text("{}", encoding="utf-8")
        return output, manifest, 14, "c" * 64

    monkeypatch.setattr(cli, "export_catastro_geojson", fake_export)
    monkeypatch.setattr("sys.argv", [
        "earthdetail", "catastro", "export-geojson", str(source), "--output", str(output),
    ])

    assert cli.main() == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["features"] == 14
    assert payload["raw_source_preserved"] is True
    assert payload["provenance_verified"] is True
    assert payload["sha256"] == "c" * 64
