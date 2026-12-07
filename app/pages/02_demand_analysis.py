"""Explore OSM-located synthetic EV charging demand in Chennai."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from app.components.charts import demand_histogram, show_chart
from app.components.data import (
    get_dashboard_data,
    get_locality_features,
    require_local_data,
)
from app.components.location_labels import (
    enrich_demand_for_display,
    user_facing_demand_table,
)
from app.components.map_view import render_map
from app.components.metric_cards import render_metrics
from app.components.sidebar import init_page


init_page("Demand analysis", page_icon="📍")
st.title("Demand analysis")
st.caption(
    "Explore synthetic charging estimates at mapped Chennai road nodes. "
    "Geographic labels come from OpenStreetMap; demand values are not observed statistics."
)
require_local_data()
graph, frame, _ = get_dashboard_data()
display_frame = enrich_demand_for_display(frame)

localities = sorted(display_frame["locality"].dropna().astype(str).unique())
selection_col, threshold_col = st.columns([1, 2])
selected_locality = selection_col.selectbox("Locality", ["All localities", *localities])

minimum = float(frame["charging_demand_kwh"].min())
maximum = float(frame["charging_demand_kwh"].max())
threshold = threshold_col.slider(
    "Minimum estimated charging demand (kWh)",
    min_value=minimum,
    max_value=maximum,
    value=minimum,
    step=1.0,
)
filtered = display_frame.loc[display_frame["charging_demand_kwh"] >= threshold].copy()
if selected_locality != "All localities":
    filtered = filtered.loc[filtered["locality"] == selected_locality].copy()

total = float(filtered["charging_demand_kwh"].sum())
render_metrics(
    [
        ("Visible demand points", f"{len(filtered):,}", f"Of {len(frame):,} total synthetic points"),
        ("Estimated demand", f"{total:,.1f} kWh", "Synthetic estimates passing the filters"),
        (
            "Average per point",
            f"{filtered['charging_demand_kwh'].mean():.1f} kWh" if len(filtered) else "—",
            "Synthetic estimate",
        ),
        ("Localities", str(filtered["locality"].nunique()), "Mapped OSM study areas shown"),
    ]
)

left, right = st.columns([1.2, 1])
with left:
    st.markdown("### Spatial concentration")
    render_map(
        demand=filtered,
        locality_boundaries=get_locality_features(),
        selected_locality=None if selected_locality == "All localities" else selected_locality,
        heatmap=True,
        height=560,
    )
with right:
    st.markdown("### Demand distribution")
    show_chart(demand_histogram(filtered))
    scatter = px.scatter(
        filtered,
        x="longitude",
        y="latitude",
        size="charging_demand_kwh",
        color="charging_demand_kwh",
        hover_name="location_display",
        hover_data={
            "locality": True,
            "nearest_landmark": True,
            "charging_demand_kwh": ":.1f",
            "demand_weight_percent": ":.1f",
            "longitude": ":.6f",
            "latitude": ":.6f",
        },
        color_continuous_scale=["#b6dfd4", "#0b7a66", "#f29c64"],
        labels={
            "longitude": "Longitude",
            "latitude": "Latitude",
            "charging_demand_kwh": "Estimated kWh",
            "demand_weight_percent": "Demand weight (%)",
        },
    )
    scatter.update_layout(template="plotly_white", height=430, margin=dict(l=8, r=8, t=24, b=8))
    st.plotly_chart(scatter, use_container_width=True, config={"displaylogo": False})

st.markdown("### Demand locations")
st.caption(
    "Demand level is a quartile label within the synthetic sample. Demand weight is shown "
    "as a percentage of the configured synthetic estimate upper bound."
)
st.dataframe(user_facing_demand_table(filtered), use_container_width=True, hide_index=True)

with st.expander("Technical details"):
    st.caption("Internal IDs are retained for optimization, QUBO, routing, and simulation joins.")
    technical_columns = ["demand_id", "network_node", "synthetic"]
    technical_columns.extend(
        column
        for column in (
            "nearest_landmark_distance_m",
            "landmark_osm_type",
            "landmark_osm_id",
        )
        if column in filtered.columns
    )
    st.dataframe(filtered[technical_columns], use_container_width=True, hide_index=True)
