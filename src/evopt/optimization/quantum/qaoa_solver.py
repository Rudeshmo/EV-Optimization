"""QAOA optimization and measured-sample decoding for placement QUBOs."""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter

import numpy as np
from qiskit.quantum_info import Statevector
from qiskit_aer import AerSimulator
from scipy.optimize import minimize

from evopt.optimization.constraints import PlacementConstraints
from evopt.optimization.objectives import PlacementProblem
from evopt.optimization.qubo.encoder import PlacementEncoding, encode_placement_problem
from evopt.optimization.qubo.validator import is_feasible_encoded_assignment
from evopt.optimization.quantum.circuit import build_cost_hamiltonian, build_qaoa_circuit
from evopt.optimization.quantum.result_decoder import decode_measurement, decode_selected_indices


@dataclass(frozen=True, slots=True)
class QAOAResult:
    """Measured QAOA result and experiment metadata."""

    selected_station_ids: tuple[str, ...] | None
    objective_value: float | None
    feasible: bool
    qubit_count: int
    circuit_depth: int
    optimization_iterations: int
    runtime_seconds: float
    expected_qubo_energy: float
    measurement_counts: dict[str, int]
    optimized_gammas: tuple[float, ...]
    optimized_betas: tuple[float, ...]


def solve_qaoa(
    problem: PlacementProblem,
    constraints: PlacementConstraints,
    *,
    encoding: PlacementEncoding | None = None,
    depth: int = 1,
    shots: int = 1024,
    max_iterations: int = 40,
    seed: int = 42,
    max_qubits: int = 18,
) -> QAOAResult:
    """Optimize QAOA angles, simulate measured samples, and return best feasible set.

    Statevector expectations are used for the small classical parameter search;
    the final circuit is run with Qiskit Aer shots and measured bitstrings are
    filtered against all encoded constraints. If no feasible sample is measured,
    the result reports ``feasible=False`` and contains no station selection.
    """
    if depth <= 0 or shots <= 0 or max_iterations <= 0:
        raise ValueError("depth, shots, and max_iterations must all be positive.")
    started_at = perf_counter()
    encoding = encoding or encode_placement_problem(problem, constraints)
    model = encoding.model
    if model.num_variables > max_qubits:
        raise ValueError(
            f"QAOA instance has {model.num_variables} qubits; configured limit is {max_qubits}."
        )
    cost_operator = build_cost_hamiltonian(model)
    rng = np.random.default_rng(seed)
    initial_parameters = np.concatenate(
        [rng.uniform(0.0, 2.0 * np.pi, size=depth), rng.uniform(0.0, np.pi, size=depth)]
    )

    def expected_energy(parameters: np.ndarray) -> float:
        gammas = parameters[:depth]
        betas = parameters[depth:]
        circuit = build_qaoa_circuit(model, gammas, betas)
        state = Statevector.from_instruction(circuit)
        value = state.expectation_value(cost_operator)
        return float(np.real(value))

    optimized = minimize(
        expected_energy,
        initial_parameters,
        method="COBYLA",
        options={"maxiter": max_iterations, "rhobeg": 0.5, "tol": 1e-3},
    )
    gammas = tuple(float(value) for value in optimized.x[:depth])
    betas = tuple(float(value) for value in optimized.x[depth:])
    measured_circuit = build_qaoa_circuit(model, gammas, betas, measure=True)
    simulator = AerSimulator()
    counts = simulator.run(
        measured_circuit,
        shots=shots,
        seed_simulator=seed,
    ).result().get_counts()
    normalized_counts = {str(bits): int(count) for bits, count in counts.items()}

    best_indices: tuple[int, ...] | None = None
    best_objective: float | None = None
    for bitstring in sorted(normalized_counts):
        bits = decode_measurement(bitstring, model.num_variables)
        if not is_feasible_encoded_assignment(bits, encoding):
            continue
        selected = decode_selected_indices(bits, encoding)
        objective, _ = problem.evaluate(selected)
        if best_objective is None or objective > best_objective + 1e-12:
            best_indices = selected
            best_objective = objective

    selected_ids = (
        tuple(problem.candidates[index].station_id for index in best_indices)
        if best_indices is not None
        else None
    )
    return QAOAResult(
        selected_station_ids=selected_ids,
        objective_value=best_objective,
        feasible=best_indices is not None
        and constraints.is_feasible([problem.candidates[index] for index in best_indices]),
        qubit_count=model.num_variables,
        circuit_depth=measured_circuit.depth(),
        optimization_iterations=int(getattr(optimized, "nfev", 0)),
        runtime_seconds=perf_counter() - started_at,
        expected_qubo_energy=float(optimized.fun),
        measurement_counts=normalized_counts,
        optimized_gammas=gammas,
        optimized_betas=betas,
    )
