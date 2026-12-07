"""Transparent EV battery and range calculations."""

from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True, slots=True)
class BatteryModel:
    """A fixed-consumption battery model with a protected reserve.

    Consumption is constant per road kilometre. The planner assumes charging
    stops charge the vehicle to 100%; it does not model charging curves or HVAC.
    """

    capacity_kwh: float
    initial_soc_percent: float
    consumption_kwh_per_km: float
    reserve_soc_percent: float = 10.0

    def __post_init__(self) -> None:
        if not math.isfinite(self.capacity_kwh) or self.capacity_kwh <= 0:
            raise ValueError("capacity_kwh must be finite and positive.")
        if not math.isfinite(self.initial_soc_percent) or not 0 <= self.initial_soc_percent <= 100:
            raise ValueError("initial_soc_percent must be between 0 and 100.")
        if not math.isfinite(self.consumption_kwh_per_km) or self.consumption_kwh_per_km <= 0:
            raise ValueError("consumption_kwh_per_km must be finite and positive.")
        if not math.isfinite(self.reserve_soc_percent) or not 0 <= self.reserve_soc_percent < 100:
            raise ValueError("reserve_soc_percent must be between 0 (inclusive) and 100.")

    @property
    def reserve_energy_kwh(self) -> float:
        """Battery energy protected from trip consumption."""
        return self.capacity_kwh * self.reserve_soc_percent / 100.0

    @property
    def initial_energy_kwh(self) -> float:
        """Energy available at departure before driving or charging."""
        return self.capacity_kwh * self.initial_soc_percent / 100.0

    @property
    def full_charge_range_km(self) -> float:
        """Distance from a full charge down to the configured reserve."""
        return self.range_from_energy(self.capacity_kwh)

    @property
    def initial_range_km(self) -> float:
        """Distance from the initial charge down to reserve, floored at zero."""
        return self.range_from_energy(self.initial_energy_kwh)

    def energy_for_distance(self, distance_m: float) -> float:
        """Return estimated energy use for a non-negative road distance."""
        if not math.isfinite(distance_m) or distance_m < 0:
            raise ValueError("distance_m must be finite and non-negative.")
        return distance_m / 1000.0 * self.consumption_kwh_per_km

    def range_from_energy(self, energy_kwh: float) -> float:
        """Return distance to reserve for the supplied current energy."""
        if not math.isfinite(energy_kwh) or energy_kwh < 0:
            raise ValueError("energy_kwh must be finite and non-negative.")
        usable_energy = max(0.0, energy_kwh - self.reserve_energy_kwh)
        return usable_energy / self.consumption_kwh_per_km
