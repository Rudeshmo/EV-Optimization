"""Build reproducible SUMO routes around an optimized station location."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from evopt.simulation.route_exporter import write_charging_station_file, write_route_file
from evopt.simulation.vehicle_generator import VehicleTrip, generate_vehicle_trips


@dataclass(frozen=True, slots=True)
class ScenarioFiles:
    """Route and additional files for matched SUMO scenarios."""

    baseline_route_file: Path
    charging_route_file: Path
    charging_station_file: Path
    trips: tuple[VehicleTrip, ...]
    charging_edge_id: str


def find_charging_edge(network, longitude: float, latitude: float, *, radius_m: float = 500.0):
    """Return the nearest drivable SUMO edge to the selected station coordinates."""
    x, y = network.convertLonLat2XY(longitude, latitude)
    nearby = network.getNeighboringEdges(x, y, radius_m)
    drivable = [
        (edge, distance)
        for edge, distance in nearby
        if not edge.isSpecial() and edge.getLanes() and edge.getLength() > 1.0
    ]
    if not drivable:
        raise ValueError(
            f"No SUMO road edge lies within {radius_m:.0f} m of the selected charging site."
        )
    return min(drivable, key=lambda pair: pair[1])[0]


def build_scenario_files(
    network,
    charging_edge,
    route_directory: str | Path,
    *,
    charging_station_id: str,
    vehicle_count: int,
    electric_vehicle_count: int,
    simulation_duration_seconds: float,
    seed: int,
    charging_stop_seconds: float,
    battery_capacity_wh: float,
    initial_battery_charge_wh: float,
    charging_power_w: float,
) -> ScenarioFiles:
    """Create shared OD trips, baseline routes, optimized stops, and station XML."""
    trips = generate_vehicle_trips(
        network,
        charging_edge.getID(),
        vehicle_count=vehicle_count,
        electric_vehicle_count=electric_vehicle_count,
        simulation_duration_seconds=simulation_duration_seconds,
        seed=seed,
    )
    route_directory = Path(route_directory)
    baseline_route = write_route_file(
        route_directory / "baseline.rou.xml",
        trips,
        scenario="baseline",
        charging_station_id=charging_station_id,
        charging_stop_seconds=charging_stop_seconds,
        battery_capacity_wh=battery_capacity_wh,
        initial_battery_charge_wh=initial_battery_charge_wh,
        maximum_charge_rate_w=charging_power_w,
    )
    charging_route = write_route_file(
        route_directory / "charging.rou.xml",
        trips,
        scenario="charging",
        charging_station_id=charging_station_id,
        charging_stop_seconds=charging_stop_seconds,
        battery_capacity_wh=battery_capacity_wh,
        initial_battery_charge_wh=initial_battery_charge_wh,
        maximum_charge_rate_w=charging_power_w,
    )
    lane = charging_edge.getLanes()[0]
    station_file = write_charging_station_file(
        route_directory / "charging.add.xml",
        station_id=charging_station_id,
        lane_id=lane.getID(),
        lane_length_m=float(lane.getLength()),
        charging_power_w=charging_power_w,
    )
    return ScenarioFiles(
        baseline_route_file=baseline_route,
        charging_route_file=charging_route,
        charging_station_file=station_file,
        trips=trips,
        charging_edge_id=charging_edge.getID(),
    )
