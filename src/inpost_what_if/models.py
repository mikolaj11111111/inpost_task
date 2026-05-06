from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class BoundingBox:
    """Geographic bounding box in WGS84 degrees."""

    south: float
    west: float
    north: float
    east: float

    def contains(self, latitude: float, longitude: float) -> bool:
        return self.south <= latitude <= self.north and self.west <= longitude <= self.east


@dataclass(frozen=True)
class InPostPoint:
    name: str
    latitude: float
    longitude: float
    status: str | None
    point_types: tuple[str, ...]
    city: str | None
    address: str | None
    location_description: str | None

    @classmethod
    def from_api(cls, item: dict[str, Any]) -> InPostPoint:
        location = item.get("location") or {}
        address = item.get("address") or {}
        address_details = item.get("address_details") or {}
        point_types = item.get("type") or ()

        latitude = location.get("latitude")
        longitude = location.get("longitude")
        if latitude is None or longitude is None:
            raise ValueError(f"Point {item.get('name', '<unknown>')} has no coordinates")

        address_text = ", ".join(
            part
            for part in (address.get("line1"), address.get("line2"))
            if isinstance(part, str) and part.strip()
        )

        return cls(
            name=str(item.get("name") or item.get("id") or "unknown"),
            latitude=float(latitude),
            longitude=float(longitude),
            status=item.get("status"),
            point_types=tuple(str(point_type) for point_type in point_types),
            city=address_details.get("city"),
            address=address_text or None,
            location_description=item.get("location_description"),
        )


@dataclass(frozen=True)
class NewPoint:
    latitude: float
    longitude: float
    label: str = "Hipotetyczny punkt"


@dataclass(frozen=True)
class SimulationSummary:
    grid_cells: int
    existing_points: int
    mean_before_m: float
    mean_after_m: float
    mean_reduction_m: float
    median_reduction_m: float
    max_reduction_m: float
    improved_cells: int
    improved_cells_pct: float
    new_point_nearest_cells: int
    new_point_nearest_pct: float
