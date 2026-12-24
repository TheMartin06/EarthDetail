import json
import sys

from earthdetail import cli
from earthdetail.pnoa_records import PNOAFileRecord


def test_pnoa_inspect_record_command(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", [
        "earthdetail", "pnoa", "inspect-record", "--record-id", "11547121",
    ])
    monkeypatch.setattr(
        cli, "inspect_pnoa_record",
        lambda record_id, timeout: PNOAFileRecord(
            record_id, "Ortofotos PNOA Máxima Actualidad",
            "PNOA_MA_HU29.TIF", "09/2023", "0,15 M", 351.89, "COG",
            "ETRS89 / UTM", "One MTN25 sheet",
            "https://centrodedescargas.cnig.es/CentroDescargas/detalleArchivo?sec=11547121",
        ),
    )
    assert cli.main() == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["record_id"] == 11547121
    assert payload["filename"].endswith(".TIF")
    assert payload["direct_download_url"] is None
    assert payload["capability"] == "metadata_discovered"
