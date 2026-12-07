"""Find feasible waypoint sequences through selected charging stations."""

from __future__ import annotations

from collections.abc import Hashable, Sequence
from dataclasses import dataclass
import math

import networkx as nx

from evopt.core.schemas import CandidateSite
from evopt.routing.battery_model import BatteryModel
from evopt.routing.graph_router import reconstruct_dijkstra_path, summarize_road_path


@dataclass(frozen=True, slots=True)
class StopTransition:
    """One battery-feasible road leg in a charging-stop sequence."""

    from_node: Hashable
    to_node: Hashable
    road_nodes: tuple[Hashable, ...]
    distance_m: float
    travel_time_seconds: float
    energy_kwh: float
    station: CandidateSite | None
    charge_added_kwh: float
    charging_time_seconds: float


@dataclass(frozen=True, slots=True)
class ChargingPlan:
    """Waypoint legs or a user-readable reason no route could be planned."""

    transitions: tuple[StopTransition, ...]
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class _Stop:
    node: Hashable
    station: CandidateSite | None


def find_charging_sequence(
    graph: nx.Graph,
    origin: Hashable,
    destination: Hashable,
    battery: BatteryModel,
    charging_stations: Sequence[CandidateSite],
    *,
    average_speed_kph: float,
    charging_power_kw: float,
) -> ChargingPlan:
    """Choose the fastest waypoint sequence over distance-shortest feasible legs.

    Search is over the origin, destination, and selected charging stations. Road
    legs are distance-shortest and must leave at least the configured reserve.
    Each visited charging station charges the EV to 100%; charge duration uses a
    constant-power model.
    """
    if not math.isfinite(average_speed_kph) or average_speed_kph <= 0:
        raise ValueError("average_speed_kph must be finite and positive.")
    if not math.isfinite(charging_power_kw) or charging_power_kw <= 0:
        raise ValueError("charging_power_kw must be finite and positive.")
    if origin not in graph:
        return ChargingPlan((), f"Origin road node {origin!r} is not present in the network.")
    if destination not in graph:
        return ChargingPlan((), f"Destination road node {destination!r} is not present in the network.")
    if len({station.station_id for station in charging_stations}) != len(charging_stations):
        raise ValueError("Selected charging station IDs must be unique.")
    missing_stations = [
        station.station_id for station in charging_stations if station.network_node not in graph
    ]
    if missing_stations:
        return ChargingPlan(
            (),
            "Selected charging stations are outside the road network: "
            + ", ".join(missing_stations),
        )

    stops = [_Stop(origin, None)]
    seen_nodes: set[Hashable] = set()
    for station in charging_stations:
        if station.network_node == destination or station.network_node in seen_nodes:
            continue
        stops.append(_Stop(station.network_node, station))
        seen_nodes.add(station.network_node)
    destination_index = len(stops)
    stops.append(_Stop(destination, None))

    stop_graph = nx.DiGraph()
    stop_graph.add_nodes_from(range(len(stops)))
    transition_data: dict[tuple[int, int], StopTransition] = {}

    for source_index, source in enumerate(stops[:-1]):
        source_energy = (
            battery.initial_energy_kwh if source_index == 0 else battery.capacity_kwh
        )
        distance_limit_m = battery.range_from_energy(source_energy) * 1000.0
        if source.node == origin and source_energy < battery.reserve_energy_kwh:
            # Allow an immediate zero-distance move to a charger at the origin.
            distance_limit_m = 0.0
        predecessors, distances = nx.dijkstra_predecessor_and_distance(
            graph,
            source.node,
            cutoff=distance_limit_m + 1e-6,
            weight="length",
        )

        for target_index in range(1, len(stops)):
            if target_index == source_index:
                continue
            target = stops[target_index]
            road_distance = distances.get(target.node)
            if road_distance is None:
                continue
            road_nodes = reconstruct_dijkstra_path(source.node, target.node, predecessors)
            road_path = summarize_road_path(
                graph,
                road_nodes,
                average_speed_kph=average_speed_kph,
            )
            energy_used = battery.energy_for_distance(road_path.distance_m)
            energy_available = max(0.0, source_energy - battery.reserve_energy_kwh)
            if energy_used > energy_available + 1e-8:
                continue

            charge_added = 0.0
            charging_time = 0.0
            if target.station is not None:
                arrival_energy = max(0.0, source_energy - energy_used)
                charge_added = max(0.0, battery.capacity_kwh - arrival_energy)
                charging_time = charge_added / charging_power_kw * 3600.0
            transition = StopTransition(
                from_node=source.node,
                to_node=target.node,
                road_nodes=road_path.nodes,
                distance_m=road_path.distance_m,
                travel_time_seconds=road_path.travel_time_seconds,
                energy_kwh=energy_used,
                station=target.station,
                charge_added_kwh=charge_added,
                charging_time_seconds=charging_time,
            )
            transition_data[source_index, target_index] = transition
            stop_graph.add_edge(
                source_index,
                target_index,
                weight=road_path.travel_time_seconds + charging_time,
            )

    try:
        stop_indices = nx.shortest_path(
            stop_graph,
            source=0,
            target=destination_index,
            weight="weight",
            method="dijkstra",
        )
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        initial_range = battery.initial_range_km
        full_range = battery.full_charge_range_km
        return ChargingPlan(
            (),
            "No battery-feasible road route was found with the selected charging stations. "
            f"Initial range to reserve is {initial_range:.1f} km and full-charge range "
            f"to reserve is {full_range:.1f} km.",
        )

    transitions = tuple(
        transition_data[source, target]
        for source, target in zip(stop_indices, stop_indices[1:], strict=False)
    )
    return ChargingPlan(transitions)
