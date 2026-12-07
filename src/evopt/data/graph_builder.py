"""Graph loading and validation entry points."""

from __future__ import annotations

from pathlib import Path

import networkx as nx
import osmnx as ox

from evopt.data.data_validator import validate_graph


def load_graphml(path: str | Path, *, validate: bool = True) -> nx.MultiDiGraph:
    """Load a GraphML road network and optionally validate its basic attributes."""
    graph = ox.load_graphml(filepath=Path(path))
    if validate:
        validate_graph(graph)
    return graph  # type: ignore[return-value]
