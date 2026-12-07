"""Human-readable labels for locality-backed demand records."""

from __future__ import annotations

import numpy as np
import pandas as pd


def format_location(locality: object, nearest_landmark: object = None) -> str:
    """Format a verified locality and only an explicitly mapped nearby place."""
    locality_name = str(locality).strip() if pd.notna(locality) else ""
    if not locality_name:
        return "Locality unavailable"
    landmark_name = str(nearest_landmark).strip() if pd.notna(nearest_landmark) else ""
    if landmark_name:
        return f"{locality_name} – Near {landmark_name}"
    return locality_name


def enrich_demand_for_display(frame: pd.DataFrame) -> pd.DataFrame:
    """Add readable locations and stable, synthetic distribution level labels."""
    display = frame.copy()
    display["location_display"] = [
        format_location(locality, landmark)
        for locality, landmark in zip(
            display["locality"], display["nearest_landmark"], strict=True
        )
    ]
    values = pd.to_numeric(display["charging_demand_kwh"], errors="raise")
    q25, q50, q75 = values.quantile([0.25, 0.5, 0.75]).tolist()
    display["demand_level"] = np.select(
        [values <= q25, values <= q50, values <= q75],
        ["Low", "Moderate", "High"],
        default="Very high",
    )
    display["demand_weight_percent"] = pd.to_numeric(
        display["demand_weight"], errors="raise"
    ) * 100
    return display


def user_facing_demand_table(frame: pd.DataFrame) -> pd.DataFrame:
    """Return the requested location-first columns, with no technical IDs."""
    required_display_columns = {
        "location_display",
        "demand_level",
        "demand_weight_percent",
    }
    display = (
        frame.copy()
        if required_display_columns.issubset(frame.columns)
        else enrich_demand_for_display(frame)
    )
    return pd.DataFrame(
        {
            "Location": display["location_display"],
            "Nearest Landmark": display["nearest_landmark"].replace("", "—"),
            "Charging Demand (kWh)": pd.to_numeric(
                display["charging_demand_kwh"], errors="raise"
            ).round(1),
            "Demand Level": display["demand_level"],
            "Demand Weight (%)": display["demand_weight_percent"].round(1),
            "Latitude": pd.to_numeric(display["latitude"], errors="raise").round(6),
            "Longitude": pd.to_numeric(display["longitude"], errors="raise").round(6),
        }
    )
