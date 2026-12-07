"""Serializable routing result records."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Hashable


@dataclass(frozen=True, slots=True)
class ChargingStop:
    """A full-charge visit to one selected station."""

    station_id: str
    network_node: Hashable
    arrival_soc_percent: float
    charge_added_kwh: float
    charging_time_seconds: float
    departure_soc_percent: float


@dataclass(frozen=True, slots=True)
class RouteLeg:
    """A distance-shortest road segment between two route waypoints."""

    from_node: Hashable
    to_node: Hashable
    road_nodes: tuple[Hashable, ...]
    distance_m: float
    travel_time_seconds: float
    energy_kwh: float
    charging_stop_id: str | None = None


@dataclass(frozen=True, slots=True)
class RouteResult:
    """Battery-feasible route, or a clear explanation when none was found."""

    origin: Hashable
    destination: Hashable
    feasible: bool
    reason: str | None
    node_path: tuple[Hashable, ...]
    legs: tuple[RouteLeg, ...]
    charging_stops: tuple[ChargingStop, ...]
    distance_m: float | None
    travel_time_seconds: float | None
    charging_time_seconds: float | None
    total_time_seconds: float | None
    estimated_energy_kwh: float | None
    remaining_battery_kwh: float | None
    remaining_soc_percent: float | None
    battery_capacity_kwh: float
    initial_soc_percent: float
    reserve_soc_percent: float
    consumption_kwh_per_km: float
    average_speed_kph: float
    charging_power_kw: float
