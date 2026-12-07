"""Road graph processing utilities."""

from __future__ import annotations

import networkx as nx


def largest_connected_component(graph: nx.Graph) -> nx.Graph:
    """Return a copy of the largest connected component suitable for routing.

    For directed road graphs, strong connectivity is used so every retained node can
    reach every other retained node following one-way restrictions.
    """
    if graph.number_of_nodes() == 0:
        return graph.copy()
    components = (
        nx.strongly_connected_components(graph)
        if graph.is_directed()
        else nx.connected_components(graph)
    )
    largest = max(components, key=len)
    return graph.subgraph(largest).copy()


def graph_statistics(graph: nx.Graph) -> dict[str, int | float | bool]:
    """Return compact graph size and connectivity statistics."""
    components = (
        nx.number_strongly_connected_components(graph)
        if graph.is_directed()
        else nx.number_connected_components(graph)
    ) if graph.number_of_nodes() else 0
    return {
        "nodes": graph.number_of_nodes(),
        "edges": graph.number_of_edges(),
        "directed": graph.is_directed(),
        "components": components,
        "density": nx.density(graph),
    }
