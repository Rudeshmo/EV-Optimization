"""Charging station placement constraints."""

from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Sequence
import math

from evopt.core.schemas import CandidateSite


@dataclass(frozen=True, slots=True)
class PlacementConstraints:
    """At-most station budget and optional installation cost ceiling."""

    station_budget: int
    installation_budget: float | None = None

    def __post_init__(self) -> None:
        if self.station_budget < 0:
            raise ValueError("station_budget must be non-negative.")
        if self.installation_budget is not None and (
            not math.isfinite(self.installation_budget) or self.installation_budget < 0
        ):
            raise ValueError("installation_budget must be finite and non-negative.")

    def is_feasible(self, selected: Sequence[CandidateSite]) -> bool:
        """Return whether a selection satisfies station count and cost limits."""
        if len({site.station_id for site in selected}) != len(selected):
            return False
        if len(selected) > self.station_budget:
            return False
        if self.installation_budget is not None:
            total_cost = sum(site.installation_cost for site in selected)
            if total_cost > self.installation_budget + 1e-9:
                return False
        return True
