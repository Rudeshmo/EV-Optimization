"""Optional live SUMO smoke test; skipped when SUMO is not installed."""

from itertools import combinations
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

import pytest
import sumolib

from evopt.simulation.network_converter import resolve_sumo_home, sumo_binary
from evopt.simulation.sumo_runner import run_sumo_scenario


def _sumo_home() -> Path:
    try:
        return resolve_sumo_home()
    except FileNotFoundError:
        pytest.skip("SUMO is not installed; set SUMO_HOME to enable this integration test.")


def test_live_sumo_runs_a_deterministic_grid_trip(tmp_path):
    home = _sumo_home()
    netgenerate = sumo_binary(home, "netgenerate")
    network = tmp_path / "grid.net.xml"
    subprocess.run(
        [
            str(netgenerate),
            "--grid",
            "--grid.number",
            "3",
            "--grid.length",
            "200",
            "--output-file",
            str(network),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    sumo_network = sumolib.net.readNet(str(network))
    route_edges = None
    for origin, destination in combinations(sumo_network.getEdges(), 2):
        path, _ = sumo_network.getShortestPath(origin, destination)
        if path and len(path) >= 2:
            route_edges = " ".join(edge.getID() for edge in path)
            break
    assert route_edges is not None, "Generated test grid has no traversable edge pair."

    route_file = tmp_path / "grid.rou.xml"
    route_file.write_text(
        f"""<?xml version='1.0' encoding='utf-8'?>
<routes>
  <vType id='car' vClass='passenger'/>
  <route id='r0' edges='{route_edges}'/>
  <vehicle id='v0' type='car' route='r0' depart='0'/>
</routes>
""",
        encoding="utf-8",
    )
    artifacts = run_sumo_scenario(
        scenario_name="smoke",
        network_file=network,
        route_file=route_file,
        output_directory=tmp_path / "outputs",
        sumo_home=home,
        seed=7,
        end_time_seconds=300.0,
    )
    tripinfo = ET.parse(artifacts.tripinfo_file).getroot()
    assert len(tripinfo.findall("tripinfo")) == 1
    assert artifacts.summary_file.is_file()
    assert artifacts.battery_file.is_file()
