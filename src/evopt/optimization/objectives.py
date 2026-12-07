"""Transparent weighted coverage and access-distance objective."""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter
from collections.abc import Sequence

import networkx as nx
import numpy as np

from evopt.core.schemas import CandidateSite, PlacementResult
from evopt.demand.demand_model import DemandPoint


@dataclass(frozen=True, slots=True)
class PlacementProblem:
    """Maximum weighted coverage with an access-distance and install-cost penalty.

    A demand point within ``coverage_radius_m`` earns its demand weight multiplied
    by ``max(0, 1 - distance_penalty * distance / radius)``. The best station
    score is counted once per demand point. The objective subtracts
    ``installation_cost_penalty * installation_cost`` per selected site.
    """

    demand_points: tuple[DemandPoint, ...]
    candidates: tuple[CandidateSite, ...]
    distances_m: np.ndarray
    coverage_radius_m: float
    distance_penalty: float = 0.25
    installation_cost_penalty: float = 0.02

    def __post_init__(self) -> None:
        expected_shape = (len(self.demand_points), len(self.candidates))
        if self.distances_m.shape != expected_shape:
            raise ValueError(f"distances_m must have shape {expected_shape}.")
        if np.isnan(self.distances_m).any() or (self.distances_m < 0).any():
            raise ValueError("distances_m must contain non-negative values or infinity.")
        demand_weights = np.asarray([point.demand_weight for point in self.demand_points])
        if not np.isfinite(demand_weights).all() or (demand_weights < 0).any():
            raise ValueError("Demand weights must be finite and non-negative.")
        if len({site.station_id for site in self.candidates}) != len(self.candidates):
            raise ValueError("Candidate station IDs must be unique.")
        if not np.isfinite(self.coverage_radius_m) or self.coverage_radius_m <= 0:
            raise ValueError("coverage_radius_m must be a finite positive number.")
        if not np.isfinite(self.distance_penalty) or self.distance_penalty < 0:
            raise ValueError("distance_penalty must be finite and non-negative.")
        if (
            not np.isfinite(self.installation_cost_penalty)
            or self.installation_cost_penalty < 0
        ):
            raise ValueError("installation_cost_penalty must be finite and non-negative.")

    @property
    def service_scores(self) -> np.ndarray:
        """Matrix of positive utility for assigning each demand point to a site."""
        weights = np.asarray([point.demand_weight for point in self.demand_points])[:, None]
        within_radius = self.distances_m <= self.coverage_radius_m
        distance_ratio = np.zeros_like(self.distances_m)
        np.divide(
            self.distances_m,
            self.coverage_radius_m,
            out=distance_ratio,
            where=within_radius,
        )
        quality = np.maximum(0.0, 1.0 - self.distance_penalty * distance_ratio)
        return np.where(within_radius, weights * quality, 0.0)

    def evaluate(self, selected_indices: Sequence[int]) -> tuple[float, dict[str, int | float | None]]:
        """Evaluate a station set under the shared objective and metrics."""
        selected = tuple(dict.fromkeys(int(index) for index in selected_indices))
        if any(index < 0 or index >= len(self.candidates) for index in selected):
            raise IndexError("selected candidate index is out of range.")
        if selected:
            distances = self.distances_m[:, selected]
            nearest = distances.min(axis=1)
            utilities = self.service_scores[:, selected].max(axis=1)
        else:
            nearest = np.full(len(self.demand_points), np.inf)
            utilities = np.zeros(len(self.demand_points), dtype=float)
        weights = np.asarray([point.demand_weight for point in self.demand_points], dtype=float)
        covered = nearest <= self.coverage_radius_m
        covered_weight = float(weights[covered].sum())
        total_weight = float(weights.sum())
        average_distance = (
            float(np.average(nearest[covered], weights=weights[covered])) if covered.any() else None
        )
        installation_cost = sum(self.candidates[index].installation_cost for index in selected)
        objective = float(utilities.sum() - self.installation_cost_penalty * installation_cost)
        metrics: dict[str, int | float | None] = {
            "covered_demand_weight": covered_weight,
            "weighted_coverage_fraction": covered_weight / total_weight if total_weight else 0.0,
            "average_access_distance_m": average_distance,
            "total_installation_cost": float(installation_cost),
            "selected_station_count": len(selected),
        }
        return objective, metrics


def build_placement_problem(
    graph: nx.Graph,
    demand_points: Sequence[DemandPoint],
    candidates: Sequence[CandidateSite],
    *,
    coverage_radius_m: float = 5000.0,
    distance_penalty: float = 0.25,
    installation_cost_penalty: float = 0.02,
) -> PlacementProblem:
    """Compute directed demand-to-station shortest road distances once.

    For directed drive graphs, searches run from each candidate on the reversed
    graph, yielding distances from demand nodes to the candidate in the original
    direction of travel. Distances beyond the service radius are unnecessary.
    """
    if len({site.station_id for site in candidates}) != len(candidates):
        raise ValueError("Candidate station IDs must be unique.")
    missing_demand_nodes = [
        point.network_node for point in demand_points if point.network_node not in graph
    ]
    if missing_demand_nodes:
        raise ValueError(
            f"{len(missing_demand_nodes)} demand points reference nodes outside the graph."
        )
    search_graph = graph.reverse(copy=False) if graph.is_directed() else graph
    distances = np.full((len(demand_points), len(candidates)), np.inf, dtype=float)
    demand_index = {point.network_node: index for index, point in enumerate(demand_points)}
    for candidate_index, candidate in enumerate(candidates):
        if candidate.network_node not in graph:
            raise ValueError(f"Candidate {candidate.station_id} references a node outside the graph.")
        lengths = nx.single_source_dijkstra_path_length(
            search_graph,
            candidate.network_node,
            cutoff=coverage_radius_m,
            weight="length",
        )
        for node, distance in lengths.items():
            index = demand_index.get(node)
            if index is not None:
                distances[index, candidate_index] = float(distance)
    return PlacementProblem(
        demand_points=tuple(demand_points),
        candidates=tuple(candidates),
        distances_m=distances,
        coverage_radius_m=coverage_radius_m,
        distance_penalty=distance_penalty,
        installation_cost_penalty=installation_cost_penalty,
    )


def make_result(
    problem: PlacementProblem,
    selected_indices: Sequence[int],
    *,
    algorithm: str,
    feasible: bool,
    started_at: float,
) -> PlacementResult:
    """Build a common solver result object."""
    objective, metrics = problem.evaluate(selected_indices)
    return PlacementResult(
        algorithm=algorithm,
        selected_sites=tuple(problem.candidates[index] for index in selected_indices),
        objective_value=objective,
        feasible=feasible,
        runtime_seconds=perf_counter() - started_at,
        metrics=metrics,
    )
