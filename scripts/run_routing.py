"""Run a battery-aware route demo on the cached Chennai road graph."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from evopt.data.candidate_generator import generate_candidates
from evopt.data.graph_builder import load_graphml
from evopt.optimization.classical.greedy_solver import solve_greedy
from evopt.optimization.constraints import PlacementConstraints
from evopt.optimization.objectives import build_placement_problem
from evopt.routing.battery_model import BatteryModel
from evopt.routing.route_optimizer import plan_route
from run_optimization import _load_demand


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--network",
        type=Path,
        default=Path("data/networks/chennai_tamil_nadu_india_drive.graphml"),
    )
    parser.add_argument(
        "--demand", type=Path, default=Path("data/demand/synthetic_demand.csv")
    )
    parser.add_argument("--origin-index", type=int, default=0)
    parser.add_argument("--destination-index", type=int, default=249)
    parser.add_argument("--candidate-count", type=int, default=20)
    parser.add_argument("--station-budget", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--capacity-kwh", type=float, default=40.0)
    parser.add_argument("--initial-soc-percent", type=float, default=60.0)
    parser.add_argument("--consumption-kwh-per-km", type=float, default=0.20)
    parser.add_argument("--reserve-soc-percent", type=float, default=10.0)
    parser.add_argument("--average-speed-kph", type=float, default=30.0)
    parser.add_argument("--charging-power-kw", type=float, default=50.0)
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional new JSON output path; existing paths are never overwritten.",
    )
    args = parser.parse_args()

    graph = load_graphml(args.network)
    demand = _load_demand(args.demand, graph)
    if not demand:
        parser.error("The demand file contains no points.")
    if not 0 <= args.origin_index < len(demand):
        parser.error(f"origin-index must be between 0 and {len(demand) - 1}.")
    if not 0 <= args.destination_index < len(demand):
        parser.error(f"destination-index must be between 0 and {len(demand) - 1}.")
    if args.candidate_count < 1:
        parser.error("candidate-count must be at least one.")

    candidates = generate_candidates(graph, args.candidate_count, seed=args.seed)
    placement_problem = build_placement_problem(graph, demand, candidates)
    constraints = PlacementConstraints(station_budget=args.station_budget)
    placement = solve_greedy(placement_problem, constraints)
    origin = demand[args.origin_index]
    destination = demand[args.destination_index]
    battery = BatteryModel(
        capacity_kwh=args.capacity_kwh,
        initial_soc_percent=args.initial_soc_percent,
        consumption_kwh_per_km=args.consumption_kwh_per_km,
        reserve_soc_percent=args.reserve_soc_percent,
    )
    route = plan_route(
        graph,
        origin.network_node,
        destination.network_node,
        battery,
        placement.selected_sites,
        average_speed_kph=args.average_speed_kph,
        charging_power_kw=args.charging_power_kw,
    )
    payload = {
        "parameters": {
            "origin_index": args.origin_index,
            "destination_index": args.destination_index,
            "candidate_count": args.candidate_count,
            "station_budget": args.station_budget,
            "seed": args.seed,
            "battery": asdict(battery),
            "average_speed_kph": args.average_speed_kph,
            "charging_power_kw": args.charging_power_kw,
        },
        "demand_is_synthetic": origin.synthetic and destination.synthetic,
        "origin_demand_id": origin.demand_id,
        "destination_demand_id": destination.demand_id,
        "selected_station_ids": [site.station_id for site in placement.selected_sites],
        "route": asdict(route),
    }
    rendered = json.dumps(payload, indent=2)
    if args.output is None:
        print(rendered)
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as handle:
            handle.write(rendered + "\n")
        print(f"Saved route result to {args.output}")


if __name__ == "__main__":
    main()
