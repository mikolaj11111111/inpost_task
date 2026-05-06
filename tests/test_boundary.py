import pandas as pd

from inpost_what_if.boundary import filter_dataframe_to_geometry, point_in_geometry

SQUARE = {
    "type": "Polygon",
    "coordinates": [
        [
            [19.0, 50.0],
            [20.0, 50.0],
            [20.0, 51.0],
            [19.0, 51.0],
            [19.0, 50.0],
        ]
    ],
}


def test_point_in_geometry_for_polygon() -> None:
    assert point_in_geometry(latitude=50.5, longitude=19.5, geometry=SQUARE)
    assert not point_in_geometry(latitude=51.5, longitude=19.5, geometry=SQUARE)


def test_filter_dataframe_to_geometry() -> None:
    df = pd.DataFrame(
        [
            {"latitude": 50.5, "longitude": 19.5},
            {"latitude": 51.5, "longitude": 19.5},
        ]
    )

    filtered = filter_dataframe_to_geometry(df, SQUARE)

    assert len(filtered) == 1
    assert filtered.iloc[0]["latitude"] == 50.5
