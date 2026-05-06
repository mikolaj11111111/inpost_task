from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from .boundary import filter_dataframe_to_geometry
from .geo import EARTH_RADIUS_M, expand_bbox
from .grid import bbox_from_points, generate_grid, points_to_dataframe
from .models import BoundingBox, InPostPoint
from .simulation import nearest_distances_m


@dataclass(frozen=True)
class CandidateScanResult:
    candidates: pd.DataFrame
    grid: pd.DataFrame
    points: pd.DataFrame
    bbox: BoundingBox
    top_candidates: list[dict[str, Any]]
    distance_cap_m: float | None
    max_existing_distance_m: float | None
    score_mode: str
    urban_proxy_decay_m: float


def scan_candidate_locations(
    *,
    points: list[InPostPoint],
    bbox: BoundingBox | None = None,
    grid_step_m: float = 700,
    candidate_step_m: float = 700,
    bbox_margin_m: float = 1_000,
    min_existing_distance_m: float = 200,
    max_existing_distance_m: float | None = 2_000,
    distance_cap_m: float | None = 2_000,
    score_mode: str = "balanced",
    urban_proxy_decay_m: float = 1_500,
    boundary_geometry: dict[str, Any] | None = None,
    top_n: int = 10,
    chunk_size: int = 256,
) -> CandidateScanResult:
    if not points:
        raise ValueError("Candidate scan requires at least one existing InPost point")
    if candidate_step_m <= 0:
        raise ValueError("Candidate step must be positive")
    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive")
    if distance_cap_m is not None and distance_cap_m <= 0:
        raise ValueError("Distance cap must be positive")
    if max_existing_distance_m is not None and max_existing_distance_m <= min_existing_distance_m:
        raise ValueError("Max existing distance must be higher than min existing distance")
    if score_mode not in {"balanced", "raw"}:
        raise ValueError("Score mode must be 'balanced' or 'raw'")
    if urban_proxy_decay_m <= 0:
        raise ValueError("Urban proxy decay must be positive")

    analysis_bbox = expand_bbox(bbox or bbox_from_points(points), bbox_margin_m)
    grid = generate_grid(analysis_bbox, step_m=grid_step_m)
    candidate_grid = generate_grid(analysis_bbox, step_m=candidate_step_m).rename(
        columns={"grid_id": "candidate_id"}
    )
    grid = filter_dataframe_to_geometry(grid, boundary_geometry)
    candidate_grid = filter_dataframe_to_geometry(candidate_grid, boundary_geometry)
    if grid.empty:
        raise ValueError("Demand grid is empty after city-boundary filtering")
    if candidate_grid.empty:
        raise ValueError("Candidate grid is empty after city-boundary filtering")

    points_df = points_to_dataframe(points)

    before_distances = nearest_distances_m(grid, points_df)
    nearest_existing_candidate = nearest_distances_m(
        candidate_grid.rename(columns={"candidate_id": "grid_id"}),
        points_df,
    )
    candidate_grid["nearest_existing_distance_m"] = nearest_existing_candidate.round(2)
    candidate_grid = candidate_grid[
        candidate_grid["nearest_existing_distance_m"] >= min_existing_distance_m
    ].reset_index(drop=True)
    if max_existing_distance_m is not None:
        candidate_grid = candidate_grid[
            candidate_grid["nearest_existing_distance_m"] <= max_existing_distance_m
        ].reset_index(drop=True)

    if candidate_grid.empty:
        raise ValueError(
            "No candidate cells left after existing-distance filters. "
            "Adjust --min-existing-distance-m/--max-existing-distance-m or widen the bbox."
        )

    scores = _score_candidates_in_chunks(
        demand_grid=grid,
        candidate_grid=candidate_grid,
        before_distances_m=before_distances,
        distance_cap_m=distance_cap_m,
        score_mode=score_mode,
        urban_proxy_decay_m=urban_proxy_decay_m,
        chunk_size=chunk_size,
    )

    candidates = candidate_grid.join(scores)
    candidates = candidates.sort_values(
        ["score_m", "weighted_mean_reduction_m", "new_point_nearest_cells", "max_reduction_m"],
        ascending=[False, False, False, False],
    ).reset_index(drop=True)
    candidates["rank"] = np.arange(1, len(candidates) + 1)

    top_candidates = (
        candidates.head(top_n)
        .loc[
            :,
            [
                "rank",
                "candidate_id",
                "latitude",
                "longitude",
                "score_m",
                "weighted_mean_reduction_m",
                "mean_reduction_m",
                "median_reduction_m",
                "max_reduction_m",
                "improved_cells",
                "improved_cells_pct",
                "new_point_nearest_cells",
                "new_point_nearest_pct",
                "nearest_existing_distance_m",
            ],
        ]
        .to_dict(orient="records")
    )

    grid = grid.copy()
    grid["before_distance_m"] = before_distances.round(2)

    return CandidateScanResult(
        candidates=candidates,
        grid=grid,
        points=points_df,
        bbox=analysis_bbox,
        top_candidates=top_candidates,
        distance_cap_m=distance_cap_m,
        max_existing_distance_m=max_existing_distance_m,
        score_mode=score_mode,
        urban_proxy_decay_m=urban_proxy_decay_m,
    )


def _score_candidates_in_chunks(
    *,
    demand_grid: pd.DataFrame,
    candidate_grid: pd.DataFrame,
    before_distances_m: np.ndarray,
    distance_cap_m: float | None,
    score_mode: str,
    urban_proxy_decay_m: float,
    chunk_size: int,
) -> pd.DataFrame:
    candidate_count = len(candidate_grid)
    grid_count = len(demand_grid)

    mean_reductions: list[np.ndarray] = []
    median_reductions: list[np.ndarray] = []
    weighted_mean_reductions: list[np.ndarray] = []
    max_reductions: list[np.ndarray] = []
    improved_cells: list[np.ndarray] = []

    demand_lat = demand_grid["latitude"].to_numpy(dtype=float)
    demand_lon = demand_grid["longitude"].to_numpy(dtype=float)
    before_for_score = (
        np.minimum(before_distances_m, distance_cap_m)
        if distance_cap_m is not None
        else before_distances_m
    )
    before = before_for_score[:, np.newaxis]
    urban_weights = build_urban_proxy_weights(
        before_distances_m=before_distances_m,
        decay_m=urban_proxy_decay_m,
    )

    for start in range(0, candidate_count, chunk_size):
        chunk = candidate_grid.iloc[start : start + chunk_size]
        distances = _pairwise_haversine_m(
            demand_lat=demand_lat,
            demand_lon=demand_lon,
            candidate_lat=chunk["latitude"].to_numpy(dtype=float),
            candidate_lon=chunk["longitude"].to_numpy(dtype=float),
        )
        after = np.minimum(before, distances)
        improvements = before - after

        mean_reductions.append(np.mean(improvements, axis=0))
        median_reductions.append(np.median(improvements, axis=0))
        weighted_mean_reductions.append(np.average(improvements, axis=0, weights=urban_weights))
        max_reductions.append(np.max(improvements, axis=0))
        improved_cells.append(np.count_nonzero(improvements > 0, axis=0))

    mean_reduction = np.concatenate(mean_reductions)
    median_reduction = np.concatenate(median_reductions)
    weighted_mean_reduction = np.concatenate(weighted_mean_reductions)
    max_reduction = np.concatenate(max_reductions)
    improved = np.concatenate(improved_cells)
    score = weighted_mean_reduction if score_mode == "balanced" else mean_reduction

    return pd.DataFrame(
        {
            "score_m": score.round(2),
            "weighted_mean_reduction_m": weighted_mean_reduction.round(2),
            "mean_reduction_m": mean_reduction.round(2),
            "median_reduction_m": median_reduction.round(2),
            "max_reduction_m": max_reduction.round(2),
            "improved_cells": improved.astype(int),
            "improved_cells_pct": (improved / grid_count * 100).round(2),
            "new_point_nearest_cells": improved.astype(int),
            "new_point_nearest_pct": (improved / grid_count * 100).round(2),
        }
    )


def build_urban_proxy_weights(*, before_distances_m: np.ndarray, decay_m: float) -> np.ndarray:
    """Approximate demand relevance by proximity to the existing InPost network."""

    if decay_m <= 0:
        raise ValueError("Urban proxy decay must be positive")

    return 1 / (1 + (before_distances_m / decay_m) ** 2)


def _pairwise_haversine_m(
    *,
    demand_lat: np.ndarray,
    demand_lon: np.ndarray,
    candidate_lat: np.ndarray,
    candidate_lon: np.ndarray,
) -> np.ndarray:
    lat1 = np.radians(demand_lat)[:, np.newaxis]
    lon1 = np.radians(demand_lon)[:, np.newaxis]
    lat2 = np.radians(candidate_lat)[np.newaxis, :]
    lon2 = np.radians(candidate_lon)[np.newaxis, :]

    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_M * np.arcsin(np.sqrt(a))
