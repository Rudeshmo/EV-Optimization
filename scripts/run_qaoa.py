"""Run a small QAOA experiment on cached Chennai road and demand data."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from evopt.data.candidate_generator import generate_candidates
from evopt.data.graph_builder import load_graphml
from evopt.optimization.classical.exact_solver import solve_exact
from evopt.optimization.classical.greedy_solver import solve_greedy
from evopt.optimization.constraints import PlacementConstraints
from evopt.optimization.objectives import build_placement_problem
from evopt.optimization.quantum.qaoa_solver import solve_qaoa
from evopt.optimization.qubo.encoder import encode_placement_problem
from evopt.optimization.qubo.validator import validate_placement_encoding
from run_optimization import _load_demand


def _select_nearby_demand(demand, candidates, count: int):
    """Choose a small spatial spread of demand points nearest candidate sites."""
    if count < 1 or count > len(demand):
        raise ValueError("demand-count must be between 1 and available demand rows.")
    available = set(range(len(demand)))
    chosen = []
    for site in candidates:
        if len(chosen) >= count:
            break
        target_lat = np.radians(site.latitude)
        target_lon = site.longitude
        distances = []
        for index in sorted(available):
            point = demand[index]
            lat = np.radians(point.latitude)
            dlat = lat - target_lat
            dlon = np.radians(point.longitude - target_lon)
            a = np.sin(dlat / 2) ** 2 + np.cos(lat) * np.cos(target_lat) * np.sin(dlon / 2) ** 2
            distances.append((float(a), index))
        if distances:
            _, nearest_index = min(distances)
            chosen.append(nearest_index)
            available.remove(nearest_index)
    if len(chosen) < count:
        for index in sorted(available):
            chosen.append(index)
            if len(chosen) == count:
                break
    return [demand[index] for index in chosen]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--network", type=Path,
        default=Path("data/networks/chennai_tamil_nadu_india_drive.graphml"),
    )
    parser.add_argument(
        "--demand", type=Path, default=Path("data/demand/synthetic_demand.csv")
    )
    parser.add_argument("--candidate-count", type=int, default=3)
    parser.add_argument("--demand-count", type=int, default=2)
    parser.add_argument("--station-budget", type=int, default=1)
    parser.add_argument("--coverage-radius-m", type=float, default=5000.0)
    parser.add_argument("--depth", type=int, default=1)
    parser.add_argument("--shots", type=int, default=512)
    parser.add_argument("--max-iterations", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max-qubits", type=int, default=18)
    parser.add_argument("--output", type=Path, help="Optional new JSON path; existing paths are never overwritten.")
    args = parser.parse_args()

    graph = load_graphml(args.network)
    demand = _load_demand(args.demand, graph)
    if args.candidate_count < 1:
        parser.error("candidate-count must be at least one.")
    candidates = generate_candidates(graph, args.candidate_count, seed=args.seed)
    selected_demand = _select_nearby_demand(demand, candidates, args.demand_count)
    problem = build_placement_problem(
        graph,
        selected_demand,
        candidates,
        coverage_radius_m=args.coverage_radius_m,
    )
    constraints = PlacementConstraints(station_budget=args.station_budget)
    encoding = encode_placement_problem(problem, constraints)
    validation = validate_placement_encoding(
        problem,
        constraints,
        encoding,
        max_variables=args.max_qubits,
    )
    qaoa = solve_qaoa(
        problem,
        constraints,
        encoding=encoding,
        depth=args.depth,
        shots=args.shots,
        max_iterations=args.max_iterations,
        seed=args.seed,
        max_qubits=args.max_qubits,
    )
    classical = solve_greedy(problem, constraints)
    exact = solve_exact(problem, constraints)
    payload = {
        "parameters": {
            "candidate_count": args.candidate_count,
            "demand_count": args.demand_count,
            "station_budget": args.station_budget,
            "coverage_radius_m": args.coverage_radius_m,
            "depth": args.depth,
            "shots": args.shots,
            "max_iterations": args.max_iterations,
            "seed": args.seed,
            "qubo_qubits": encoding.model.num_variables,
        },
        "demand_is_synthetic": all(point.synthetic for point in selected_demand),
        "qubo_validation": validation,
        "qaoa": {
            "selected_station_ids": qaoa.selected_station_ids,
            "objective_value": qaoa.objective_value,
            "feasible": qaoa.feasible,
            "qubit_count": qaoa.qubit_count,
            "circuit_depth": qaoa.circuit_depth,
            "optimization_iterations": qaoa.optimization_iterations,
            "runtime_seconds": qaoa.runtime_seconds,
            "expected_qubo_energy": qaoa.expected_qubo_energy,
            "measurement_counts": qaoa.measurement_counts,
        },
        "classical_greedy": {
            "selected_station_ids": [site.station_id for site in classical.selected_sites],
            "objective_value": classical.objective_value,
            "feasible": classical.feasible,
            "runtime_seconds": classical.runtime_seconds,
        },
        "classical_exact": {
            "selected_station_ids": [site.station_id for site in exact.selected_sites],
            "objective_value": exact.objective_value,
            "feasible": exact.feasible,
            "runtime_seconds": exact.runtime_seconds,
        },
        "fallback_used": not qaoa.feasible,
    }
    rendered = json.dumps(payload, indent=2)
    if args.output is None:
        print(rendered)
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as handle:
            handle.write(rendered + "\n")
        print(f"Saved QAOA experiment to {args.output}")


if __name__ == "__main__":
    main()
