"""Decode Qiskit measurement results into QUBO and station assignments."""

from __future__ import annotations

from collections.abc import Sequence

from evopt.optimization.qubo.encoder import PlacementEncoding


def decode_measurement(bitstring: str, num_variables: int) -> tuple[int, ...]:
    """Convert Qiskit's displayed most-significant-bit-first string to x[0..n)."""
    clean = bitstring.replace(" ", "")
    if len(clean) != num_variables or any(bit not in "01" for bit in clean):
        raise ValueError(f"Expected a {num_variables}-bit binary measurement.")
    return tuple(int(bit) for bit in reversed(clean))


def decode_selected_indices(
    bits: Sequence[int],
    encoding: PlacementEncoding,
) -> tuple[int, ...]:
    """Return candidate indices whose station variables are set to one."""
    if len(bits) != encoding.model.num_variables:
        raise ValueError("Bit assignment length does not match QUBO variable count.")
    return tuple(
        index
        for index, variable in enumerate(encoding.station_variables)
        if bits[variable]
    )
