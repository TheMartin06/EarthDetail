import json

from earthdetail.cli import main


def write_fc(path, prop, value, fid):
    path.write_text(json.dumps({
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "id": fid,
            "properties": {prop: value},
            "geometry": {"type": "Polygon", "coordinates": []},
        }],
    }), encoding="utf-8")
    return path


def test_cli_reconcile_reports_explicit_cross_source_match(tmp_path, capsys, monkeypatch):
    left = write_fc(tmp_path / "left.geojson", "refcat", "ABC-123", "cat-1")
    right = write_fc(tmp_path / "right.geojson", "cadastral_ref", "ABC-123", "other-9")
    monkeypatch.setattr("sys.argv", [
        "earthdetail", "reconcile", "run", str(left), str(right),
        "--left-name", "Catastro", "--right-name", "Other",
        "--left-id-property", "refcat", "--right-id-property", "cadastral_ref",
        "--namespace", "es-catastro-reference",
    ])
    assert main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["method"] == "explicit_identifier_only"
    assert len(result["matched_groups"]) == 1
    assert result["matched_groups"][0]["identifier"] == "ABC-123"
    assert result["matched_groups"][0]["members"][0]["source"] == "Catastro"


def test_cli_reconcile_uses_operator_declared_shared_namespace(tmp_path, capsys, monkeypatch):
    left = write_fc(tmp_path / "left.geojson", "id", "123", "a")
    right = write_fc(tmp_path / "right.geojson", "id", "123", "b")
    monkeypatch.setattr("sys.argv", [
        "earthdetail", "reconcile", "run", str(left), str(right),
        "--left-name", "A", "--right-name", "B",
        "--left-id-property", "id", "--right-id-property", "id",
        "--namespace", "explicit-shared-namespace",
    ])
    assert main() == 0
    result = json.loads(capsys.readouterr().out)
    assert len(result["matched_groups"]) == 1
    assert result["matched_groups"][0]["identifier"] == "123"
