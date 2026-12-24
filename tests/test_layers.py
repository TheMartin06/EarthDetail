import json
import pytest

from earthdetail.layers import LayerRecord, LayerRegistry


def layer(layer_id, order=0, visible=True):
    return LayerRecord(
        layer_id=layer_id,
        name=f"Layer {layer_id}",
        source_type="geojson",
        source_path=f"/data/{layer_id}.geojson",
        visible=visible,
        opacity=0.75,
        order=order,
        metadata={"provider": "test", "licence": "CC0"},
    )


def test_registry_round_trip_and_order(tmp_path):
    registry = LayerRegistry(tmp_path / "project" / "layers.json")
    registry.upsert(layer("roads", order=2))
    registry.upsert(layer("buildings", order=1))
    records = registry.list()
    assert [item.layer_id for item in records] == ["buildings", "roads"]
    assert records[1].metadata["provider"] == "test"
    payload = json.loads(registry.path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == 1


def test_upsert_preserves_other_layers_and_replaces_same_id(tmp_path):
    registry = LayerRegistry(tmp_path / "layers.json")
    registry.upsert(layer("roads"))
    registry.upsert(layer("water"))
    registry.upsert(LayerRecord("roads", "Updated roads", "geojson", "/new/roads.geojson"))
    records = {item.layer_id: item for item in registry.list()}
    assert set(records) == {"roads", "water"}
    assert records["roads"].name == "Updated roads"


def test_visibility_update_preserves_metadata(tmp_path):
    registry = LayerRegistry(tmp_path / "layers.json")
    registry.upsert(layer("buildings"))
    registry.set_visibility("buildings", False)
    saved = registry.list()[0]
    assert saved.visible is False
    assert saved.opacity == 0.75
    assert saved.metadata["licence"] == "CC0"


def test_remove_only_selected_layer(tmp_path):
    registry = LayerRegistry(tmp_path / "layers.json")
    registry.upsert(layer("roads"))
    registry.upsert(layer("water"))
    registry.remove("roads")
    assert [item.layer_id for item in registry.list()] == ["water"]


@pytest.mark.parametrize("kwargs", [
    {"opacity": -0.1},
    {"opacity": 1.1},
    {"opacity": float("nan")},
    {"order": -1},
    {"visible": "yes"},
    {"metadata": {"bad": object()}},
])
def test_invalid_layer_fields_are_rejected(kwargs):
    values = dict(layer_id="roads", name="Roads", source_type="geojson", source_path="roads.geojson")
    values.update(kwargs)
    with pytest.raises(ValueError):
        LayerRecord(**values)


def test_missing_registry_is_empty(tmp_path):
    assert LayerRegistry(tmp_path / "missing.json").list() == ()


def test_corrupt_registry_is_reported(tmp_path):
    path = tmp_path / "layers.json"
    path.write_text("{", encoding="utf-8")
    with pytest.raises(ValueError, match="Cannot read"):
        LayerRegistry(path).list()


def test_unknown_visibility_or_remove_id_is_rejected(tmp_path):
    registry = LayerRegistry(tmp_path / "layers.json")
    with pytest.raises(KeyError):
        registry.set_visibility("missing", True)
    with pytest.raises(KeyError):
        registry.remove("missing")



def test_opacity_update_and_move_preserve_layer_metadata(tmp_path):
    registry = LayerRegistry(tmp_path / "layers.json")
    registry.upsert(layer("roads", order=0))
    registry.upsert(layer("buildings", order=1))
    registry.set_opacity("roads", 0.35)
    registry.move("buildings", -1)
    records = registry.list()
    assert [item.layer_id for item in records] == ["buildings", "roads"]
    saved_roads = next(item for item in records if item.layer_id == "roads")
    assert saved_roads.opacity == 0.35
    assert saved_roads.metadata["licence"] == "CC0"


def test_move_rejects_invalid_direction_and_unknown_layer(tmp_path):
    registry = LayerRegistry(tmp_path / "layers.json")
    registry.upsert(layer("roads"))
    with pytest.raises(ValueError):
        registry.move("roads", 0)
    with pytest.raises(KeyError):
        registry.move("missing", 1)


def test_opacity_rejects_invalid_values(tmp_path):
    registry = LayerRegistry(tmp_path / "layers.json")
    registry.upsert(layer("roads"))
    with pytest.raises(ValueError):
        registry.set_opacity("roads", float("nan"))
    with pytest.raises(KeyError):
        registry.set_opacity("missing", 0.5)
