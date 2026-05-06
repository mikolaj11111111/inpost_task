from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

from .boundary import filter_dataframe_to_geometry
from .geo import EARTH_RADIUS_M, expand_bbox, validate_coordinates
from .grid import bbox_from_points, generate_grid, points_to_dataframe
from .models import BoundingBox, InPostPoint, NewPoint, SimulationSummary


@dataclass(frozen=True)
class SimulationResult:
    summary: SimulationSummary
    grid: pd.DataFrame
    points: pd.DataFrame
    top_areas: list[dict[str, Any]]
    bbox: BoundingBox
    new_point: NewPoint


def run_simulation(
    *,
    points: list[InPostPoint],
    new_point: NewPoint,
    bbox: BoundingBox | None = None,
    grid_step_m: float = 500,
    bbox_margin_m: float = 1_000,
    boundary_geometry: dict[str, Any] | None = None,
    top_n: int = 10,
) -> SimulationResult:
    if not points:
        raise ValueError("Simulation requires at least one existing InPost point")
    validate_coordinates(new_point.latitude, new_point.longitude)

    analysis_bbox = expand_bbox(bbox or bbox_from_points(points), bbox_margin_m)
    if not analysis_bbox.contains(new_point.latitude, new_point.longitude):
        raise ValueError(
            "The hypothetical point is outside the analysis bbox. "
            "Use a wider --bbox or choose a point inside the selected area."
        )

    grid = generate_grid(analysis_bbox, step_m=grid_step_m)
    grid = filter_dataframe_to_geometry(grid, boundary_geometry)
    if grid.empty:
        raise ValueError("Grid is empty after city-boundary filtering")

    points_df = points_to_dataframe(points)

    before_distances = nearest_distances_m(grid, points_df)
    new_point_distances = distance_to_single_point_m(
        grid,
        latitude=new_point.latitude,
        longitude=new_point.longitude,
    )
    after_distances = np.minimum(before_distances, new_point_distances)
    improvements = before_distances - after_distances
    new_is_nearest = new_point_distances < before_distances

    result_grid = grid.copy()
    result_grid["before_distance_m"] = before_distances.round(2)
    result_grid["after_distance_m"] = after_distances.round(2)
    result_grid["new_point_distance_m"] = new_point_distances.round(2)
    result_grid["improvement_m"] = improvements.round(2)
    result_grid["new_point_is_nearest"] = new_is_nearest

    top_candidates = result_grid[result_grid["improvement_m"] > 0]
    top_areas = (
        top_candidates.sort_values("improvement_m", ascending=False)
        .head(top_n)
        .loc[
            :,
            [
                "grid_id",
                "latitude",
                "longitude",
                "before_distance_m",
                "after_distance_m",
                "improvement_m",
            ],
        ]
        .to_dict(orient="records")
    )

    improved_cells = int((improvements > 0).sum())
    new_nearest_cells = int(new_is_nearest.sum())
    grid_cells = len(result_grid)
    summary = SimulationSummary(
        grid_cells=grid_cells,
        existing_points=len(points_df),
        mean_before_m=float(np.mean(before_distances)),
        mean_after_m=float(np.mean(after_distances)),
        mean_reduction_m=float(np.mean(improvements)),
        median_reduction_m=float(np.median(improvements)),
        max_reduction_m=float(np.max(improvements)),
        improved_cells=improved_cells,
        improved_cells_pct=improved_cells / grid_cells * 100,
        new_point_nearest_cells=new_nearest_cells,
        new_point_nearest_pct=new_nearest_cells / grid_cells * 100,
    )

    return SimulationResult(
        summary=summary,
        grid=result_grid,
        points=points_df,
        top_areas=top_areas,
        bbox=analysis_bbox,
        new_point=new_point,
    )


def nearest_distances_m(grid: pd.DataFrame, points: pd.DataFrame) -> np.ndarray:
    if grid.empty:
        raise ValueError("Grid is empty")
    if points.empty:
        raise ValueError("Points dataframe is empty")

    point_radians = np.radians(points[["latitude", "longitude"]].to_numpy(dtype=float))
    grid_radians = np.radians(grid[["latitude", "longitude"]].to_numpy(dtype=float))
    tree = BallTree(point_radians, metric="haversine")
    distances, _ = tree.query(grid_radians, k=1)
    return distances[:, 0] * EARTH_RADIUS_M


def distance_to_single_point_m(
    grid: pd.DataFrame,
    *,
    latitude: float,
    longitude: float,
) -> np.ndarray:
    validate_coordinates(latitude, longitude)
    point = pd.DataFrame(
        [{"name": "__NEW_POINT__", "latitude": latitude, "longitude": longitude}]
    )
    return nearest_distances_m(grid, point)
