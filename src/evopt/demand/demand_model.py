"""Typed records for synthetic EV charging demand."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True, slots=True)
class DemandPoint:
    """A synthetic EV charging demand point snapped to a road graph node."""

    demand_id: str
    latitude: float
    longitude: float
    charging_demand_kwh: float
    demand_weight: float
    network_node: str | int
    synthetic: bool = True

    def to_record(self) -> dict[str, object]:
        """Return a serialization-friendly mapping."""
        return asdict(self)
