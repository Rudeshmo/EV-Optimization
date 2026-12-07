"""Greedy maximum-coverage station placement baseline."""

from __future__ import annotations

from time import perf_counter

import numpy as np

from evopt.core.schemas import PlacementResult
from evopt.optimization.constraints import PlacementConstraints
from evopt.optimization.objectives import PlacementProblem, make_result


def solve_greedy(
    problem: PlacementProblem,
    constraints: PlacementConstraints,
) -> PlacementResult:
    """Choose the feasible site with the largest positive marginal objective gain."""
    started_at = perf_counter()
    scores = problem.service_scores
    covered_score = np.zeros(len(problem.demand_points), dtype=float)
    remaining = set(range(len(problem.candidates)))
    selected: list[int] = []
    current_cost = 0.0
    while remaining and len(selected) < constraints.station_budget:
        best_index: int | None = None
        best_gain = 0.0
        for candidate_index in sorted(remaining):
            candidate = problem.candidates[candidate_index]
            if (
                constraints.installation_budget is not None
                and current_cost + candidate.installation_cost > constraints.installation_budget + 1e-9
            ):
                continue
            marginal = np.maximum(covered_score, scores[:, candidate_index]) - covered_score
            gain = float(marginal.sum() - problem.installation_cost_penalty * candidate.installation_cost)
            if gain > best_gain + 1e-12:
                best_gain = gain
                best_index = candidate_index
        if best_index is None:
            break
        selected.append(best_index)
        current_cost += problem.candidates[best_index].installation_cost
        covered_score = np.maximum(covered_score, scores[:, best_index])
        remaining.remove(best_index)

    selected_sites = [problem.candidates[index] for index in selected]
    return make_result(
        problem,
        selected,
        algorithm="greedy",
        feasible=constraints.is_feasible(selected_sites),
        started_at=started_at,
    )
