import json
import sys

from earthdetail import cli


def _collection(identifier, west=0.0):
    return {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "id": identifier,
            "properties": {"building": "yes"},
            "geometry": {"type": "Polygon", "coordinates": [[
                [west, 0], [west + 1, 0], [west + 1, 1],
                [west, 1], [west, 0]
            ]]},
        }],
    }


def _inputs(tmp_path):
    left = tmp_path / "left.geojson"
    right = tmp_path / "right.geojson"
    left.write_text(json.dumps(_collection("left")), encoding="utf-8")
    right.write_text(json.dumps(_collection("right")), encoding="utf-8")
    return left, right


def test_compare_defaults_to_json_and_writes_report(tmp_path, monkeypatch, capsys):
    left, right = _inputs(tmp_path)
    report = tmp_path / "comparison.json"
    monkeypatch.setattr(sys, "argv", [
        "earthdetail", "compare", str(left), str(right), "--report", str(report)
    ])
    assert cli.main() == 0
    stdout = json.loads(capsys.readouterr().out)
    saved = json.loads(report.read_text(encoding="utf-8"))
    assert stdout == saved
    assert "exact_matches" in saved
    assert "limitations" in saved


def test_compare_markdown_format_writes_markdown_report(tmp_path, monkeypatch, capsys):
    left, right = _inputs(tmp_path)
    report = tmp_path / "comparison.md"
    monkeypatch.setattr(sys, "argv", [
        "earthdetail", "compare", str(left), str(right),
        "--format", "markdown", "--report", str(report)
    ])
    assert cli.main() == 0
    stdout = capsys.readouterr().out
    saved = report.read_text(encoding="utf-8")
    assert stdout == saved
    assert "# Cross-source comparison" in saved
    assert "left.geojson" in saved and "right.geojson" in saved
