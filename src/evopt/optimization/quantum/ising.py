"""Convert a binary QUBO into an equivalent Ising Hamiltonian."""

from __future__ import annotations

from dataclasses import dataclass

from qiskit.quantum_info import SparsePauliOp

from evopt.optimization.qubo.model import QUBOModel


@dataclass(frozen=True, slots=True)
class IsingHamiltonian:
    """Sparse coefficients for ``constant + Σh_i Z_i + ΣJ_ij Z_i Z_j``."""

    num_qubits: int
    constant: float
    z_terms: dict[int, float]
    zz_terms: dict[tuple[int, int], float]

    def to_sparse_pauli_op(self) -> SparsePauliOp:
        """Create the corresponding Qiskit operator, including its constant."""
        coefficients: dict[str, float] = {}
        identity = "I" * self.num_qubits
        coefficients[identity] = self.constant
        for index, value in self.z_terms.items():
            label = ["I"] * self.num_qubits
            label[self.num_qubits - 1 - index] = "Z"
            key = "".join(label)
            coefficients[key] = coefficients.get(key, 0.0) + value
        for (left, right), value in self.zz_terms.items():
            label = ["I"] * self.num_qubits
            label[self.num_qubits - 1 - left] = "Z"
            label[self.num_qubits - 1 - right] = "Z"
            key = "".join(label)
            coefficients[key] = coefficients.get(key, 0.0) + value
        return SparsePauliOp.from_list(
            [(label, value) for label, value in coefficients.items() if abs(value) > 1e-15]
            or [(identity, 0.0)]
        )


def qubo_to_ising(model: QUBOModel) -> IsingHamiltonian:
    """Apply ``x_i = (1 - Z_i)/2`` and preserve the model's energy exactly."""
    constant = float(model.constant)
    z_terms = {index: 0.0 for index in range(model.num_variables)}
    zz_terms: dict[tuple[int, int], float] = {}
    for index, coefficient in model.linear.items():
        constant += coefficient / 2.0
        z_terms[index] -= coefficient / 2.0
    for (left, right), coefficient in model.quadratic.items():
        constant += coefficient / 4.0
        z_terms[left] -= coefficient / 4.0
        z_terms[right] -= coefficient / 4.0
        zz_terms[(left, right)] = zz_terms.get((left, right), 0.0) + coefficient / 4.0
    return IsingHamiltonian(
        num_qubits=model.num_variables,
        constant=constant,
        z_terms={index: value for index, value in z_terms.items() if abs(value) > 1e-15},
        zz_terms={pair: value for pair, value in zz_terms.items() if abs(value) > 1e-15},
    )
