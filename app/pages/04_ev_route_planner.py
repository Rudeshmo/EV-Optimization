"""Interactive battery-feasible EV route planning."""

from __future__ import annotations

import streamlit as st

from app.components.data import (
    get_dashboard_data,
    get_locality_features,
    get_placement_results,
    require_local_data,
)
from app.components.input_controls import choose_route_endpoints
from app.components.location_labels import format_location
from app.components.map_view import render_map
from app.components.metric_cards import render_metrics
from app.components.sidebar import init_page
from evopt.routing.battery_model import BatteryModel
from evopt.routing.route_optimizer import plan_route


init_page("EV route planner", page_icon="🔋")
st.title("EV route planner")
st.caption("Build a directed road route with battery reserve checks and optional charging stops.")
require_local_data()
graph, demand, demand_points = get_dashboard_data()

left, right = st.columns([1, 2.2], vertical_alignment="top")
with left:
    st.markdown("### Trip inputs")
    origin_id, destination_id = choose_route_endpoints(demand)
    capacity_kwh = st.number_input("Battery capacity (kWh)", min_value=5.0, max_value=120.0, value=15.0, step=1.0)
    initial_soc = st.slider("Initial state of charge (%)", min_value=10, max_value=100, value=40)
    reserve_soc = st.slider("Minimum reserve (%)", min_value=0, max_value=50, value=10)
    consumption = st.number_input("Consumption (kWh/km)", min_value=0.05, max_value=1.0, value=0.30, step=0.05)
    speed = st.number_input("Average speed (km/h)", min_value=5.0, max_value=120.0, value=30.0, step=5.0)
    charging_power = st.number_input("Charging power (kW)", min_value=1.0, max_value=400.0, value=50.0, step=10.0)
    station_budget = st.slider("Available charging stations", 1, 5, 3)

candidates, results = get_placement_results(
    candidate_count=12,
    station_budget=station_budget,
    coverage_radius_m=5000.0,
    seed=42,
)
placement = next(result for result in results if result.algorithm == "greedy")
point_by_id = {point.demand_id: point for point in demand_points}
origin = point_by_id[origin_id]
destination = point_by_id[destination_id]
battery = BatteryModel(
    capacity_kwh=float(capacity_kwh),
    initial_soc_percent=float(initial_soc),
    consumption_kwh_per_km=float(consumption),
    reserve_soc_percent=float(reserve_soc),
)
route = plan_route(
    graph,
    origin.network_node,
    destination.network_node,
    battery,
    placement.selected_sites,
    average_speed_kph=float(speed),
    charging_power_kw=float(charging_power),
)

with right:
    st.markdown("### Route map")
    if route.feasible:
        selected_ids = {site.station_id for site in placement.selected_sites}
        route_stations = [site for site in candidates if site.station_id in selected_ids]
        render_map(
            graph=graph,
            locality_boundaries=get_locality_features(),
            candidates=route_stations,
            selected_station_ids=selected_ids,
            route_nodes=route.node_path,
            height=610,
            heatmap=False,
            center=(origin.latitude, origin.longitude),
            zoom_start=11,
        )
    else:
        st.warning(route.reason or "No battery-feasible path was found.")

if route.feasible:
    render_metrics(
        [
            ("Route distance", f"{route.distance_m / 1000:.2f} km", "Shortest-distance path through selected stations"),
            ("Driving time", f"{route.travel_time_seconds / 60:.1f} min", "Uses road time data or the speed fallback"),
            ("Charging stops", str(len(route.charging_stops)), f"Charging adds {route.charging_time_seconds / 60:.1f} min"),
            ("Arrival battery", f"{route.remaining_soc_percent:.1f}%", "Reserve checked on every route leg"),
        ]
    )
    if route.charging_stops:
        st.markdown("### Planned charging stops")
        st.dataframe(
            [
                {
                    "Station": stop.station_id,
                    "Arrival SOC": f"{stop.arrival_soc_percent:.1f}%",
                    "Energy added": f"{stop.charge_added_kwh:.2f} kWh",
                    "Charging time": f"{stop.charging_time_seconds / 60:.1f} min",
                }
                for stop in route.charging_stops
            ],
            use_container_width=True,
            hide_index=True,
        )
    st.caption(
        "Synthetic trip: "
        f"{format_location(origin.locality, origin.nearest_landmark)} → "
        f"{format_location(destination.locality, destination.nearest_landmark)}. "
        "Battery and speed values are user-configured estimates."
    )
