"""Shared typed optimization records."""

from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True, slots=True)
class CandidateSite:
    """A candidate charging station located at a road graph node."""

    station_id: str
    network_node: str | int
    latitude: float
    longitude: float
    installation_cost: float = 1.0

    def __post_init__(self) -> None:
        if not self.station_id:
            raise ValueError("station_id must not be empty.")
        if not math.isfinite(self.latitude) or not -90 <= self.latitude <= 90:
            raise ValueError("latitude must be finite and between -90 and 90.")
        if not math.isfinite(self.longitude) or not -180 <= self.longitude <= 180:
            raise ValueError("longitude must be finite and between -180 and 180.")
        if not math.isfinite(self.installation_cost) or self.installation_cost < 0:
            raise ValueError("installation_cost must be finite and non-negative.")


@dataclass(frozen=True, slots=True)
class PlacementResult:
    """Result shared by classical placement algorithms."""

    algorithm: str
    selected_sites: tuple[CandidateSite, ...]
    objective_value: float
    feasible: bool
    runtime_seconds: float
    metrics: dict[str, int | float | None]
