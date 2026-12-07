"""Shared route and placement controls."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.components.location_labels import format_location


def choose_route_endpoints(frame: pd.DataFrame) -> tuple[str, str]:
    ids = frame["demand_id"].astype(str).tolist()
    labels = {
        str(row.demand_id): (
            f"{format_location(row.locality, row.nearest_landmark)} · "
            f"({float(row.latitude):.5f}, {float(row.longitude):.5f})"
        )
        for row in frame.itertuples(index=False)
    }
    first = st.selectbox(
        "Origin location", ids, index=0, format_func=labels.__getitem__, key="origin_demand"
    )
    destination_index = len(ids) - 1
    last = st.selectbox(
        "Destination location",
        ids,
        index=destination_index,
        format_func=labels.__getitem__,
        key="destination_demand",
    )
    return first, last
