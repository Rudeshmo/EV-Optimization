"""Run classical EV charging station placement baselines."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import networkx as nx

from evopt.data.candidate_generator import generate_candidates
from evopt.data.graph_builder import load_graphml
from evopt.demand.demand_model import DemandPoint
from evopt.optimization.classical.exact_solver import solve_exact
from evopt.optimization.classical.greedy_solver import solve_greedy
from evopt.optimization.classical.ortools_solver import solve_ortools
from evopt.optimization.constraints import PlacementConstraints
from evopt.optimization.objectives import build_placement_problem


def _load_demand(path: Path, graph: nx.Graph) -> list[DemandPoint]:
    """Read demand and resolve CSV node IDs to the types used by GraphML."""
    with path.open(newline="", encoding="utf-8-sig") as handle:
        rows = csv.DictReader(handle)
        def resolve_node_id(raw_node_id: str) -> str | int:
            if raw_node_id in graph:
                return raw_node_id
            try:
                numeric_id = int(raw_node_id)
            except ValueError:
                return raw_node_id
            return numeric_id if numeric_id in graph else raw_node_id

        return [
            DemandPoint(
                demand_id=row["demand_id"],
                latitude=float(row["latitude"]),
                longitude=float(row["longitude"]),
                charging_demand_kwh=float(row["charging_demand_kwh"]),
                demand_weight=float(row["demand_weight"]),
                network_node=resolve_node_id(row["network_node"]),
                synthetic=row.get("synthetic", "true").strip().lower() == "true",
                locality=row.get("locality", "").strip(),
                nearest_landmark=row.get("nearest_landmark", "").strip() or None,
                nearest_landmark_distance_m=(
                    float(row["nearest_landmark_distance_m"])
                    if row.get("nearest_landmark_distance_m", "").strip()
                    else None
                ),
                landmark_osm_type=row.get("landmark_osm_type", "").strip() or None,
                landmark_osm_id=row.get("landmark_osm_id", "").strip() or None,
            )
            for row in rows
        ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--network", type=Path,
        default=Path("data/networks/chennai_tamil_nadu_india_drive.graphml"),
    )
    parser.add_argument(
        "--demand", type=Path, default=Path("data/demand/synthetic_demand.csv")
    )
    parser.add_argument("--candidate-count", type=int, default=30)
    parser.add_argument("--station-budget", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--coverage-radius-m", type=float, default=5000.0)
    parser.add_argument("--distance-penalty", type=float, default=0.25)
    parser.add_argument("--installation-cost-penalty", type=float, default=0.02)
    parser.add_argument("--output", type=Path, help="Optional new JSON output path; existing paths are never overwritten.")
    args = parser.parse_args()

    graph = load_graphml(args.network)
    demand = _load_demand(args.demand, graph)
    candidates = generate_candidates(graph, args.candidate_count, seed=args.seed)
    problem = build_placement_problem(
        graph,
        demand,
        candidates,
        coverage_radius_m=args.coverage_radius_m,
        distance_penalty=args.distance_penalty,
        installation_cost_penalty=args.installation_cost_penalty,
    )
    constraints = PlacementConstraints(station_budget=args.station_budget)
    results = [
        solve_greedy(problem, constraints),
        solve_exact(problem, constraints),
        solve_ortools(problem, constraints),
    ]
    payload = {
        "parameters": {
            "candidate_count": args.candidate_count,
            "station_budget": args.station_budget,
            "seed": args.seed,
            "coverage_radius_m": args.coverage_radius_m,
            "distance_penalty": args.distance_penalty,
            "installation_cost_penalty": args.installation_cost_penalty,
        },
        "demand_is_synthetic": all(point.synthetic for point in demand),
        "results": [
            {
                "algorithm": result.algorithm,
                "selected_station_ids": [site.station_id for site in result.selected_sites],
                "objective_value": result.objective_value,
                "feasible": result.feasible,
                "runtime_seconds": result.runtime_seconds,
                "metrics": result.metrics,
            }
            for result in results
        ],
    }
    encoded = json.dumps(payload, indent=2)
    if args.output is None:
        print(encoded)
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as handle:
            handle.write(encoded)
            handle.write("\n")
        print(f"Saved comparison to {args.output}")


if __name__ == "__main__":
    main()
