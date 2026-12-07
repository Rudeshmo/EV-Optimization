"""Cached data access and optimization services for the Streamlit app."""

from __future__ import annotations

import json
from pathlib import Path

import networkx as nx
import pandas as pd
import streamlit as st

from evopt.core.schemas import CandidateSite, PlacementResult
from evopt.data.candidate_generator import generate_candidates
from evopt.data.graph_builder import load_graphml
from evopt.demand.demand_model import DemandPoint
from evopt.optimization.classical.exact_solver import solve_exact
from evopt.optimization.classical.greedy_solver import solve_greedy
from evopt.optimization.classical.ortools_solver import solve_ortools
from evopt.optimization.constraints import PlacementConstraints
from evopt.optimization.objectives import PlacementProblem, build_placement_problem

PROJECT_ROOT = Path(__file__).resolve().parents[2]
GRAPH_PATH = PROJECT_ROOT / "data/networks/chennai_tamil_nadu_india_drive.graphml"
DEMAND_PATH = PROJECT_ROOT / "data/demand/synthetic_demand.csv"
RESULTS_PATH = PROJECT_ROOT / "experiments/results"


def missing_data_paths() -> list[Path]:
    return [path for path in (GRAPH_PATH, DEMAND_PATH) if not path.is_file()]


def require_local_data() -> None:
    missing = missing_data_paths()
    if not missing:
        return
    st.warning("The local Chennai network or synthetic demand data is missing.")
    st.write("From the repository root, run these commands to download and prepare the demo data:")
    st.code(
        "python scripts/download_network.py\n"
        "python scripts/generate_demand.py --count 250 --seed 42",
        language="powershell",
    )
    st.caption("The downloaded OSM and generated files remain local and are not committed to Git.")
    st.stop()


@st.cache_resource(show_spinner="Loading Chennai road network…")
def get_graph() -> nx.MultiDiGraph:
    if not GRAPH_PATH.is_file():
        raise FileNotFoundError(f"Road graph not found: {GRAPH_PATH}")
    return load_graphml(GRAPH_PATH)


@st.cache_data(show_spinner="Loading synthetic demand…")
def get_demand_frame() -> pd.DataFrame:
    if not DEMAND_PATH.is_file():
        raise FileNotFoundError(f"Demand file not found: {DEMAND_PATH}")
    frame = pd.read_csv(DEMAND_PATH, dtype={"network_node": "string"})
    required = {
        "demand_id",
        "latitude",
        "longitude",
        "charging_demand_kwh",
        "demand_weight",
        "network_node",
        "synthetic",
    }
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Demand file is missing columns: {', '.join(sorted(missing))}")
    return frame


def _resolve_node_id(raw_node_id: object, graph: nx.Graph) -> str | int:
    raw = str(raw_node_id)
    if raw in graph:
        return raw
    try:
        numeric = int(raw)
    except ValueError:
        return raw
    return numeric if numeric in graph else raw


@st.cache_resource(show_spinner="Preparing demand points…")
def get_dashboard_data() -> tuple[nx.MultiDiGraph, pd.DataFrame, tuple[DemandPoint, ...]]:
    graph = get_graph()
    frame = get_demand_frame()
    points = tuple(
        DemandPoint(
            demand_id=str(row.demand_id),
            latitude=float(row.latitude),
            longitude=float(row.longitude),
            charging_demand_kwh=float(row.charging_demand_kwh),
            demand_weight=float(row.demand_weight),
            network_node=_resolve_node_id(row.network_node, graph),
            synthetic=str(row.synthetic).lower() == "true",
        )
        for row in frame.itertuples(index=False)
    )
    return graph, frame, points


@st.cache_resource(show_spinner="Calculating station placement…")
def get_placement_results(
    *,
    candidate_count: int,
    station_budget: int,
    coverage_radius_m: float,
    seed: int,
) -> tuple[tuple[CandidateSite, ...], tuple[PlacementResult, ...]]:
    graph, _, demand = get_dashboard_data()
    candidates = tuple(generate_candidates(graph, candidate_count, seed=seed))
    problem = build_placement_problem(
        graph,
        demand,
        candidates,
        coverage_radius_m=coverage_radius_m,
    )
    constraints = PlacementConstraints(station_budget=station_budget)
    results = (
        solve_greedy(problem, constraints),
        solve_exact(problem, constraints),
        solve_ortools(problem, constraints),
    )
    return candidates, results


@st.cache_data(show_spinner=False)
def load_json_report(filename: str) -> dict[str, object]:
    path = RESULTS_PATH / filename
    if not path.is_file():
        return {}
    try:
        with path.open(encoding="utf-8") as handle:
            report = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return {}
    return report if isinstance(report, dict) else {}


@st.cache_resource(show_spinner="Building road-distance matrix…")
def get_placement_problem(
    candidate_count: int,
    coverage_radius_m: float,
    seed: int,
) -> tuple[tuple[CandidateSite, ...], PlacementProblem]:
    graph, _, demand = get_dashboard_data()
    candidates = tuple(generate_candidates(graph, candidate_count, seed=seed))
    problem = build_placement_problem(
        graph,
        demand,
        candidates,
        coverage_radius_m=coverage_radius_m,
    )
    return candidates, problem
