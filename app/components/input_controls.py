"""Shared route and placement controls."""

from __future__ import annotations

import pandas as pd
import streamlit as st


def choose_route_endpoints(frame: pd.DataFrame) -> tuple[str, str]:
    ids = frame["demand_id"].astype(str).tolist()
    first = st.selectbox("Origin demand point", ids, index=0, key="origin_demand")
    destination_index = min(249, len(ids) - 1)
    last = st.selectbox(
        "Destination demand point", ids, index=destination_index, key="destination_demand"
    )
    return first, last
