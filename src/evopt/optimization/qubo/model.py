"""Sparse quadratic unconstrained binary optimization model."""

from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Sequence


@dataclass(frozen=True, slots=True)
class QUBOModel:
    """Minimize ``constant + sum(q_i x_i) + sum(q_ij x_i x_j)`` over binary x."""

    variable_names: tuple[str, ...]
    linear: dict[int, float]
    quadratic: dict[tuple[int, int], float]
    constant: float = 0.0

    @property
    def num_variables(self) -> int:
        return len(self.variable_names)

    def energy(self, bits: Sequence[int]) -> float:
        """Evaluate the QUBO energy for one complete binary assignment."""
        if len(bits) != self.num_variables:
            raise ValueError(f"Expected {self.num_variables} bits, got {len(bits)}.")
        if any(bit not in (0, 1, False, True) for bit in bits):
            raise ValueError("QUBO assignments must contain only binary values.")
        total = self.constant
        total += sum(coefficient * bits[index] for index, coefficient in self.linear.items())
        total += sum(
            coefficient * bits[left] * bits[right]
            for (left, right), coefficient in self.quadratic.items()
        )
        return float(total)


class QUBOBuilder:
    """Mutable coefficient accumulator used to construct sparse QUBO models."""

    def __init__(self, variable_names: Sequence[str]) -> None:
        self.variable_names = tuple(variable_names)
        self.linear: dict[int, float] = {}
        self.quadratic: dict[tuple[int, int], float] = {}
        self.constant = 0.0

    def add_linear(self, index: int, coefficient: float) -> None:
        self.linear[index] = self.linear.get(index, 0.0) + float(coefficient)

    def add_quadratic(self, left: int, right: int, coefficient: float) -> None:
        if left == right:
            self.add_linear(left, coefficient)
            return
        key = (min(left, right), max(left, right))
        self.quadratic[key] = self.quadratic.get(key, 0.0) + float(coefficient)

    def add_square_constraint(
        self,
        terms: dict[int, float],
        offset: float,
        penalty: float,
    ) -> None:
        """Add ``penalty * (sum(a_i*x_i) + offset)^2`` using x_i^2 = x_i."""
        self.constant += penalty * offset**2
        for index, coefficient in terms.items():
            self.add_linear(
                index,
                penalty * (coefficient**2 + 2.0 * offset * coefficient),
            )
        indices = list(terms)
        for position, left in enumerate(indices):
            for right in indices[position + 1 :]:
                self.add_quadratic(
                    left,
                    right,
                    2.0 * penalty * terms[left] * terms[right],
                )

    def build(self) -> QUBOModel:
        return QUBOModel(
            variable_names=self.variable_names,
            linear=dict(self.linear),
            quadratic=dict(self.quadratic),
            constant=self.constant,
        )
