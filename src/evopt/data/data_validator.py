"""Validation helpers for road network graphs."""

from __future__ import annotations

import networkx as nx

from evopt.core.exceptions import GraphValidationError


def validate_graph(graph: nx.Graph, *, require_edges: bool = True) -> dict[str, object]:
    """Validate graph shape and basic OSM road attributes, returning diagnostics.

    Raises:
        GraphValidationError: If the graph is empty, lacks coordinates, or has no edges.
    """
    if graph.number_of_nodes() == 0:
        raise GraphValidationError("Road graph contains no nodes.")
    if require_edges and graph.number_of_edges() == 0:
        raise GraphValidationError("Road graph contains no road edges.")

    missing_coordinates = [
        node_id
        for node_id, attrs in graph.nodes(data=True)
        if "x" not in attrs or "y" not in attrs
    ]
    if missing_coordinates:
        raise GraphValidationError(
            f"{len(missing_coordinates)} graph nodes are missing OSM x/y coordinates."
        )

    edge_attributes = {
        key for _, _, attrs in graph.edges(data=True) for key in attrs
    }
    return {
        "nodes": graph.number_of_nodes(),
        "edges": graph.number_of_edges(),
        "directed": graph.is_directed(),
        "strongly_connected_components": (
            nx.number_strongly_connected_components(graph)
            if graph.is_directed()
            else None
        ),
        "connected_components": (
            nx.number_connected_components(graph) if not graph.is_directed() else None
        ),
        "has_length_attribute": "length" in edge_attributes,
        "has_highway_attribute": "highway" in edge_attributes,
    }
