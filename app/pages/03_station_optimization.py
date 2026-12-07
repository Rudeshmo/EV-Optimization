"""Interactive charging station placement controls and map."""

from __future__ import annotations

import streamlit as st

from app.components.data import (
    get_dashboard_data,
    get_locality_features,
    get_placement_results,
    require_local_data,
)
from app.components.map_view import render_map
from app.components.metric_cards import render_metrics
from app.components.sidebar import init_page


init_page("Station optimization", page_icon="🧭")
st.title("Station optimization")
st.caption("Compare three placement methods against the same weighted coverage objective.")
require_local_data()
graph, demand, _ = get_dashboard_data()

controls = st.columns(3)
candidate_count = controls[0].slider("Candidate sites", 3, 18, 12, 1)
station_budget = controls[1].slider("Station budget", 1, 5, 3, 1)
coverage_radius = controls[2].slider("Coverage radius (km)", 1.0, 10.0, 5.0, 0.5)

candidates, results = get_placement_results(
    candidate_count=candidate_count,
    station_budget=station_budget,
    coverage_radius_m=coverage_radius * 1000,
    seed=42,
)
result_labels = {"greedy": "Greedy", "exact": "Exact search", "ortools-cp-sat": "OR-Tools CP-SAT"}
selected_label = st.radio(
    "Map result",
    options=[result_labels[result.algorithm] for result in results],
    horizontal=True,
)
selected_result = next(result for result in results if result_labels[result.algorithm] == selected_label)
selected_ids = {site.station_id for site in selected_result.selected_sites}
metrics = selected_result.metrics

render_metrics(
    [
        ("Objective", f"{selected_result.objective_value:.3f}", selected_result.algorithm),
        ("Weighted coverage", f"{float(metrics['weighted_coverage_fraction'] or 0) * 100:.1f}%", "Weighted synthetic demand inside the radius"),
        ("Average access distance", f"{float(metrics['average_access_distance_m'] or 0):,.0f} m", "For covered demand only"),
        ("Runtime", f"{selected_result.runtime_seconds * 1000:.1f} ms", "Solver time; distance matrix is cached"),
    ]
)

st.caption("Station locations use seeded farthest-point sampling. They are candidate nodes on the local OSM road graph.")
render_map(
    graph=graph,
    demand=demand,
    locality_boundaries=get_locality_features(),
    candidates=candidates,
    selected_station_ids=selected_ids,
    heatmap=False,
    height=610,
)

rows = []
for result in results:
    rows.append(
        {
            "Algorithm": result_labels[result.algorithm],
            "Selected stations": ", ".join(site.station_id for site in result.selected_sites) or "None",
            "Objective": round(result.objective_value, 4),
            "Coverage": f"{float(result.metrics['weighted_coverage_fraction'] or 0) * 100:.2f}%",
            "Avg access (m)": round(float(result.metrics["average_access_distance_m"] or 0), 1),
            "Feasible": result.feasible,
        }
    )
st.markdown("### Solver comparison")
st.dataframe(rows, use_container_width=True, hide_index=True)
