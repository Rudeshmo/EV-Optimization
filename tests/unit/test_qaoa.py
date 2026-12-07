"""Small exact QUBO checks and a measured QAOA simulator run."""

from itertools import product
import math

import numpy as np
import pytest
from qiskit.quantum_info import Statevector

from evopt.core.schemas import CandidateSite
from evopt.demand.demand_model import DemandPoint
from evopt.optimization.constraints import PlacementConstraints
from evopt.optimization.objectives import PlacementProblem
from evopt.optimization.qubo.encoder import encode_placement_problem
from evopt.optimization.qubo.validator import (
    is_feasible_encoded_assignment,
    validate_placement_encoding,
)
from evopt.optimization.quantum.circuit import build_cost_hamiltonian, build_qaoa_circuit
from evopt.optimization.quantum.ising import qubo_to_ising
from evopt.optimization.quantum.qaoa_solver import solve_qaoa
from evopt.optimization.quantum.result_decoder import decode_measurement, decode_selected_indices


@pytest.fixture
def qaoa_problem():
    demand = (
        DemandPoint("D1", 13.0, 80.0, 20.0, 1.0, "d1"),
        DemandPoint("D2", 13.0, 80.0, 30.0, 2.0, "d2"),
    )
    candidates = (
        CandidateSite("S1", "s1", 13.0, 80.0, 1.0),
        CandidateSite("S2", "s2", 13.0, 80.0, 2.0),
    )
    problem = PlacementProblem(
        demand_points=demand,
        candidates=candidates,
        distances_m=np.asarray([[0.0, 1000.0], [1000.0, 0.0]]),
        coverage_radius_m=2000.0,
        distance_penalty=0.2,
        installation_cost_penalty=0.05,
    )
    return problem, PlacementConstraints(station_budget=1)


def test_qubo_matches_classical_objective_for_every_station_subset(qaoa_problem):
    problem, constraints = qaoa_problem
    encoding = encode_placement_problem(problem, constraints)
    report = validate_placement_encoding(problem, constraints, encoding)
    assert report["valid"] is True
    assert report["states_evaluated"] == 2**encoding.model.num_variables
    assert report["states_evaluated"] == 512
    assert report["station_subsets_checked"] == 3
    assert report["exact_classical_objective"] == pytest.approx(2.8)
    assert report["ground_energy"] == pytest.approx(-2.8)


def test_infeasible_qubo_assignments_pay_positive_penalty(qaoa_problem):
    problem, constraints = qaoa_problem
    encoding = encode_placement_problem(problem, constraints)
    feasible_energies = []
    infeasible_energies = []
    for bits in product((0, 1), repeat=encoding.model.num_variables):
        energy = encoding.model.energy(bits)
        (feasible_energies if is_feasible_encoded_assignment(bits, encoding) else infeasible_energies).append(energy)
    assert min(feasible_energies) == pytest.approx(-2.8)
    assert min(infeasible_energies) > 0


def test_qubo_to_ising_preserves_energy_for_every_binary_assignment(qaoa_problem):
    problem, constraints = qaoa_problem
    encoding = encode_placement_problem(problem, constraints)
    ising = qubo_to_ising(encoding.model)
    for bits in product((0, 1), repeat=encoding.model.num_variables):
        z = {index: 1 - 2 * bit for index, bit in enumerate(bits)}
        energy = ising.constant
        energy += sum(value * z[index] for index, value in ising.z_terms.items())
        energy += sum(value * z[left] * z[right] for (left, right), value in ising.zz_terms.items())
        assert energy == pytest.approx(encoding.model.energy(bits))


def test_sparse_pauli_operator_and_circuit_match_encoding(qaoa_problem):
    problem, constraints = qaoa_problem
    encoding = encode_placement_problem(problem, constraints)
    operator = build_cost_hamiltonian(encoding.model)
    ising = qubo_to_ising(encoding.model)
    for bits in product((0, 1), repeat=encoding.model.num_variables):
        label = "".join(str(bit) for bit in reversed(bits))
        measured_energy = Statevector.from_label(label).expectation_value(operator).real
        assert measured_energy == pytest.approx(encoding.model.energy(bits))
    circuit = build_qaoa_circuit(encoding.model, [0.4], [0.2], measure=True)
    assert circuit.num_qubits == encoding.model.num_variables
    assert circuit.num_clbits == encoding.model.num_variables
    assert ising.num_qubits == circuit.num_qubits


def test_qiskit_aer_qaoa_returns_measured_samples(qaoa_problem):
    problem, constraints = qaoa_problem
    encoding = encode_placement_problem(problem, constraints)
    result = solve_qaoa(
        problem,
        constraints,
        encoding=encoding,
        depth=1,
        shots=256,
        max_iterations=8,
        seed=19,
    )
    assert result.qubit_count == encoding.model.num_variables
    assert result.circuit_depth > 0
    assert result.optimization_iterations > 0
    assert sum(result.measurement_counts.values()) == 256
    assert math.isfinite(result.expected_qubo_energy)
    assert result.feasible == (result.selected_station_ids is not None)
    if result.feasible:
        assert len(result.selected_station_ids) <= constraints.station_budget
        assert result.objective_value == pytest.approx(2.8)


def test_result_decoder_maps_qiskit_endianness_and_station_variables(qaoa_problem):
    problem, constraints = qaoa_problem
    encoding = encode_placement_problem(problem, constraints)
    bits = decode_measurement("000000001", encoding.model.num_variables)
    assert bits[0] == 1
    assert decode_selected_indices(bits, encoding) == (0,)


def test_encoder_rejects_optional_installation_budget(qaoa_problem):
    problem, _ = qaoa_problem
    with pytest.raises(ValueError, match="station-count budget only"):
        encode_placement_problem(problem, PlacementConstraints(1, installation_budget=1.0))
