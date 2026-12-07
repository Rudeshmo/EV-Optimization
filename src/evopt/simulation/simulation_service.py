"""Orchestrate matched SUMO baseline and selected-charger scenarios."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess

from evopt.data.candidate_generator import generate_candidates
from evopt.data.graph_builder import load_graphml
from evopt.simulation.metrics_extractor import (
    compare_simulation_metrics,
    extract_simulation_metrics,
)
from evopt.simulation.network_converter import convert_osm_network, resolve_sumo_home, sumo_binary
from evopt.simulation.scenario_builder import build_scenario_files, find_charging_edge
from evopt.simulation.sumo_runner import run_sumo_scenario


def run_simulation_comparison(
    *,
    sumo_home: str | Path | None,
    osm_path: str | Path,
    network_path: str | Path,
    route_root: str | Path,
    output_root: str | Path,
    result_path: str | Path,
    placement_result_path: str | Path,
    graphml_path: str | Path,
    boundary: tuple[float, float, float, float],
    station_id: str = "S0007",
    candidate_count: int = 12,
    vehicle_count: int = 120,
    electric_vehicle_count: int = 24,
    simulation_duration_seconds: float = 3600.0,
    departure_period_seconds: float = 1800.0,
    charging_stop_seconds: float = 120.0,
    battery_capacity_wh: float = 35000.0,
    initial_battery_charge_wh: float = 10000.0,
    charging_power_w: float = 100000.0,
    seed: int = 42,
    run_id: str = "seed42",
) -> dict[str, object]:
    """Convert a bounded Chennai area, run both variants, and save actual metrics."""
    home = resolve_sumo_home(sumo_home)
    result_file = Path(result_path)
    if result_file.exists():
        raise FileExistsError(f"Refusing to overwrite experiment result: {result_file}")
    route_directory = Path(route_root) / run_id
    output_directory = Path(output_root) / run_id
    if route_directory.exists() or output_directory.exists():
        raise FileExistsError(f"SUMO run ID {run_id!r} already has route or output files.")

    network_file = Path(network_path)
    if not network_file.exists():
        network_file = convert_osm_network(
            osm_path,
            network_file,
            boundary,
            sumo_home=home,
        )
    import sumolib

    sumo_network = sumolib.net.readNet(str(network_file), withInternal=False)
    graph = load_graphml(graphml_path)
    candidates = generate_candidates(graph, candidate_count, seed=seed)
    candidate_by_id = {candidate.station_id: candidate for candidate in candidates}
    if station_id not in candidate_by_id:
        raise ValueError(f"Station {station_id!r} is not in the generated candidate set.")
    with Path(placement_result_path).open(encoding="utf-8") as handle:
        placement_result = json.load(handle)
    greedy_result = next(
        (item for item in placement_result["results"] if item["algorithm"] == "greedy"),
        None,
    )
    if greedy_result is None or station_id not in greedy_result["selected_station_ids"]:
        raise ValueError(f"Station {station_id!r} is not selected in the saved greedy placement.")
    station = candidate_by_id[station_id]
    station_edge = find_charging_edge(sumo_network, station.longitude, station.latitude)

    files = build_scenario_files(
        sumo_network,
        station_edge,
        route_directory,
        charging_station_id=f"CS_{station.station_id}",
        vehicle_count=vehicle_count,
        electric_vehicle_count=electric_vehicle_count,
        simulation_duration_seconds=departure_period_seconds,
        seed=seed,
        charging_stop_seconds=charging_stop_seconds,
        battery_capacity_wh=battery_capacity_wh,
        initial_battery_charge_wh=initial_battery_charge_wh,
        charging_power_w=charging_power_w,
    )
    baseline_run = run_sumo_scenario(
        scenario_name="baseline",
        network_file=network_file,
        route_file=files.baseline_route_file,
        output_directory=output_directory / "baseline",
        sumo_home=home,
        seed=seed,
        end_time_seconds=simulation_duration_seconds,
    )
    charging_run = run_sumo_scenario(
        scenario_name="charging",
        network_file=network_file,
        route_file=files.charging_route_file,
        output_directory=output_directory / "charging",
        sumo_home=home,
        additional_file=files.charging_station_file,
        seed=seed,
        end_time_seconds=simulation_duration_seconds,
    )
    baseline_metrics = extract_simulation_metrics(
        baseline_run.tripinfo_file,
        simulation_duration_seconds=simulation_duration_seconds,
    )
    charging_metrics = extract_simulation_metrics(
        charging_run.tripinfo_file,
        charging_events_file=charging_run.charging_events_file,
        simulation_duration_seconds=simulation_duration_seconds,
    )
    electric_ids = {trip.vehicle_id for trip in files.trips if trip.is_electric}
    comparison = compare_simulation_metrics(baseline_metrics, charging_metrics, electric_ids)
    version_result = subprocess.run(
        [str(sumo_binary(home)), "--version"], capture_output=True, text=True, check=False
    )
    version = (version_result.stdout.splitlines() or ["unknown"])[0]
    report: dict[str, object] = {
        "parameters": {
            "sumo_version": version,
            "station_id": station.station_id,
            "station_network_node": station.network_node,
            "station_latitude": station.latitude,
            "station_longitude": station.longitude,
            "charging_station_edge_id": files.charging_edge_id,
            "network_boundary": list(boundary),
            "network_nodes": len(sumo_network.getNodes()),
            "network_edges": len(sumo_network.getEdges()),
            "vehicle_count": vehicle_count,
            "electric_vehicle_count": electric_vehicle_count,
            "simulation_duration_seconds": simulation_duration_seconds,
            "departure_period_seconds": departure_period_seconds,
            "charging_stop_seconds": charging_stop_seconds,
            "battery_capacity_wh": battery_capacity_wh,
            "initial_battery_charge_wh": initial_battery_charge_wh,
            "charging_power_w": charging_power_w,
            "seed": seed,
            "run_id": run_id,
        },
        "demand_is_synthetic": True,
        "traffic_demand_matched": True,
        "selected_charging_station_ids": [station.station_id],
        "baseline": baseline_metrics,
        "charging_scenario": charging_metrics,
        "comparison_charging_minus_baseline": comparison,
        "simulator_steps": {
            "baseline": baseline_run.steps,
            "charging_scenario": charging_run.steps,
        },
    }
    result_file.parent.mkdir(parents=True, exist_ok=True)
    with result_file.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    return report
