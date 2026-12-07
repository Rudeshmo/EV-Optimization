"""Plotly chart helpers used by the analysis pages."""

from __future__ import annotations

from collections.abc import Sequence

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


def demand_histogram(frame: pd.DataFrame) -> go.Figure:
    figure = px.histogram(
        frame,
        x="charging_demand_kwh",
        nbins=24,
        labels={"charging_demand_kwh": "Estimated demand (kWh)", "count": "Points"},
        color_discrete_sequence=["#0b7a66"],
    )
    figure.update_layout(template="plotly_white", height=330, margin=dict(l=16, r=12, t=20, b=8))
    return figure


def comparison_bars(
    labels: Sequence[str],
    values: Sequence[float],
    *,
    title: str,
    y_label: str,
    colors: Sequence[str] | None = None,
) -> go.Figure:
    figure = go.Figure(
        go.Bar(
            x=list(labels),
            y=list(values),
            marker_color=list(colors) if colors else "#0b7a66",
            text=[f"{value:,.2f}" for value in values],
            textposition="outside",
        )
    )
    figure.update_layout(
        title=title,
        yaxis_title=y_label,
        template="plotly_white",
        height=360,
        margin=dict(l=20, r=20, t=58, b=20),
        showlegend=False,
    )
    return figure


def show_chart(figure: go.Figure) -> None:
    st.plotly_chart(figure, use_container_width=True, config={"displaylogo": False})
