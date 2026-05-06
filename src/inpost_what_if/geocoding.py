from __future__ import annotations

import json

import httpx

from .cache import JsonCache
from .geo import validate_coordinates

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "inpost-what-if-simulator/0.1 (recruitment project)"


class GeocodingError(RuntimeError):
    pass


def geocode_address(
    address: str,
    *,
    cache: JsonCache,
    timeout_s: float = 15.0,
    force_refresh: bool = False,
) -> tuple[float, float]:
    query = address.strip()
    if not query:
        raise GeocodingError("Address cannot be empty")

    params = {
        "q": query,
        "format": "jsonv2",
        "limit": 1,
        "countrycodes": "pl",
    }
    cache_key = json.dumps(params, sort_keys=True, ensure_ascii=False)
    cached = cache.get("geocoding", cache_key, force_refresh=force_refresh)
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
            raise GeocodingError(f"Could not geocode address {query!r}: {exc}") from exc

        cached = response.json()
        cache.set("geocoding", cache_key, cached)

    if not isinstance(cached, list) or not cached:
        raise GeocodingError(f"No geocoding result found for address {query!r}")

    first = cached[0]
    try:
        latitude = float(first["lat"])
        longitude = float(first["lon"])
    except (KeyError, TypeError, ValueError) as exc:
        raise GeocodingError(f"Geocoding result for {query!r} has invalid coordinates") from exc

    return validate_coordinates(latitude, longitude)
