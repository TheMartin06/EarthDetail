import json
import sys

from earthdetail import cli
from earthdetail.catastro import WFSCapabilities, WFSFeatureType


def test_catastro_inspect_command_reports_metadata_without_claiming_download(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["earthdetail", "catastro", "inspect", "buildings"])
    monkeypatch.setattr(cli, "inspect_catastro_wfs", lambda theme, timeout: WFSCapabilities(
        theme=theme, endpoint="https://example.test/wfs", version="2.0.0",
        title="Buildings", feature_types=(WFSFeatureType("BU.Building", "Building"),),
        operations=("GetCapabilities", "GetFeature"), output_formats=("application/gml+xml",),
    ))
    assert cli.main() == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["theme"] == "buildings"
    assert payload["capability"] == "discovered"
    assert payload["download_implemented"] is False
    assert payload["read_only"] is True
    assert payload["feature_types"][0]["name"] == "BU.Building"
