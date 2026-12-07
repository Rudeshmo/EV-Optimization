"""Review the saved QAOA and classical placement experiments."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.components.charts import comparison_bars, show_chart
from app.components.data import load_json_report
from app.components.sidebar import init_page


init_page("Algorithm comparison", page_icon="⚖️")
st.title("Algorithm comparison")
st.caption("Compare saved solver runs with each experiment's configuration visible.")
classical = load_json_report("chennai_classical_seed42.json")
qaoa_report = load_json_report("chennai_qaoa_seed42.json")
if not classical or not qaoa_report:
    st.warning("One or more saved algorithm reports are missing from experiments/results/.")
    st.stop()

classical_parameters = classical["parameters"]
qaoa_parameters = qaoa_report["parameters"]
st.markdown("### Classical station placement")
st.caption(
    f"{classical_parameters['candidate_count']} candidates · budget {classical_parameters['station_budget']} · "
    f"{classical_parameters['coverage_radius_m'] / 1000:.1f} km radius"
)
classical_results = classical["results"]
labels = [item["algorithm"] for item in classical_results]
rows = [
    {
        "Algorithm": item["algorithm"],
        "Selected stations": ", ".join(item["selected_station_ids"]),
        "Objective": round(float(item["objective_value"]), 4),
        "Runtime (ms)": round(float(item["runtime_seconds"]) * 1000, 2),
        "Weighted coverage": f"{float(item['metrics']['weighted_coverage_fraction']) * 100:.2f}%",
        "Feasible": item["feasible"],
    }
    for item in classical_results
]
st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
left, right = st.columns(2)
with left:
    show_chart(
        comparison_bars(
            labels,
            [float(item["objective_value"]) for item in classical_results],
            title="Classical objective value",
            y_label="Objective",
        )
    )
with right:
    show_chart(
        comparison_bars(
            labels,
            [float(item["runtime_seconds"]) * 1000 for item in classical_results],
            title="Classical solver runtime",
            y_label="Milliseconds",
            colors=["#55758d", "#9ab5c5", "#0b7a66"],
        )
    )

st.markdown("### QAOA experiment")
qaoa = qaoa_report["qaoa"]
render = st.columns(4)
render[0].metric("QAOA stations", ", ".join(qaoa["selected_station_ids"]) or "None")
render[1].metric("Measured objective", f"{float(qaoa['objective_value']):.4f}")
render[2].metric("Qubits", str(qaoa["qubit_count"]))
render[3].metric("Feasible sample", str(bool(qaoa["feasible"])))
st.write(
    f"This saved QAOA run used {qaoa_parameters['candidate_count']} candidates and "
    f"{qaoa_parameters['demand_count']} demand points. The classical sample above used "
    f"{classical_parameters['candidate_count']} candidates and a different demand set, "
    "so their objective values are presented separately rather than treated as a head-to-head score."
)
st.caption(
    f"QAOA expected QUBO energy: {float(qaoa['expected_qubo_energy']):.3f}; "
    f"validated ground energy: {float(qaoa_report['qubo_validation']['ground_energy']):.3f}. "
    "This simulated small instance does not establish quantum advantage."
)
