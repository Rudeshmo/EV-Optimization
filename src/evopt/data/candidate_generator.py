"""Spatially distribute charging station candidates over road graph nodes."""

from __future__ import annotations

import numpy as np
import networkx as nx

from evopt.core.schemas import CandidateSite


def generate_candidates(
    graph: nx.Graph,
    count: int,
    *,
    seed: int = 42,
    installation_cost: float = 1.0,
) -> list[CandidateSite]:
    """Select road-node candidates using deterministic farthest-point sampling.

    The first node is selected from the graph with the supplied seed. Each next
    node maximizes its minimum great-circle distance to those already selected.
    This spreads a small candidate set across the study area without scanning OSM
    tags or inventing off-road coordinates.
    """
    if count < 0:
        raise ValueError("count must be non-negative.")
    if installation_cost < 0 or not np.isfinite(installation_cost):
        raise ValueError("installation_cost must be finite and non-negative.")
    if count > graph.number_of_nodes():
        raise ValueError("count cannot exceed the number of road graph nodes.")
    if count == 0:
        return []

    node_ids = list(graph.nodes)
    latitudes = np.asarray([float(graph.nodes[node]["y"]) for node in node_ids])
    longitudes = np.asarray([float(graph.nodes[node]["x"]) for node in node_ids])
    if not np.isfinite(latitudes).all() or not np.isfinite(longitudes).all():
        raise ValueError("Graph nodes must have finite geographic coordinates.")

    # Local equirectangular coordinates are accurate enough for selecting within
    # a city sized region and avoid building a pairwise distance matrix.
    mean_latitude = float(np.mean(latitudes))
    x = longitudes * np.cos(np.radians(mean_latitude))
    y = latitudes
    rng = np.random.default_rng(seed)
    chosen = [int(rng.integers(0, len(node_ids)))]
    min_distance_sq = (x - x[chosen[0]]) ** 2 + (y - y[chosen[0]]) ** 2
    min_distance_sq[chosen[0]] = -1

    while len(chosen) < count:
        next_index = int(np.argmax(min_distance_sq))
        chosen.append(next_index)
        distance_sq = (x - x[next_index]) ** 2 + (y - y[next_index]) ** 2
        min_distance_sq = np.minimum(min_distance_sq, distance_sq)
        min_distance_sq[chosen] = -1

    return [
        CandidateSite(
            station_id=f"S{rank:04d}",
            network_node=node_ids[index],
            latitude=float(latitudes[index]),
            longitude=float(longitudes[index]),
            installation_cost=float(installation_cost),
        )
        for rank, index in enumerate(chosen, start=1)
    ]
