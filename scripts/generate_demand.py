"""Generate reproducible synthetic Chennai EV demand from a cached GraphML network."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from evopt.data.graph_builder import load_graphml
from evopt.demand.demand_analyzer import summarize_demand
from evopt.demand.demand_generator import generate_demand


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--network",
        type=Path,
        default=Path("data/networks/chennai_tamil_nadu_india_drive.graphml"),
    )
    parser.add_argument("--output", type=Path, default=Path("data/demand/synthetic_demand.csv"))
    parser.add_argument("--count", type=int, default=250)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    graph = load_graphml(args.network)
    demand = generate_demand(graph, args.count, seed=args.seed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(demand[0].to_record()) if demand else [
            "demand_id", "latitude", "longitude", "charging_demand_kwh", "demand_weight", "network_node", "synthetic"
        ])
        writer.writeheader()
        writer.writerows(point.to_record() for point in demand)
    print({"output": str(args.output), "summary": summarize_demand(demand)})


if __name__ == "__main__":
    main()
