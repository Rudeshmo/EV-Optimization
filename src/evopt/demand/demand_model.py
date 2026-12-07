"""Typed records for synthetic EV charging demand."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True, slots=True)
class DemandPoint:
    """A synthetic charging estimate snapped to a mapped road node."""

    demand_id: str
    latitude: float
    longitude: float
    charging_demand_kwh: float
    demand_weight: float
    network_node: str | int
    synthetic: bool = True
    locality: str = ""
    nearest_landmark: str | None = None
    nearest_landmark_distance_m: float | None = None
    landmark_osm_type: str | None = None
    landmark_osm_id: str | None = None

    def to_record(self) -> dict[str, object]:
        """Return a serialization-friendly mapping."""
        return asdict(self)
