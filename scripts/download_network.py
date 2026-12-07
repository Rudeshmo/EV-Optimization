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
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Download and validate a new graph even when a cached GraphML file exists.",
    )
    parser.add_argument(
        "--bbox",
        nargs=4,
        type=float,
        metavar=("WEST", "SOUTH", "EAST", "NORTH"),
        default=(80.05, 12.82, 80.36, 13.27),
        help="OSMnx bounding box; defaults to Chennai study areas including Tambaram.",
    )
    parser.add_argument(
        "--overpass-url", default="https://ovp.dresel.systems/api-as",
        help="Overpass API root URL (without /interpreter).",
    )
    parser.add_argument(
        "--user-agent", default="EVOptimizationDemo/0.1 (research prototype)",
        help="Identify this client to the public Overpass service.",
    )
    args = parser.parse_args()
    graph = load_road_network(
        args.study_area,
        cache_dir=args.cache_dir,
        offline=args.offline,
        bbox=args.bbox,
        overpass_url=args.overpass_url,
        http_user_agent=args.user_agent,
        overpass_rate_limit=False,
        refresh=args.refresh,
    )
    print({"validation": validate_graph(graph), "statistics": graph_statistics(graph)})


if __name__ == "__main__":
    main()
