"""Run matched baseline and EV-charging scenarios in SUMO with TraCI."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from evopt.simulation.simulation_service import run_simulation_comparison


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sumo-home", type=Path, help="SUMO install directory or set SUMO_HOME.")
    parser.add_argument("--osm", type=Path, default=Path("data/raw/chennai_roads.osm"))
    parser.add_argument(
        "--graphml", type=Path,
        default=Path("data/networks/chennai_tamil_nadu_india_drive.graphml"),
    )
    parser.add_argument(
        "--network", type=Path,
        default=Path("simulation/sumo/networks/chennai_sumo_region.net.xml"),
    )
    parser.add_argument(
        "--placement-result", type=Path,
        default=Path("experiments/results/chennai_classical_seed42.json"),
    )
    parser.add_argument("--station-id", default="S0007")
    parser.add_argument("--candidate-count", type=int, default=12)
    parser.add_argument("--vehicle-count", type=int, default=120)
    parser.add_argument("--electric-vehicle-count", type=int, default=24)
    parser.add_argument("--simulation-duration", type=float, default=3600.0)
    parser.add_argument("--departure-period", type=float, default=1800.0)
    parser.add_argument("--charging-stop-seconds", type=float, default=120.0)
    parser.add_argument("--battery-capacity-wh", type=float, default=35000.0)
    parser.add_argument("--initial-charge-wh", type=float, default=10000.0)
    parser.add_argument("--charging-power-w", type=float, default=100000.0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--run-id", default="seed42")
    parser.add_argument(
        "--output", type=Path,
        default=Path("experiments/results/chennai_sumo_seed42.json"),
        help="New JSON result path; existing result files are never overwritten.",
    )
    parser.add_argument(
        "--boundary", type=float, nargs=4,
        default=(80.23, 12.885, 80.28, 12.935),
        metavar=("WEST", "SOUTH", "EAST", "NORTH"),
    )
    args = parser.parse_args()

    report = run_simulation_comparison(
        sumo_home=args.sumo_home,
        osm_path=args.osm,
        network_path=args.network,
        route_root="simulation/sumo/routes",
        output_root="simulation/sumo/outputs",
        result_path=args.output,
        placement_result_path=args.placement_result,
        graphml_path=args.graphml,
        boundary=tuple(args.boundary),
        station_id=args.station_id,
        candidate_count=args.candidate_count,
        vehicle_count=args.vehicle_count,
        electric_vehicle_count=args.electric_vehicle_count,
        simulation_duration_seconds=args.simulation_duration,
        departure_period_seconds=args.departure_period,
        charging_stop_seconds=args.charging_stop_seconds,
        battery_capacity_wh=args.battery_capacity_wh,
        initial_battery_charge_wh=args.initial_charge_wh,
        charging_power_w=args.charging_power_w,
        seed=args.seed,
        run_id=args.run_id,
    )
    summary_keys = (
        "completed_vehicles",
        "throughput_vehicles_per_hour",
        "average_travel_time_seconds",
        "average_waiting_time_seconds",
        "average_time_loss_seconds",
        "average_route_length_m",
        "completed_electric_vehicles",
        "electric_average_travel_time_seconds",
        "charging_event_count",
        "vehicles_charged",
        "total_energy_charged_wh",
        "average_charging_duration_seconds",
    )
    concise_report = {
        "parameters": report["parameters"],
        "demand_is_synthetic": report["demand_is_synthetic"],
        "traffic_demand_matched": report["traffic_demand_matched"],
        "selected_charging_station_ids": report["selected_charging_station_ids"],
        "baseline": {key: report["baseline"][key] for key in summary_keys},
        "charging_scenario": {
            key: report["charging_scenario"][key] for key in summary_keys
        },
        "comparison_charging_minus_baseline": report[
            "comparison_charging_minus_baseline"
        ],
        "simulator_steps": report["simulator_steps"],
        "result_file": str(args.output),
    }
    print(json.dumps(concise_report, indent=2))


if __name__ == "__main__":
    main()
