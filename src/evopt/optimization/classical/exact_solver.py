"""Exhaustive exact solver for small placement instances."""

from __future__ import annotations

from itertools import combinations
from math import comb
from time import perf_counter

from evopt.core.schemas import PlacementResult
from evopt.optimization.constraints import PlacementConstraints
from evopt.optimization.objectives import PlacementProblem, make_result


def solve_exact(
    problem: PlacementProblem,
    constraints: PlacementConstraints,
    *,
    max_assignments: int = 1_000_000,
) -> PlacementResult:
    """Enumerate every feasible station subset (intended for small instances)."""
    n = len(problem.candidates)
    k = min(constraints.station_budget, n)
    assignment_count = sum(comb(n, size) for size in range(k + 1))
    if assignment_count > max_assignments:
        raise ValueError(
            f"Exact solve requires {assignment_count:,} subsets, above limit {max_assignments:,}."
        )
    started_at = perf_counter()
    best_selection: tuple[int, ...] = ()
    best_objective, _ = problem.evaluate(best_selection)
    for size in range(1, k + 1):
        for selection in combinations(range(n), size):
            sites = [problem.candidates[index] for index in selection]
            if not constraints.is_feasible(sites):
                continue
            objective, _ = problem.evaluate(selection)
            if objective > best_objective + 1e-12:
                best_objective = objective
                best_selection = selection
    return make_result(
        problem,
        best_selection,
        algorithm="exact",
        feasible=constraints.is_feasible(
            [problem.candidates[index] for index in best_selection]
        ),
        started_at=started_at,
    )
