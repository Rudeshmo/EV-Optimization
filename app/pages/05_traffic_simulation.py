"""Compare the recorded SUMO traffic scenarios."""

from __future__ import annotations

import folium
import streamlit as st
from streamlit_folium import st_folium

from app.components.charts import comparison_bars, show_chart
from app.components.data import load_json_report
from app.components.metric_cards import render_metrics
from app.components.sidebar import init_page


init_page("Traffic simulation", page_icon="🚦")
st.title("Traffic simulation")
st.caption("Observed SUMO output from matched baseline and EV-charging scenarios.")
report = load_json_report("chennai_sumo_seed42b.json")
if not report:
    st.warning("The saved SUMO report is missing. Run scripts/run_simulation.py after installing SUMO.")
    st.stop()

baseline = report["baseline"]
charging = report["charging_scenario"]
comparison = report["comparison_charging_minus_baseline"]
parameters = report["parameters"]
render_metrics(
    [
        ("Trips completed", f"{baseline['completed_vehicles']:,} / {charging['completed_vehicles']:,}", "Baseline / charging scenario"),
        ("EVs charged", str(charging["vehicles_charged"]), "At the selected SUMO charging station"),
        ("Energy delivered", f"{charging['total_energy_charged_wh'] / 1000:.1f} kWh", "SUMO charging-event output"),
        ("EV delay", f"{comparison['electric_average_trip_time_delta_seconds']:+.1f} s", "Mean paired EV trip-time change"),
    ]
)

left, right = st.columns([1.15, 1])
with left:
    show_chart(
        comparison_bars(
            ["Baseline", "Charging"],
            [float(baseline["average_travel_time_seconds"]), float(charging["average_travel_time_seconds"])],
            title="Mean trip time · all vehicles",
            y_label="Seconds",
            colors=["#55758d", "#0b7a66"],
        )
    )
    show_chart(
        comparison_bars(
            ["Baseline", "Charging"],
            [float(baseline["average_waiting_time_seconds"]), float(charging["average_waiting_time_seconds"])],
            title="Mean waiting time · all vehicles",
            y_label="Seconds",
            colors=["#55758d", "#0b7a66"],
        )
    )
with right:
    latitude = float(parameters["station_latitude"])
    longitude = float(parameters["station_longitude"])
    map_object = folium.Map(location=(latitude, longitude), zoom_start=13, tiles="OpenStreetMap")
    folium.Marker(
        (latitude, longitude),
        tooltip=f"Selected charger · {parameters['station_id']}",
        popup=f"CS_{parameters['station_id']} · 100 kW simulation charger",
        icon=folium.Icon(color="green", icon="bolt", prefix="fa"),
    ).add_to(map_object)
    folium.Rectangle(
        bounds=[
            [float(parameters["network_boundary"][1]), float(parameters["network_boundary"][0])],
            [float(parameters["network_boundary"][3]), float(parameters["network_boundary"][2])],
        ],
        color="#55758d",
        fill=False,
        tooltip="SUMO simulation boundary",
    ).add_to(map_object)
    st_folium(map_object, use_container_width=True, height=470, returned_objects=[], key="sumo-region-map")

st.markdown("### Run configuration")
st.json(
    {
        "SUMO version": parameters["sumo_version"],
        "vehicles": parameters["vehicle_count"],
        "electric vehicles": parameters["electric_vehicle_count"],
        "simulation duration (s)": parameters["simulation_duration_seconds"],
        "seed": parameters["seed"],
        "synthetic demand": report["demand_is_synthetic"],
        "matched traffic demand": report["traffic_demand_matched"],
    },
    expanded=False,
)
st.info("The trip demand is synthetic and the network covers a small Chennai subarea; the result is not calibrated to citywide traffic.")
