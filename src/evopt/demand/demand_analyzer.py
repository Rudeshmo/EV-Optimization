"""Summary metrics for generated demand."""

from __future__ import annotations

from collections.abc import Sequence

from evopt.demand.demand_model import DemandPoint


def summarize_demand(points: Sequence[DemandPoint]) -> dict[str, int | float | bool]:
    """Summarize demand volume and weight without implying observed data."""
    if not points:
        return {
            "count": 0,
            "total_charging_demand_kwh": 0.0,
            "mean_charging_demand_kwh": 0.0,
            "mean_demand_weight": 0.0,
            "all_synthetic": True,
        }
    total = sum(point.charging_demand_kwh for point in points)
    return {
        "count": len(points),
        "total_charging_demand_kwh": round(total, 3),
        "mean_charging_demand_kwh": round(total / len(points), 3),
        "mean_demand_weight": round(
            sum(point.demand_weight for point in points) / len(points), 4
        ),
        "all_synthetic": all(point.synthetic for point in points),
    }
