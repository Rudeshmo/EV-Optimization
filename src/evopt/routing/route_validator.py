"""Independent validation of planned road paths and battery accounting."""

from __future__ import annotations

import math

import networkx as nx

from evopt.routing.battery_model import BatteryModel
from evopt.routing.graph_router import summarize_road_path
from evopt.routing.route_models import RouteResult


def validate_route(graph: nx.Graph, result: RouteResult, battery: BatteryModel) -> bool:
    """Validate path connectivity, leg energy, reserve, charging, and totals.

    Returns ``True`` for a coherent feasible or infeasible result. Raises
    ``ValueError`` when a feasible result contains any inconsistent metric.
    """
    if not result.feasible:
        if not result.reason or result.node_path or result.legs or result.charging_stops:
            raise ValueError("An infeasible route must include a reason and no route segments.")
        if any(
            value is not None
            for value in (
                result.distance_m,
                result.travel_time_seconds,
                result.charging_time_seconds,
                result.total_time_seconds,
                result.estimated_energy_kwh,
                result.remaining_battery_kwh,
                result.remaining_soc_percent,
            )
        ):
            raise ValueError("An infeasible route must not report route metrics.")
        return True

    tolerance = 1e-6
    battery_metadata = (
        (result.battery_capacity_kwh, battery.capacity_kwh, "capacity"),
        (result.initial_soc_percent, battery.initial_soc_percent, "initial state of charge"),
        (result.reserve_soc_percent, battery.reserve_soc_percent, "reserve state of charge"),
        (result.consumption_kwh_per_km, battery.consumption_kwh_per_km, "consumption rate"),
    )
    for actual, expected, name in battery_metadata:
        if abs(actual - expected) > tolerance:
            raise ValueError(f"Route battery {name} does not match its model.")
    if (
        not math.isfinite(result.average_speed_kph)
        or result.average_speed_kph <= 0
        or not math.isfinite(result.charging_power_kw)
        or result.charging_power_kw <= 0
    ):
        raise ValueError("Route speed and charging power must be finite and positive.")
    if result.reason is not None:
        raise ValueError("A feasible route must not contain a failure reason.")
    if not result.node_path or result.node_path[0] != result.origin or result.node_path[-1] != result.destination:
        raise ValueError("Route node path must start at origin and end at destination.")

    expected_nodes = [result.origin]
    current_energy = battery.initial_energy_kwh
    used_energy = 0.0
    distance = 0.0
    drive_time = 0.0
    used_stop_ids: set[str] = set()
    stops_by_id = {stop.station_id: stop for stop in result.charging_stops}
    if len(stops_by_id) != len(result.charging_stops):
        raise ValueError("Charging station IDs in a route must be unique.")

    for leg in result.legs:
        if not leg.road_nodes or leg.road_nodes[0] != leg.from_node or leg.road_nodes[-1] != leg.to_node:
            raise ValueError("Each route leg must connect its declared waypoint nodes.")
        if expected_nodes[-1] != leg.from_node:
            raise ValueError("Route legs are not connected in sequence.")
        measured = summarize_road_path(
            graph,
            leg.road_nodes,
            average_speed_kph=result.average_speed_kph,
        )
        energy = battery.energy_for_distance(measured.distance_m)
        if abs(measured.distance_m - leg.distance_m) > tolerance:
            raise ValueError("Route leg distance does not match its road path.")
        if abs(measured.travel_time_seconds - leg.travel_time_seconds) > tolerance:
            raise ValueError("Route leg travel time does not match its road path.")
        if abs(energy - leg.energy_kwh) > tolerance:
            raise ValueError("Route leg energy does not match the configured consumption model.")
        if energy > 1e-9 and current_energy - energy < battery.reserve_energy_kwh - tolerance:
            raise ValueError("A route leg would consume the protected battery reserve.")

        current_energy = max(0.0, current_energy - energy)
        used_energy += energy
        distance += measured.distance_m
        drive_time += measured.travel_time_seconds
        expected_nodes.extend(leg.road_nodes[1:])

        if leg.charging_stop_id is not None:
            stop_id = leg.charging_stop_id
            if stop_id not in stops_by_id or stop_id in used_stop_ids:
                raise ValueError("Route leg references a missing or repeated charging stop.")
            stop = stops_by_id[stop_id]
            if stop.network_node != leg.to_node:
                raise ValueError("Charging stop node does not match its route leg.")
            expected_charge = battery.capacity_kwh - current_energy
            if abs(expected_charge - stop.charge_added_kwh) > tolerance:
                raise ValueError("Charging amount does not restore the battery to full.")
            if abs(stop.arrival_soc_percent - current_energy / battery.capacity_kwh * 100.0) > tolerance:
                raise ValueError("Charging stop arrival state of charge is inconsistent.")
            if abs(stop.departure_soc_percent - 100.0) > tolerance:
                raise ValueError("Charging stops must depart at full charge.")
            if abs(
                stop.charging_time_seconds
                - stop.charge_added_kwh / result.charging_power_kw * 3600.0
            ) > tolerance:
                raise ValueError("Charging time does not match the constant-power model.")
            current_energy = battery.capacity_kwh
            used_stop_ids.add(stop_id)

    if tuple(expected_nodes) != result.node_path:
        raise ValueError("Combined route path does not match its leg paths.")
    if used_stop_ids != set(stops_by_id):
        raise ValueError("Route contains charging stops not used by any leg.")
    totals = (
        (distance, result.distance_m, "distance"),
        (drive_time, result.travel_time_seconds, "travel time"),
        (used_energy, result.estimated_energy_kwh, "energy use"),
        (current_energy, result.remaining_battery_kwh, "remaining battery"),
        (
            current_energy / battery.capacity_kwh * 100.0,
            result.remaining_soc_percent,
            "remaining state of charge",
        ),
    )
    for expected, actual, name in totals:
        if actual is None or not math.isfinite(actual) or abs(expected - actual) > tolerance:
            raise ValueError(f"Route {name} total is inconsistent.")
    charging_time = sum(stop.charging_time_seconds for stop in result.charging_stops)
    if result.charging_time_seconds is None or abs(charging_time - result.charging_time_seconds) > tolerance:
        raise ValueError("Route charging time total is inconsistent.")
    if result.total_time_seconds is None or abs(
        drive_time + charging_time - result.total_time_seconds
    ) > tolerance:
        raise ValueError("Route total time is inconsistent.")
    return True
