"""Battery-aware EV route planning through selected charging stations."""

from __future__ import annotations

from collections.abc import Hashable, Sequence
import math

import networkx as nx

from evopt.core.schemas import CandidateSite
from evopt.routing.battery_model import BatteryModel
from evopt.routing.charging_planner import find_charging_sequence
from evopt.routing.route_models import ChargingStop, RouteLeg, RouteResult
from evopt.routing.route_validator import validate_route


def plan_route(
    graph: nx.Graph,
    origin: Hashable,
    destination: Hashable,
    battery: BatteryModel,
    charging_stations: Sequence[CandidateSite] = (),
    *,
    average_speed_kph: float = 30.0,
    charging_power_kw: float = 50.0,
) -> RouteResult:
    """Plan a route while preserving battery reserve at every charging stop."""
    if not math.isfinite(average_speed_kph) or average_speed_kph <= 0:
        raise ValueError("average_speed_kph must be finite and positive.")
    if not math.isfinite(charging_power_kw) or charging_power_kw <= 0:
        raise ValueError("charging_power_kw must be finite and positive.")
    plan = find_charging_sequence(
        graph,
        origin,
        destination,
        battery,
        charging_stations,
        average_speed_kph=average_speed_kph,
        charging_power_kw=charging_power_kw,
    )
    common = {
        "origin": origin,
        "destination": destination,
        "battery_capacity_kwh": battery.capacity_kwh,
        "initial_soc_percent": battery.initial_soc_percent,
        "reserve_soc_percent": battery.reserve_soc_percent,
        "consumption_kwh_per_km": battery.consumption_kwh_per_km,
        "average_speed_kph": average_speed_kph,
        "charging_power_kw": charging_power_kw,
    }
    if plan.reason is not None:
        result = RouteResult(
            **common,
            feasible=False,
            reason=plan.reason,
            node_path=(),
            legs=(),
            charging_stops=(),
            distance_m=None,
            travel_time_seconds=None,
            charging_time_seconds=None,
            total_time_seconds=None,
            estimated_energy_kwh=None,
            remaining_battery_kwh=None,
            remaining_soc_percent=None,
        )
        validate_route(graph, result, battery)
        return result

    legs: list[RouteLeg] = []
    stops: list[ChargingStop] = []
    node_path: list[Hashable] = [origin]
    current_energy = battery.initial_energy_kwh
    for transition in plan.transitions:
        arrival_energy = max(0.0, current_energy - transition.energy_kwh)
        charging_stop_id: str | None = None
        if transition.station is not None and transition.charge_added_kwh > 1e-9:
            station = transition.station
            charging_stop_id = station.station_id
            stops.append(
                ChargingStop(
                    station_id=station.station_id,
                    network_node=station.network_node,
                    arrival_soc_percent=arrival_energy / battery.capacity_kwh * 100.0,
                    charge_added_kwh=transition.charge_added_kwh,
                    charging_time_seconds=transition.charging_time_seconds,
                    departure_soc_percent=100.0,
                )
            )
            current_energy = battery.capacity_kwh
        else:
            current_energy = arrival_energy
        legs.append(
            RouteLeg(
                from_node=transition.from_node,
                to_node=transition.to_node,
                road_nodes=transition.road_nodes,
                distance_m=transition.distance_m,
                travel_time_seconds=transition.travel_time_seconds,
                energy_kwh=transition.energy_kwh,
                charging_stop_id=charging_stop_id,
            )
        )
        node_path.extend(transition.road_nodes[1:])

    distance_m = sum(leg.distance_m for leg in legs)
    travel_time = sum(leg.travel_time_seconds for leg in legs)
    charging_time = sum(stop.charging_time_seconds for stop in stops)
    energy_used = sum(leg.energy_kwh for leg in legs)
    result = RouteResult(
        **common,
        feasible=True,
        reason=None,
        node_path=tuple(node_path),
        legs=tuple(legs),
        charging_stops=tuple(stops),
        distance_m=distance_m,
        travel_time_seconds=travel_time,
        charging_time_seconds=charging_time,
        total_time_seconds=travel_time + charging_time,
        estimated_energy_kwh=energy_used,
        remaining_battery_kwh=current_energy,
        remaining_soc_percent=current_energy / battery.capacity_kwh * 100.0,
    )
    validate_route(graph, result, battery)
    return result
