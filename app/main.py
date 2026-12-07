"""Streamlit multipage application entry point."""

from __future__ import annotations

from pathlib import Path
import sys

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = PROJECT_ROOT / "src"
for path in (PROJECT_ROOT, SOURCE_ROOT):
    path_text = str(path)
    if path_text not in sys.path:
        sys.path.insert(0, path_text)


st.set_page_config(
    page_title="EV Charging Network · Chennai",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

page = st.navigation(
    [
        st.Page("pages/01_city_overview.py", title="City overview", icon="🌆", default=True),
        st.Page("pages/02_demand_analysis.py", title="Demand analysis", icon="📍"),
        st.Page("pages/03_station_optimization.py", title="Station optimization", icon="🧭"),
        st.Page("pages/04_ev_route_planner.py", title="EV route planner", icon="🔋"),
        st.Page("pages/05_traffic_simulation.py", title="Traffic simulation", icon="🚦"),
        st.Page("pages/06_algorithm_comparison.py", title="Algorithm comparison", icon="⚖️"),
        st.Page("pages/07_experiment_reports.py", title="Experiment reports", icon="📑"),
    ]
)
page.run()
