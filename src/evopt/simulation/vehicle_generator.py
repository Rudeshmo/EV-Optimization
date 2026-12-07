"""Deterministic baseline and charger-waypoint vehicle trips."""

from __future__ import annotations

from dataclasses import dataclass
import random


@dataclass(frozen=True, slots=True)
class VehicleTrip:
    """A matched origin/destination trip for both simulation scenarios."""

    vehicle_id: str
    depart_time: float
    origin_edge_id: str
    destination_edge_id: str
    is_electric: bool
    baseline_edges: tuple[str, ...]
    charging_scenario_edges: tuple[str, ...]
    baseline_distance_m: float
    charging_scenario_distance_m: float


def _shortest_edge_path(network, origin, destination):
    """Return edge IDs and distance, or ``None`` when SUMO finds no path."""
    result = network.getShortestPath(origin, destination, vClass="passenger")
    if not result or not result[0]:
        return None
    return tuple(edge.getID() for edge in result[0]), float(result[1])


def generate_vehicle_trips(
    network,
    charging_edge_id: str,
    *,
    vehicle_count: int = 60,
    electric_vehicle_count: int = 12,
    simulation_duration_seconds: float = 3600.0,
    seed: int = 42,
) -> tuple[VehicleTrip, ...]:
    """Build matched trips; EV routes in the charging scenario visit one charger.

    EV trips are accepted only when a directed route exists both directly and
    through the selected charging edge. Their charger detour is capped to keep
    this demonstration bounded. Non-EV traffic uses the same direct route in
    both scenarios.
    """
    if vehicle_count < 1:
        raise ValueError("vehicle_count must be positive.")
    if not 0 <= electric_vehicle_count <= vehicle_count:
        raise ValueError("electric_vehicle_count must be between zero and vehicle_count.")
    if simulation_duration_seconds <= 0:
        raise ValueError("simulation_duration_seconds must be positive.")
    charging_edge = network.getEdge(charging_edge_id)
    if charging_edge is None:
        raise ValueError(f"Charging edge {charging_edge_id!r} is not present in the SUMO network.")

    edges = [
        edge
        for edge in network.getEdges()
        if not edge.isSpecial() and edge.getID() != charging_edge_id and edge.getLength() >= 40.0
    ]
    if len(edges) < 2:
        raise ValueError("SUMO network needs at least two usable passenger road edges.")
    rng = random.Random(seed)
    trips: list[VehicleTrip] = []
    attempt_limit = max(1000, vehicle_count * 300)
    electric_positions = {
        round(index * vehicle_count / electric_vehicle_count)
        for index in range(electric_vehicle_count)
    } if electric_vehicle_count else set()
    attempts = 0
    while len(trips) < vehicle_count and attempts < attempt_limit:
        attempts += 1
        origin, destination = rng.sample(edges, 2)
        direct = _shortest_edge_path(network, origin, destination)
        if direct is None or not 500.0 <= direct[1] <= 10000.0:
            continue

        is_electric = len(trips) in electric_positions
        if is_electric:
            first_leg = _shortest_edge_path(network, origin, charging_edge)
            second_leg = _shortest_edge_path(network, charging_edge, destination)
            if first_leg is None or second_leg is None:
                continue
            via_distance = first_leg[1] + second_leg[1]
            detour = via_distance - direct[1]
            if via_distance < direct[1] - 1e-6 or via_distance > direct[1] * 2.5 or detour > 8000.0:
                continue
            via_edges = first_leg[0] + second_leg[0][1:]
        else:
            via_distance = direct[1]
            via_edges = direct[0]

        index = len(trips)
        depart_time = index * simulation_duration_seconds / max(1, vehicle_count)
        trips.append(
            VehicleTrip(
                vehicle_id=f"veh-{index:04d}",
                depart_time=round(depart_time, 2),
                origin_edge_id=origin.getID(),
                destination_edge_id=destination.getID(),
                is_electric=is_electric,
                baseline_edges=direct[0],
                charging_scenario_edges=via_edges,
                baseline_distance_m=direct[1],
                charging_scenario_distance_m=via_distance,
            )
        )

    if len(trips) != vehicle_count:
        raise RuntimeError(
            f"Could generate only {len(trips)} of {vehicle_count} matched trips "
            f"after {attempts} attempts."
        )
    return tuple(trips)
