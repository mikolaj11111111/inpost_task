from inpost_what_if.models import BoundingBox, InPostPoint, NewPoint
from inpost_what_if.simulation import run_simulation


def test_run_simulation_improves_cells_near_new_point() -> None:
    existing = [
        InPostPoint("WEST", 50.00, 19.90, "Operating", ("parcel_locker",), "Kraków", None, None),
        InPostPoint("EAST", 50.00, 20.10, "Operating", ("parcel_locker",), "Kraków", None, None),
    ]
    new_point = NewPoint(50.00, 20.00)

    result = run_simulation(
        points=existing,
        new_point=new_point,
        bbox=BoundingBox(49.99, 19.95, 50.01, 20.05),
        grid_step_m=1_000,
        bbox_margin_m=0,
        top_n=3,
    )

    assert result.summary.grid_cells > 0
    assert result.summary.mean_after_m < result.summary.mean_before_m
    assert result.summary.max_reduction_m > 0
    assert result.summary.new_point_nearest_cells > 0
    assert len(result.top_areas) == 3


def test_run_simulation_rejects_new_point_outside_bbox() -> None:
    existing = [
        InPostPoint("A", 50.00, 19.90, "Operating", ("parcel_locker",), "Kraków", None, None),
    ]

    try:
        run_simulation(
            points=existing,
            new_point=NewPoint(51.00, 20.00),
            bbox=BoundingBox(49.99, 19.89, 50.01, 19.91),
            grid_step_m=1_000,
            bbox_margin_m=0,
        )
    except ValueError as exc:
        assert "outside the analysis bbox" in str(exc)
    else:
        raise AssertionError("Expected ValueError")
