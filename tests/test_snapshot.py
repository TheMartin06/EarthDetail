from __future__ import annotations

import json

import pytest

from earthdetail.manifest import read_manifest, verify_source
from earthdetail.osm import OSMDiscovery
from earthdetail.snapshot import save_osm_snapshot


def sample_discovery():
    return OSMDiscovery(
        endpoint="https://overpass-api.de/api/interpreter",
        osm_base_timestamp="2026-12-20T00:00:00Z",
        element_count=1, node_count=1, way_count=0, relation_count=0,
        buildings=0, roads=0, paths=0, water_features=0,
        raw={"elements": [{"type": "node", "id": 123}]},
    )


def test_save_osm_snapshot_writes_raw_data_and_verifiable_manifest(tmp_path):
    source, manifest_path = save_osm_snapshot(
        sample_discovery(), tmp_path, zone_id="azabal-core",
        bounds=(-6.32, 40.28, -6.28, 40.32),
    )
    assert json.loads(source.read_text(encoding="utf-8"))["elements"][0]["id"] == 123
    manifest = read_manifest(manifest_path)
    assert manifest.provider == "OpenStreetMap contributors"
    assert manifest.licence == "ODbL 1.0"
    assert manifest.source_crs == "EPSG:4326"
    assert manifest.zone_id == "azabal-core"
    assert verify_source(manifest, source)


def test_save_osm_snapshot_rejects_unsafe_zone_id(tmp_path):
    with pytest.raises(ValueError):
        save_osm_snapshot(
            sample_discovery(), tmp_path, zone_id="../outside",
            bounds=(-6.32, 40.28, -6.28, 40.32),
        )
