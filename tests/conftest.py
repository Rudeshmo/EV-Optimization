"""Small deterministic road graph fixtures."""

import networkx as nx
import pytest


@pytest.fixture
def sample_graph() -> nx.MultiDiGraph:
    graph = nx.MultiDiGraph(crs="EPSG:4326")
    graph.add_node(1, x=80.20, y=13.00)
    graph.add_node(2, x=80.25, y=13.02)
    graph.add_node(3, x=80.30, y=13.04)
    graph.add_edge(1, 2, length=500.0, highway="residential")
    graph.add_edge(2, 1, length=500.0, highway="residential")
    graph.add_edge(2, 3, length=700.0, highway="primary")
    graph.add_edge(3, 2, length=700.0, highway="primary")
    return graph
