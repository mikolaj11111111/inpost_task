from inpost_what_if.grid import bbox_from_points, generate_grid
from inpost_what_if.models import BoundingBox, InPostPoint
from inpost_what_if.presets import bbox_for_city


def test_generate_grid_returns_stable_columns() -> None:
    grid = generate_grid(BoundingBox(50.00, 19.90, 50.01, 19.92), step_m=500)

    assert list(grid.columns) == ["grid_id", "latitude", "longitude"]
    assert len(grid) > 1
    assert grid["grid_id"].is_unique


def test_bbox_from_points_uses_extreme_coordinates() -> None:
    points = [
        InPostPoint("A", 50.0, 19.9, "Operating", ("parcel_locker",), "Kraków", None, None),
        InPostPoint("B", 50.2, 20.1, "Operating", ("parcel_locker",), "Kraków", None, None),
    ]

    bbox = bbox_from_points(points)

    assert bbox.south == 50.0
    assert bbox.north == 50.2
    assert bbox.west == 19.9
    assert bbox.east == 20.1


def test_krakow_city_preset_covers_center_and_edges() -> None:
    bbox = bbox_for_city("Kraków")

    assert bbox is not None
    assert bbox.contains(50.06143, 19.93658)
    assert bbox.west < 19.86
    assert bbox.east > 20.10
