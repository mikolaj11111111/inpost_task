from __future__ import annotations

import json
from typing import Any

import httpx

from .cache import JsonCache
from .models import InPostPoint

DEFAULT_POINTS_API_URL = "https://api-global-points.easypack24.net/v1/points"
DEFAULT_FIELDS = ",".join(
    [
        "name",
        "type",
        "status",
        "location",
        "location_description",
        "opening_hours",
        "address",
        "address_details",
    ]
)
CITY_ALIASES = {
    "krakow": "Kraków",
    "kraków": "Kraków",
    "warszawa": "Warszawa",
    "warsaw": "Warszawa",
}


class InPostApiError(RuntimeError):
    pass


def normalize_city_name(city: str | None) -> str | None:
    if city is None:
        return None
    cleaned = city.strip()
    return CITY_ALIASES.get(cleaned.casefold(), cleaned)


def fetch_points(
    *,
    cache: JsonCache,
    city: str | None = "Kraków",
    api_url: str = DEFAULT_POINTS_API_URL,
    point_type: str | None = "parcel_locker,pop",
    per_page: int = 500,
    timeout_s: float = 20.0,
    force_refresh: bool = False,
    max_pages: int | None = None,
) -> list[InPostPoint]:
    if not 1 <= per_page <= 500:
        raise ValueError("per_page must be between 1 and 500")

    params: dict[str, Any] = {
        "page": 1,
        "per_page": per_page,
        "fields": DEFAULT_FIELDS,
    }
    normalized_city = normalize_city_name(city)
    if normalized_city:
        params["city"] = normalized_city
    if point_type:
        params["type"] = point_type

    all_items: list[dict[str, Any]] = []
    page = 1
    total_pages = 1

    with httpx.Client(timeout=timeout_s, headers={"Accept": "application/json"}) as client:
        while page <= total_pages:
            params["page"] = page
            payload = _fetch_page(
                client=client,
                cache=cache,
                api_url=api_url,
                params=params,
                force_refresh=force_refresh,
            )

            items = payload.get("items")
            if not isinstance(items, list):
                raise InPostApiError("InPost API response does not contain an items list")

            all_items.extend(items)
            total_pages = int(payload.get("total_pages") or page)
            page += 1

            if max_pages is not None and page > max_pages:
                break

    points = []
    skipped = 0
    for item in all_items:
        try:
            point = InPostPoint.from_api(item)
        except (TypeError, ValueError):
            skipped += 1
            continue

        if point.status and point.status != "Operating":
            continue
        points.append(point)

    if not points:
        skipped_text = f" Skipped {skipped} malformed points." if skipped else ""
        raise InPostApiError(f"No usable InPost points returned for city={normalized_city!r}.{skipped_text}")

    return points


def _fetch_page(
    *,
    client: httpx.Client,
    cache: JsonCache,
    api_url: str,
    params: dict[str, Any],
    force_refresh: bool,
) -> dict[str, Any]:
    cache_key = json.dumps({"url": api_url, "params": params}, sort_keys=True, ensure_ascii=False)
    cached = cache.get("inpost_points", cache_key, force_refresh=force_refresh)
    if cached is not None:
        return cached

    try:
        response = client.get(api_url, params=params)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise InPostApiError(f"Could not fetch InPost points: {exc}") from exc

    payload = response.json()
    if not isinstance(payload, dict):
        raise InPostApiError("InPost API returned a non-object JSON payload")

    cache.set("inpost_points", cache_key, payload)
    return payload
