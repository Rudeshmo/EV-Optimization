"""Chennai overview map and project summary."""

from __future__ import annotations

import streamlit as st

from app.components.data import (
    get_dashboard_data,
    get_locality_features,
    get_placement_results,
    load_json_report,
    require_local_data,
)
from app.components.map_view import render_map
from app.components.metric_cards import render_metrics
from app.components.sidebar import init_page


init_page("Chennai overview", page_icon="🌆")
st.title("EV charging network · Chennai")
st.caption("A decision workspace for demand, station placement, EV routing, and traffic scenarios.")

require_local_data()
graph, demand_frame, _ = get_dashboard_data()
candidates, placement_results = get_placement_results(
    candidate_count=12,
    station_budget=3,
    coverage_radius_m=5000.0,
    seed=42,
)
greedy = next(item for item in placement_results if item.algorithm == "greedy")
selected_ids = {site.station_id for site in greedy.selected_sites}
selected_sites = [site for site in candidates if site.station_id in selected_ids]
optimization_report = load_json_report("chennai_classical_seed42.json")
sumo_report = load_json_report("chennai_sumo_seed42b.json")
coverage = float(greedy.metrics["weighted_coverage_fraction"] or 0.0) * 100
total_demand = float(demand_frame["charging_demand_kwh"].sum())
charged_ev_count = int(sumo_report["charging_scenario"]["vehicles_charged"])

render_metrics(
    [
        ("Synthetic demand points", f"{len(demand_frame):,}", "Snapped to the Chennai road graph"),
        ("Estimated charging demand", f"{total_demand:,.0f} kWh", "Synthetic scenario total"),
        ("Selected stations", str(len(selected_sites)), "Greedy baseline · 5 km coverage radius"),
        ("Weighted demand covered", f"{coverage:.1f}%", "Among the 12 generated candidates"),
    ]
)

st.markdown("### Network map")
st.caption("Demand is synthetic. Selected stations are from the saved placement experiment.")
render_map(
    graph=graph,
    demand=demand_frame,
    locality_boundaries=get_locality_features(),
    candidates=candidates,
    selected_station_ids=selected_ids,
    height=620,
)

left, right = st.columns([1.05, 1])
with left:
    st.markdown("### Selected charging locations")
    rows = [
        {
            "Station": site.station_id,
            "Latitude": round(site.latitude, 5),
            "Longitude": round(site.longitude, 5),
            "OSM node": str(site.network_node),
        }
        for site in selected_sites
    ]
    st.dataframe(rows, use_container_width=True, hide_index=True)
with right:
    st.markdown("### Live simulation snapshot")
    baseline = sumo_report["baseline"]
    charging = sumo_report["charging_scenario"]
    delta = float(sumo_report["comparison_charging_minus_baseline"]["average_travel_time_delta_seconds"])
    st.write(
        f"The SUMO sample completed **{baseline['completed_vehicles']} trips** in each scenario. "
        f"The charging scenario recorded **{charged_ev_count} EV charging events** and "
        f"{charging['total_energy_charged_wh'] / 1000:,.1f} kWh delivered."
    )
    st.info(
        f"Mean trip time changed by {delta:+.1f} seconds with charger detours. "
        "This is a synthetic, bounded-area demonstration rather than observed Chennai traffic."
    )

with st.expander("Data and model notes"):
    st.write(
        f"Road graph: {graph.number_of_nodes():,} nodes and {graph.number_of_edges():,} directed edges. "
        f"The saved optimization used {optimization_report['parameters']['candidate_count']} candidates, "
        f"a {optimization_report['parameters']['station_budget']}-station budget, and "
        f"a {optimization_report['parameters']['coverage_radius_m'] / 1000:.0f} km coverage radius."
    )
