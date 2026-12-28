import json
import pytest

from earthdetail.zones import ZoneRecord, ZoneRegistry


def record(zone_id, name, status="planned"):
    return ZoneRecord(zone_id, name, (-6.31, 40.29, -6.29, 40.31), status)


def test_registry_preserves_previously_completed_zones(tmp_path):
    registry = ZoneRegistry(tmp_path / "project" / "zones.json")
    registry.upsert(record("azabal-centre", "Azabal centre", "reviewed"))
    registry.upsert(record("azabal-north", "Azabal north", "analysed"))
    registry.upsert(record("azabal-north", "Azabal north", "reviewed"))
    zones = {item.zone_id: item for item in registry.list()}
    assert set(zones) == {"azabal-centre", "azabal-north"}
    assert zones["azabal-centre"].status == "reviewed"
    assert zones["azabal-north"].status == "reviewed"


def test_missing_registry_is_empty(tmp_path):
    assert ZoneRegistry(tmp_path / "missing.json").list() == ()


def test_invalid_bounds_are_rejected():
    with pytest.raises(ValueError, match="positive width"):
        ZoneRecord("bad", "Bad zone", (2, 1, 1, 2))


def test_invalid_status_is_rejected():
    with pytest.raises(ValueError, match="status"):
        record("zone", "Zone", "uploaded-to-osm")


def test_corrupt_registry_is_reported(tmp_path):
    path = tmp_path / "zones.json"
    path.write_text("{", encoding="utf-8")
    with pytest.raises(ValueError, match="Cannot read"):
        ZoneRegistry(path).list()


def test_registry_round_trip(tmp_path):
    registry = ZoneRegistry(tmp_path / "zones.json")
    registry.upsert(record("azabal", "Azabal", "acquired"))
    saved = json.loads(registry.path.read_text(encoding="utf-8"))
    assert saved["schema_version"] == 1
    assert saved["zones"][0]["status"] == "acquired"
    assert registry.list()[0].zone_id == "azabal"


def test_unsafe_zone_id_and_non_finite_bounds_are_rejected():
    with pytest.raises(ValueError, match="safe identifier"):
        record("../escape", "Escape")
    with pytest.raises(ValueError, match="finite numbers"):
        ZoneRecord("nan-zone", "NaN", (float("nan"), 40.0, -6.0, 41.0))
    with pytest.raises(ValueError, match="finite numbers"):
        ZoneRecord("bool-zone", "Bool", (False, 40.0, 1.0, 41.0))
