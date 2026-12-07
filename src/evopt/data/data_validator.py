"""Validation helpers for road network graphs."""

from __future__ import annotations

import math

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

    invalid_coordinates: list[object] = []
    for node_id, attrs in graph.nodes(data=True):
        try:
            longitude = float(attrs["x"])
            latitude = float(attrs["y"])
        except (KeyError, TypeError, ValueError):
            invalid_coordinates.append(node_id)
            continue
        if (
            not math.isfinite(longitude)
            or not math.isfinite(latitude)
            or not -180 <= longitude <= 180
            or not -90 <= latitude <= 90
        ):
            invalid_coordinates.append(node_id)
    if invalid_coordinates:
        raise GraphValidationError(
            f"{len(invalid_coordinates)} graph nodes have missing or invalid OSM coordinates."
        )

    invalid_edges: list[tuple[object, object]] = []
    edge_attributes: set[str] = set()
    for start, end, attrs in graph.edges(data=True):
        edge_attributes.update(attrs)
        try:
            length = float(attrs["length"])
        except (KeyError, TypeError, ValueError):
            invalid_edges.append((start, end))
            continue
        if not math.isfinite(length) or length <= 0 or not attrs.get("highway"):
            invalid_edges.append((start, end))
    if invalid_edges:
        raise GraphValidationError(
            f"{len(invalid_edges)} road edges have missing highway tags or invalid lengths."
        )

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
