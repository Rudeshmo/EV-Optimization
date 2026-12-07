"""Parameterized QAOA circuits for the placement QUBO."""

from __future__ import annotations

from collections.abc import Sequence

from qiskit import QuantumCircuit

from evopt.optimization.qubo.model import QUBOModel
from evopt.optimization.quantum.ising import qubo_to_ising


def build_cost_hamiltonian(model: QUBOModel):
    """Return the Ising cost operator corresponding to the QUBO energy."""
    return qubo_to_ising(model).to_sparse_pauli_op()


def build_qaoa_circuit(
    model: QUBOModel,
    gammas: Sequence[float],
    betas: Sequence[float],
    *,
    measure: bool = False,
) -> QuantumCircuit:
    """Build a p-layer QAOA circuit with a standard transverse-field mixer."""
    if len(gammas) == 0 or len(gammas) != len(betas):
        raise ValueError("gammas and betas must have the same positive length.")
    hamiltonian = qubo_to_ising(model)
    circuit = QuantumCircuit(model.num_variables)
    circuit.h(range(model.num_variables))
    for gamma, beta in zip(gammas, betas, strict=True):
        for index, coefficient in hamiltonian.z_terms.items():
            circuit.rz(2.0 * gamma * coefficient, index)
        for (left, right), coefficient in hamiltonian.zz_terms.items():
            circuit.rzz(2.0 * gamma * coefficient, left, right)
        for qubit in range(model.num_variables):
            circuit.rx(2.0 * beta, qubit)
    if measure:
        circuit.measure_all()
    return circuit
