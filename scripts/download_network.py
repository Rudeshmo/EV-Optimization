"""Download or load a cached Chennai road network."""

from __future__ import annotations

import argparse
from pathlib import Path

from evopt.data.data_validator import validate_graph
from evopt.data.graph_processor import graph_statistics
from evopt.data.osm_loader import load_road_network


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-area", default="Chennai, Tamil Nadu, India")
    parser.add_argument("--cache-dir", type=Path, default=Path("data/networks"))
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    graph = load_road_network(args.study_area, cache_dir=args.cache_dir, offline=args.offline)
    print({"validation": validate_graph(graph), "statistics": graph_statistics(graph)})


if __name__ == "__main__":
    main()
