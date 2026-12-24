import json
from pathlib import Path

import pytest

from earthdetail.pnoa_cache import save_wms_image
from earthdetail.wms import WMSMapImage


def sample_image():
    return WMSMapImage(
        b"\x89PNG\r\n\x1a\n" + b"fake-png-payload",
        "image/png", (-6.2, 40.1, -6.0, 40.3), 200, 100, "pnoa:current",
    )


def test_save_wms_image_writes_worldfile_and_manifest(tmp_path):
    image = sample_image()
    png, world, manifest_path, digest = save_wms_image(
        image, tmp_path / "pnoa.png",
        endpoint="https://example.invalid/wms",
        attribution="© IGN / PNOA",
        licence="Consult current IGN service terms",
    )
    assert png.read_bytes() == image.image_bytes
    assert world.is_file()
    values = [float(value) for value in world.read_text(encoding="ascii").splitlines()]
    assert values == pytest.approx([0.001, 0, 0, -0.002, -6.1995, 40.299])
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["sha256"] == digest
    assert manifest["source_crs"] == "CRS:84 / EPSG:4326"
    assert manifest["attribution"] == "© IGN / PNOA"


def test_save_wms_image_refuses_overwrite(tmp_path):
    target = tmp_path / "pnoa.png"
    target.write_bytes(b"keep")
    with pytest.raises(FileExistsError):
        save_wms_image(
            sample_image(), target,
            endpoint="https://example.invalid/wms",
            attribution="IGN", licence="Check terms",
        )
    assert target.read_bytes() == b"keep"


def test_save_wms_image_requires_attribution_and_https(tmp_path):
    with pytest.raises(ValueError, match="attribution"):
        save_wms_image(
            sample_image(), tmp_path / "pnoa.png",
            endpoint="https://example.invalid/wms", attribution=" ", licence="terms",
        )
    with pytest.raises(ValueError, match="HTTPS"):
        save_wms_image(
            sample_image(), tmp_path / "pnoa.png",
            endpoint="http://example.invalid/wms", attribution="IGN", licence="terms",
        )


def test_save_wms_image_rejects_existing_sidecar(tmp_path):
    (tmp_path / "pnoa.pgw").write_text("keep", encoding="ascii")
    with pytest.raises(FileExistsError):
        save_wms_image(
            sample_image(), tmp_path / "pnoa.png",
            endpoint="https://example.invalid/wms",
            attribution="IGN", licence="terms",
        )
    assert (tmp_path / "pnoa.pgw").read_text(encoding="ascii") == "keep"
