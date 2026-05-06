import numpy as np

from inpost_what_if.candidates import build_urban_proxy_weights, scan_candidate_locations
from inpost_what_if.models import BoundingBox, InPostPoint


def test_scan_candidate_locations_ranks_gap_between_points() -> None:
    existing = [
        InPostPoint("WEST", 50.00, 19.90, "Operating", ("parcel_locker",), "Kraków", None, None),
        InPostPoint("EAST", 50.00, 20.10, "Operating", ("parcel_locker",), "Kraków", None, None),
    ]

    result = scan_candidate_locations(
        points=existing,
        bbox=BoundingBox(49.99, 19.95, 50.01, 20.05),
        grid_step_m=1_000,
        candidate_step_m=1_000,
        bbox_margin_m=0,
        min_existing_distance_m=0,
        max_existing_distance_m=None,
        distance_cap_m=None,
        score_mode="raw",
        top_n=3,
    )

    assert len(result.candidates) > 0
    assert result.top_candidates[0]["score_m"] > 0
    assert result.top_candidates[0]["mean_reduction_m"] > 0
    assert 19.98 <= result.top_candidates[0]["longitude"] <= 20.02
    assert result.top_candidates[0]["rank"] == 1


def test_urban_proxy_weights_penalize_remote_empty_areas() -> None:
    weights = build_urban_proxy_weights(
        before_distances_m=np.array([250.0, 1_500.0, 4_000.0]),
        decay_m=1_500,
    )

    assert weights[0] > weights[1] > weights[2]
