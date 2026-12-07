"""Encode the classical placement objective and constraints as a QUBO."""

from __future__ import annotations

from dataclasses import dataclass
from math import ceil, log2

import numpy as np

from evopt.optimization.constraints import PlacementConstraints
from evopt.optimization.objectives import PlacementProblem
from evopt.optimization.qubo.model import QUBOBuilder, QUBOModel


@dataclass(frozen=True, slots=True)
class PlacementEncoding:
    """QUBO variable indices needed to interpret a placement assignment."""

    model: QUBOModel
    station_variables: tuple[int, ...]
    assignment_variables: tuple[tuple[int | None, ...], ...]
    unassigned_variables: tuple[int, ...]
    budget_slack_variables: tuple[int, ...]
    station_budget: int
    constraint_penalty: float


def encode_placement_problem(
    problem: PlacementProblem,
    constraints: PlacementConstraints,
    *,
    penalty: float | None = None,
) -> PlacementEncoding:
    """Construct an exact QUBO encoding of the shared coverage objective.

    Variables represent selected stations ``x_j``, demand-to-station assignments
    ``y_ij``, unassigned-demand indicators ``z_i``, and binary slack bits for the
    at-most station budget. Demand assignment and station activation are enforced
    with quadratic penalties. An optional installation-cost ceiling is unsupported
    because the current encoder only provides integer cardinality slack.
    """
    if constraints.installation_budget is not None:
        raise ValueError("QUBO encoding currently supports the station-count budget only.")
    if constraints.station_budget > len(problem.candidates):
        # A larger budget is equivalent to selecting all sites and only increases
        # the number of slack bits without changing the feasible station sets.
        station_budget = len(problem.candidates)
    else:
        station_budget = constraints.station_budget

    scores = problem.service_scores
    names: list[str] = []

    def add_variable(name: str) -> int:
        names.append(name)
        return len(names) - 1

    station_variables = tuple(
        add_variable(f"station:{candidate.station_id}")
        for candidate in problem.candidates
    )
    assignment_variables: list[list[int | None]] = [
        [None] * len(problem.candidates) for _ in problem.demand_points
    ]
    for demand_index, demand in enumerate(problem.demand_points):
        for candidate_index, candidate in enumerate(problem.candidates):
            if scores[demand_index, candidate_index] > 0:
                assignment_variables[demand_index][candidate_index] = add_variable(
                    f"assign:{demand.demand_id}:{candidate.station_id}"
                )
    unassigned_variables = tuple(
        add_variable(f"unassigned:{demand.demand_id}")
        for demand in problem.demand_points
    )
    slack_count = ceil(log2(station_budget + 1)) if station_budget > 0 else 0
    budget_slack_variables = tuple(
        add_variable(f"budget_slack:{bit}") for bit in range(slack_count)
    )

    objective_span_bound = float(scores.sum()) + problem.installation_cost_penalty * sum(
        candidate.installation_cost for candidate in problem.candidates
    )
    constraint_penalty = (
        float(penalty)
        if penalty is not None
        else objective_span_bound + max(1.0, objective_span_bound * 1e-6)
    )
    if not np.isfinite(constraint_penalty) or constraint_penalty <= objective_span_bound:
        raise ValueError(
            "penalty must be finite and greater than the objective span bound "
            f"({objective_span_bound:.6g})."
        )

    builder = QUBOBuilder(names)
    for candidate_index, candidate in enumerate(problem.candidates):
        builder.add_linear(
            station_variables[candidate_index],
            problem.installation_cost_penalty * candidate.installation_cost,
        )

    for demand_index, demand in enumerate(problem.demand_points):
        assigned_terms: dict[int, float] = {
            unassigned_variables[demand_index]: 1.0,
        }
        for candidate_index, candidate in enumerate(problem.candidates):
            assignment_variable = assignment_variables[demand_index][candidate_index]
            if assignment_variable is None:
                continue
            score = float(scores[demand_index, candidate_index])
            builder.add_linear(assignment_variable, -score)
            assigned_terms[assignment_variable] = 1.0

            # P*y*(1-x) = P*y - P*y*x; zero exactly when y <= x.
            builder.add_linear(assignment_variable, constraint_penalty)
            builder.add_quadratic(
                assignment_variable,
                station_variables[candidate_index],
                -constraint_penalty,
            )

        # Exactly one of an eligible station assignment or the unassigned marker.
        builder.add_square_constraint(
            assigned_terms,
            offset=-1.0,
            penalty=constraint_penalty,
        )

    budget_terms = {variable: 1.0 for variable in station_variables}
    budget_terms.update(
        {variable: float(2**bit) for bit, variable in enumerate(budget_slack_variables)}
    )
    builder.add_square_constraint(
        budget_terms,
        offset=-float(station_budget),
        penalty=constraint_penalty,
    )

    return PlacementEncoding(
        model=builder.build(),
        station_variables=station_variables,
        assignment_variables=tuple(tuple(row) for row in assignment_variables),
        unassigned_variables=unassigned_variables,
        budget_slack_variables=budget_slack_variables,
        station_budget=station_budget,
        constraint_penalty=constraint_penalty,
    )
