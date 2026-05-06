from __future__ import annotations

import math

from .models import BoundingBox

EARTH_RADIUS_M = 6_371_008.8
METERS_PER_DEGREE_LAT = 111_320.0


def validate_latitude(latitude: float) -> float:
    if not -90 <= latitude <= 90:
        raise ValueError(f"Latitude must be between -90 and 90, got {latitude}")
    return latitude


def validate_longitude(longitude: float) -> float:
    if not -180 <= longitude <= 180:
        raise ValueError(f"Longitude must be between -180 and 180, got {longitude}")
    return longitude


def validate_coordinates(latitude: float, longitude: float) -> tuple[float, float]:
    return validate_latitude(float(latitude)), validate_longitude(float(longitude))


def haversine_distance_m(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
) -> float:
    lat1_rad, lon1_rad, lat2_rad, lon2_rad = map(math.radians, (lat1, lon1, lat2, lon2))
    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def meters_to_latitude_degrees(meters: float) -> float:
    return meters / METERS_PER_DEGREE_LAT


def meters_to_longitude_degrees(meters: float, latitude: float) -> float:
    latitude_rad = math.radians(latitude)
    meters_per_degree = METERS_PER_DEGREE_LAT * max(math.cos(latitude_rad), 0.01)
    return meters / meters_per_degree


def expand_bbox(bbox: BoundingBox, margin_m: float) -> BoundingBox:
    center_lat = (bbox.south + bbox.north) / 2
    lat_margin = meters_to_latitude_degrees(margin_m)
    lon_margin = meters_to_longitude_degrees(margin_m, center_lat)
    return BoundingBox(
        south=max(-90.0, bbox.south - lat_margin),
        west=max(-180.0, bbox.west - lon_margin),
        north=min(90.0, bbox.north + lat_margin),
        east=min(180.0, bbox.east + lon_margin),
    )


def parse_bbox(value: str) -> BoundingBox:
    parts = [part.strip() for part in value.split(",")]
    if len(parts) != 4:
        raise ValueError("BBox must have format: south,west,north,east")

    south, west, north, east = (float(part) for part in parts)
    validate_coordinates(south, west)
    validate_coordinates(north, east)

    if south >= north:
        raise ValueError("BBox south must be lower than north")
    if west >= east:
        raise ValueError("BBox west must be lower than east")

    return BoundingBox(south=south, west=west, north=north, east=east)
