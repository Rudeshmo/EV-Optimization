"""Browse and download saved experiment reports."""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from app.components.data import RESULTS_PATH
from app.components.sidebar import init_page


init_page("Experiment reports", page_icon="📑")
st.title("Experiment reports")
st.caption("Inspect reproducible JSON outputs saved by the optimization, routing, QAOA, and SUMO workflows.")
reports = sorted(RESULTS_PATH.glob("*.json")) if RESULTS_PATH.is_dir() else []
if not reports:
    st.info("No experiment JSON files are available in experiments/results/.")
    st.stop()

report_path = st.selectbox("Report", reports, format_func=lambda path: path.name)
try:
    content = report_path.read_text(encoding="utf-8")
    payload = json.loads(content)
except (OSError, json.JSONDecodeError) as exc:
    st.error(f"Could not read this report: {exc}")
    st.stop()

parameters = payload.get("parameters", {}) if isinstance(payload, dict) else {}
st.markdown("### Run parameters")
st.json(parameters, expanded=True)
st.download_button(
    "Download report JSON",
    data=content,
    file_name=report_path.name,
    mime="application/json",
    use_container_width=True,
)
with st.expander("Full report data"):
    st.json(payload, expanded=False)

relative_path = report_path.relative_to(Path.cwd()) if report_path.is_relative_to(Path.cwd()) else report_path.name
st.caption(f"Local path: {relative_path}")
