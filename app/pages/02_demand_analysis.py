"""Explore synthetic EV charging demand in Chennai."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from app.components.charts import demand_histogram, show_chart
from app.components.data import get_dashboard_data, require_local_data
from app.components.map_view import render_map
from app.components.metric_cards import render_metrics
from app.components.sidebar import init_page


init_page("Demand analysis", page_icon="📍")
st.title("Demand analysis")
st.caption("Explore where synthetic charging demand is concentrated and how point estimates vary.")
require_local_data()
graph, frame, _ = get_dashboard_data()

minimum = float(frame["charging_demand_kwh"].min())
maximum = float(frame["charging_demand_kwh"].max())
threshold = st.slider(
    "Minimum estimated charging demand (kWh)",
    min_value=minimum,
    max_value=maximum,
    value=minimum,
    step=1.0,
)
filtered = frame.loc[frame["charging_demand_kwh"] >= threshold].copy()
total = float(filtered["charging_demand_kwh"].sum())
render_metrics(
    [
        ("Visible demand points", f"{len(filtered):,}", f"Of {len(frame):,} total synthetic points"),
        ("Estimated demand", f"{total:,.1f} kWh", "Sum for points above the slider threshold"),
        ("Average per point", f"{filtered['charging_demand_kwh'].mean():.1f} kWh" if len(filtered) else "—", "Estimated charging amount"),
        ("Study area", "Chennai", f"{graph.number_of_nodes():,} road nodes in the local graph"),
    ]
)

left, right = st.columns([1.2, 1])
with left:
    st.markdown("### Spatial concentration")
    render_map(demand=filtered, heatmap=True, height=560)
with right:
    st.markdown("### Demand distribution")
    show_chart(demand_histogram(filtered))
    scatter = px.scatter(
        filtered,
        x="longitude",
        y="latitude",
        size="charging_demand_kwh",
        color="charging_demand_kwh",
        hover_name="demand_id",
        hover_data={"charging_demand_kwh": ":.1f", "demand_weight": ":.3f"},
        color_continuous_scale=["#b6dfd4", "#0b7a66", "#f29c64"],
        labels={
            "longitude": "Longitude",
            "latitude": "Latitude",
            "charging_demand_kwh": "Estimated kWh",
        },
    )
    scatter.update_layout(template="plotly_white", height=430, margin=dict(l=8, r=8, t=24, b=8))
    st.plotly_chart(scatter, use_container_width=True, config={"displaylogo": False})

st.markdown("### Filtered demand records")
st.dataframe(
    filtered[["demand_id", "latitude", "longitude", "charging_demand_kwh", "demand_weight", "network_node"]],
    use_container_width=True,
    hide_index=True,
)
