"""Generate reproducible synthetic Chennai EV demand from a cached GraphML network."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from evopt.data.graph_builder import load_graphml
from evopt.demand.demand_analyzer import summarize_demand
from evopt.demand.demand_generator import generate_demand
from evopt.demand.geography import (
    DEFAULT_CHENNAI_LOCALITIES,
    DEFAULT_LANDMARK_RADIUS_M,
    load_locality_boundaries,
    load_mapped_landmarks,
)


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
    parser.add_argument(
        "--localities",
        nargs="+",
        default=DEFAULT_CHENNAI_LOCALITIES,
        choices=DEFAULT_CHENNAI_LOCALITIES,
    )
    parser.add_argument(
        "--boundaries", type=Path, default=Path("data/processed/chennai_localities.geojson")
    )
    parser.add_argument(
        "--landmarks", type=Path, default=Path("data/processed/chennai_landmarks.geojson")
    )
    parser.add_argument("--landmark-radius-m", type=float, default=DEFAULT_LANDMARK_RADIUS_M)
    args = parser.parse_args()

    graph = load_graphml(args.network)
    boundaries = load_locality_boundaries(args.boundaries, tuple(args.localities))
    landmarks = load_mapped_landmarks(args.landmarks)
    demand = generate_demand(
        graph,
        args.count,
        boundaries=boundaries,
        landmarks=landmarks,
        seed=args.seed,
        max_landmark_distance_m=args.landmark_radius_m,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=list(demand[0].to_record()) if demand else [
                "demand_id",
                "latitude",
                "longitude",
                "charging_demand_kwh",
                "demand_weight",
                "network_node",
                "synthetic",
                "locality",
                "nearest_landmark",
                "nearest_landmark_distance_m",
                "landmark_osm_type",
                "landmark_osm_id",
            ],
        )
        writer.writeheader()
        writer.writerows(point.to_record() for point in demand)
    print(
        {
            "output": str(args.output),
            "summary": summarize_demand(demand),
            "locality_counts": {
                locality: sum(point.locality == locality for point in demand)
                for locality in args.localities
            },
            "mapped_landmark_matches": sum(point.nearest_landmark is not None for point in demand),
        }
    )


if __name__ == "__main__":
    main()
