from .models import BoundingBox

CITY_BBOX_PRESETS = {
    # Rectangular analysis extent for Krakow. It intentionally covers the whole city
    # and immediate edge areas, but it is not an administrative polygon.
    "kraków": BoundingBox(south=49.967, west=19.792, north=50.126, east=20.218),
    "krakow": BoundingBox(south=49.967, west=19.792, north=50.126, east=20.218),
}


def bbox_for_city(city: str | None) -> BoundingBox | None:
    if city is None:
        return None
    return CITY_BBOX_PRESETS.get(city.strip().casefold())
