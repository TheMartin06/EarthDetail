import pytest

from earthdetail.area import AreaOfInterest, BoundingBox


def test_bounding_boxes_intersect():
    a = BoundingBox(-6.31, 40.29, -6.29, 40.31)
    b = BoundingBox(-6.30, 40.30, -6.28, 40.32)
    assert a.intersects(b)
    assert a.intersection(b) == BoundingBox(-6.30, 40.30, -6.29, 40.31)


def test_disjoint_boxes_do_not_intersect():
    a = BoundingBox(-6.4, 40.2, -6.3, 40.3)
    b = BoundingBox(-6.2, 40.2, -6.1, 40.3)
    assert not a.intersects(b)
    assert a.intersection(b) is None


def test_touching_edges_intersect_but_have_no_area():
    a = BoundingBox(0, 0, 1, 1)
    b = BoundingBox(1, 0, 2, 1)
    assert a.intersects(b)
    assert a.intersection(b) is None


def test_rejects_invalid_longitude_and_latitude():
    with pytest.raises(ValueError, match="Longitude"):
        BoundingBox(-181, 0, 1, 1)
    with pytest.raises(ValueError, match="Latitude"):
        BoundingBox(0, -91, 1, 1)


def test_rejects_antimeridian_crossing():
    with pytest.raises(ValueError, match="Antimeridian"):
        BoundingBox(170, -10, -170, 10)


def test_area_is_explicitly_wgs84():
    area = AreaOfInterest("azabal", "Azabal", BoundingBox(-6.31, 40.29, -6.29, 40.31))
    assert area.to_dict()["crs"] == "EPSG:4326"
    with pytest.raises(ValueError, match="EPSG:4326"):
        AreaOfInterest("bad", "Bad", area.bounds, crs="EPSG:25829")


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
@pytest.mark.parametrize("coordinate", ["west", "south", "east", "north"])
def test_rejects_non_finite_bounding_box_coordinates(coordinate, value):
    values = {"west": 0.0, "south": 0.0, "east": 1.0, "north": 1.0}
    values[coordinate] = value
    with pytest.raises(ValueError, match="finite"):
        BoundingBox(**values)


@pytest.mark.parametrize("bounds", [None, {}, "0,0,1,1"])
def test_area_rejects_non_bounding_box_bounds(bounds):
    with pytest.raises(ValueError, match="bounds must be a BoundingBox"):
        AreaOfInterest("invalid", "Invalid", bounds)
