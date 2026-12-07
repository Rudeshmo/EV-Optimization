"""OR-Tools CP-SAT baseline for maximum weighted coverage placement."""

from __future__ import annotations

from time import perf_counter

from evopt.core.schemas import PlacementResult
from evopt.optimization.constraints import PlacementConstraints
from evopt.optimization.objectives import PlacementProblem, make_result


def solve_ortools(
    problem: PlacementProblem,
    constraints: PlacementConstraints,
    *,
    time_limit_seconds: float = 30.0,
    objective_scale: int = 100_000,
) -> PlacementResult:
    """Solve the same objective using binary site and demand-assignment variables."""
    try:
        from ortools.sat.python import cp_model
    except ImportError as exc:
        raise RuntimeError("OR-Tools is required for the CP-SAT baseline.") from exc
    if time_limit_seconds <= 0:
        raise ValueError("time_limit_seconds must be positive.")
    if objective_scale <= 0:
        raise ValueError("objective_scale must be positive.")

    started_at = perf_counter()
    model = cp_model.CpModel()
    site_vars = [model.new_bool_var(f"site_{j}") for j in range(len(problem.candidates))]
    model.add(sum(site_vars) <= min(constraints.station_budget, len(site_vars)))
    if constraints.installation_budget is not None:
        # Integerize cost at the same precision used for objective coefficients.
        model.add(
            sum(
                int(round(site.installation_cost * objective_scale)) * site_vars[j]
                for j, site in enumerate(problem.candidates)
            )
            <= int(round(constraints.installation_budget * objective_scale))
        )

    scores = problem.service_scores
    terms = []
    for i in range(len(problem.demand_points)):
        assignments = []
        for j in range(len(problem.candidates)):
            score = int(round(float(scores[i, j]) * objective_scale))
            if score <= 0:
                continue
            assignment = model.new_bool_var(f"assign_{i}_{j}")
            model.add(assignment <= site_vars[j])
            assignments.append(assignment)
            terms.append(score * assignment)
        if assignments:
            model.add(sum(assignments) <= 1)
    for j, site in enumerate(problem.candidates):
        cost = int(round(
            problem.installation_cost_penalty * site.installation_cost * objective_scale
        ))
        if cost:
            terms.append(-cost * site_vars[j])
    model.maximize(sum(terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_seconds
    solver.parameters.num_search_workers = 1
    status = solver.solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise RuntimeError(f"OR-Tools did not find a feasible placement (status={solver.status_name(status)}).")
    selected = [j for j, variable in enumerate(site_vars) if solver.value(variable)]
    selected_sites = [problem.candidates[index] for index in selected]
    return make_result(
        problem,
        selected,
        algorithm="ortools-cp-sat",
        feasible=constraints.is_feasible(selected_sites),
        started_at=started_at,
    )
