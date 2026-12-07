"""Tests for the placement script's GraphML demand-node ID compatibility."""

import networkx as nx

from scripts.run_optimization import _load_demand


def test_demand_csv_node_ids_match_numeric_graphml_ids(tmp_path):
    graph = nx.MultiDiGraph()
    graph.add_node(123, x=80.0, y=13.0)
    path = tmp_path / "demand.csv"
    path.write_text(
        "demand_id,latitude,longitude,charging_demand_kwh,demand_weight,network_node,synthetic\n"
        "D00001,13.0,80.0,20,0.5,123,true\n",
        encoding="utf-8",
    )
    demand = _load_demand(path, graph)
    assert demand[0].network_node == 123
