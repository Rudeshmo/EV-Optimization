"""Exhaustive small-instance validation for placement QUBOs."""

from __future__ import annotations

from itertools import combinations, product

from evopt.optimization.constraints import PlacementConstraints
from evopt.optimization.objectives import PlacementProblem
from evopt.optimization.qubo.encoder import PlacementEncoding


def is_feasible_encoded_assignment(bits: tuple[int, ...], encoding: PlacementEncoding) -> bool:
    """Check every hard constraint represented by one encoded bitstring."""
    selected = [bits[index] for index in encoding.station_variables]
    if sum(selected) > encoding.station_budget:
        return False
    for demand_index, row in enumerate(encoding.assignment_variables):
        assignment_sum = 0
        for candidate_index, variable in enumerate(row):
            if variable is None:
                continue
            assigned = bits[variable]
            assignment_sum += assigned
            if assigned and not selected[candidate_index]:
                return False
        if assignment_sum + bits[encoding.unassigned_variables[demand_index]] != 1:
            return False
    slack = sum(
        2**bit * bits[variable]
        for bit, variable in enumerate(encoding.budget_slack_variables)
    )
    return sum(selected) + slack == encoding.station_budget


def validate_placement_encoding(
    problem: PlacementProblem,
    constraints: PlacementConstraints,
    encoding: PlacementEncoding,
    *,
    max_variables: int = 20,
    tolerance: float = 1e-8,
) -> dict[str, int | float | bool]:
    """Enumerate all QUBO states and verify the minimized auxiliary energy per set.

    The expected minimum for a fixed station subset S is the negative classical
    objective ``-f(S)``. This independently checks objective coefficients and all
    penalty terms on small instances.
    """
    variable_count = encoding.model.num_variables
    if variable_count > max_variables:
        raise ValueError(
            f"Exhaustive validation needs 2^{variable_count} states; limit is "
            f"{max_variables} variables."
        )
    if constraints.installation_budget is not None:
        raise ValueError("Exhaustive QUBO validation supports station-count budget only.")

    best_feasible_by_mask: dict[tuple[int, ...], float] = {}
    minimum_energy = float("inf")
    feasible_states = 0
    for bits in product((0, 1), repeat=variable_count):
        energy = encoding.model.energy(bits)
        minimum_energy = min(minimum_energy, energy)
        if not is_feasible_encoded_assignment(bits, encoding):
            continue
        feasible_states += 1
        station_mask = tuple(bits[index] for index in encoding.station_variables)
        previous = best_feasible_by_mask.get(station_mask, float("inf"))
        best_feasible_by_mask[station_mask] = min(previous, energy)

    checked_subsets = 0
    for station_mask, energy in best_feasible_by_mask.items():
        indices = [index for index, selected in enumerate(station_mask) if selected]
        objective, _ = problem.evaluate(indices)
        if abs(energy + objective) > tolerance:
            raise AssertionError(
                f"QUBO auxiliary minimum {energy} differs from -objective {-objective} "
                f"for station mask {station_mask}."
            )
        checked_subsets += 1
    exact = max(
        problem.evaluate(indices)[0]
        for size in range(min(constraints.station_budget, len(problem.candidates)) + 1)
        for indices in combinations(range(len(problem.candidates)), size)
        if constraints.is_feasible([problem.candidates[index] for index in indices])
    ) if problem.candidates else 0.0
    if abs(minimum_energy + exact) > tolerance:
        raise AssertionError(
            f"QUBO ground energy {minimum_energy} differs from negative exact objective {-exact}."
        )
    return {
        "variable_count": variable_count,
        "states_evaluated": 2**variable_count,
        "feasible_encoded_states": feasible_states,
        "station_subsets_checked": checked_subsets,
        "ground_energy": minimum_energy,
        "exact_classical_objective": exact,
        "valid": True,
    }
