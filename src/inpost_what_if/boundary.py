from __future__ import annotations

import json
from typing import Any

import httpx
import pandas as pd

from .cache import JsonCache
from .geocoding import NOMINATIM_URL, USER_AGENT


class BoundaryError(RuntimeError):
    pass


def fetch_city_boundary(
    city: str,
    *,
    cache: JsonCache,
    timeout_s: float = 20.0,
    force_refresh: bool = False,
) -> dict[str, Any] | None:
    query = city.strip()
    if not query:
        return None

    params = {
        "q": query,
        "format": "jsonv2",
        "limit": 1,
        "countrycodes": "pl",
        "polygon_geojson": 1,
    }
    cache_key = json.dumps(params, sort_keys=True, ensure_ascii=False)
    cached = cache.get("city_boundary", cache_key, force_refresh=force_refresh)
    if cached is None:
        try:
            response = httpx.get(
                NOMINATIM_URL,
                params=params,
                headers={"User-Agent": USER_AGENT},
                timeout=timeout_s,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise BoundaryError(f"Could not fetch city boundary for {query!r}: {exc}") from exc

        cached = response.json()
        cache.set("city_boundary", cache_key, cached)

    if not isinstance(cached, list) or not cached:
        return None

    geometry = cached[0].get("geojson")
    if not isinstance(geometry, dict):
        return None

    if geometry.get("type") not in {"Polygon", "MultiPolygon"}:
        return None
    return geometry


def filter_dataframe_to_geometry(df: pd.DataFrame, geometry: dict[str, Any] | None) -> pd.DataFrame:
    if geometry is None or df.empty:
        return df

    mask = [
        point_in_geometry(latitude=row.latitude, longitude=row.longitude, geometry=geometry)
        for row in df.itertuples()
    ]
    return df.loc[mask].reset_index(drop=True)


def point_in_geometry(*, latitude: float, longitude: float, geometry: dict[str, Any]) -> bool:
    geometry_type = geometry.get("type")
    coordinates = geometry.get("coordinates")

    if geometry_type == "Polygon":
        return _point_in_polygon(longitude, latitude, coordinates)
    if geometry_type == "MultiPolygon":
        return any(_point_in_polygon(longitude, latitude, polygon) for polygon in coordinates)
    return False


def _point_in_polygon(x: float, y: float, polygon: list[Any]) -> bool:
    if not polygon:
        return False

    outer_ring = polygon[0]
    if not _point_in_ring(x, y, outer_ring):
        return False

    holes = polygon[1:]
    return not any(_point_in_ring(x, y, hole) for hole in holes)


def _point_in_ring(x: float, y: float, ring: list[list[float]]) -> bool:
    inside = False
    j = len(ring) - 1

    for i, point in enumerate(ring):
        xi, yi = point[0], point[1]
        xj, yj = ring[j][0], ring[j][1]

        intersects = (yi > y) != (yj > y)
        if intersects:
            x_at_y = (xj - xi) * (y - yi) / (yj - yi) + xi
            if x < x_at_y:
                inside = not inside
        j = i

    return inside
