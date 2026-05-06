from __future__ import annotations

import numpy as np
import pandas as pd

from .geo import meters_to_latitude_degrees, meters_to_longitude_degrees
from .models import BoundingBox, InPostPoint


def bbox_from_points(points: list[InPostPoint]) -> BoundingBox:
    if not points:
        raise ValueError("Cannot build a bounding box from an empty point list")

    latitudes = [point.latitude for point in points]
    longitudes = [point.longitude for point in points]
    return BoundingBox(
        south=min(latitudes),
        west=min(longitudes),
        north=max(latitudes),
        east=max(longitudes),
    )


def points_to_dataframe(points: list[InPostPoint]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "name": point.name,
                "latitude": point.latitude,
                "longitude": point.longitude,
                "status": point.status,
                "types": ",".join(point.point_types),
                "city": point.city,
                "address": point.address,
                "location_description": point.location_description,
            }
            for point in points
        ]
    )


def filter_points_to_bbox(points: list[InPostPoint], bbox: BoundingBox) -> list[InPostPoint]:
    return [point for point in points if bbox.contains(point.latitude, point.longitude)]


def generate_grid(
    bbox: BoundingBox,
    *,
    step_m: float = 500,
    max_cells: int = 50_000,
) -> pd.DataFrame:
    if step_m <= 0:
        raise ValueError("Grid step must be positive")

    center_lat = (bbox.south + bbox.north) / 2
    lat_step = meters_to_latitude_degrees(step_m)
    lon_step = meters_to_longitude_degrees(step_m, center_lat)

    latitudes = np.arange(bbox.south, bbox.north + lat_step / 2, lat_step)
    longitudes = np.arange(bbox.west, bbox.east + lon_step / 2, lon_step)
    cell_count = len(latitudes) * len(longitudes)
    if cell_count > max_cells:
        raise ValueError(
            f"Grid would contain {cell_count} cells. Increase --grid-step-m or narrow --bbox."
        )

    lon_grid, lat_grid = np.meshgrid(longitudes, latitudes)
    return pd.DataFrame(
        {
            "grid_id": np.arange(cell_count),
            "latitude": lat_grid.ravel(),
            "longitude": lon_grid.ravel(),
        }
    )
