import pytest

from inpost_what_if.geo import haversine_distance_m, parse_bbox, validate_coordinates


def test_haversine_distance_for_small_krakow_segment() -> None:
    distance = haversine_distance_m(50.06143, 19.93658, 50.06465, 19.94498)

    assert distance == pytest.approx(700, abs=80)


def test_parse_bbox_validates_order() -> None:
    bbox = parse_bbox("50.00,19.80,50.12,20.05")

    assert bbox.south == 50.00
    assert bbox.west == 19.80
    assert bbox.north == 50.12
    assert bbox.east == 20.05


def test_parse_bbox_rejects_invalid_order() -> None:
    with pytest.raises(ValueError, match="south"):
        parse_bbox("50.12,19.80,50.00,20.05")


def test_validate_coordinates_rejects_invalid_latitude() -> None:
    with pytest.raises(ValueError, match="Latitude"):
        validate_coordinates(120, 19.9)
