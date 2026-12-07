"""Shortest-distance road routing and edge travel-time estimates."""

from __future__ import annotations

from collections.abc import Hashable, Sequence
from dataclasses import dataclass
import math

import networkx as nx


@dataclass(frozen=True, slots=True)
class RoadPath:
    """A distance-shortest directed road path with estimated travel time."""

    nodes: tuple[Hashable, ...]
    distance_m: float
    travel_time_seconds: float


def _edge_attributes(graph: nx.Graph, start: Hashable, end: Hashable) -> dict[str, object]:
    edge_data = graph.get_edge_data(start, end)
    if edge_data is None:
        raise ValueError(f"Route references a missing road edge {start!r} -> {end!r}.")
    options = list(edge_data.values()) if graph.is_multigraph() else [edge_data]
    try:
        return min(options, key=lambda attrs: float(attrs["length"]))
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Road edge {start!r} -> {end!r} has no valid length.") from exc


def summarize_road_path(
    graph: nx.Graph,
    nodes: Sequence[Hashable],
    *,
    average_speed_kph: float = 30.0,
) -> RoadPath:
    """Measure a node path, using edge travel time or a fallback road speed."""
    if not math.isfinite(average_speed_kph) or average_speed_kph <= 0:
        raise ValueError("average_speed_kph must be finite and positive.")
    if not nodes:
        raise ValueError("A road path must contain at least one node.")
    distance_m = 0.0
    travel_time_seconds = 0.0
    fallback_speed_mps = average_speed_kph * 1000.0 / 3600.0
    for start, end in zip(nodes, nodes[1:], strict=False):
        attrs = _edge_attributes(graph, start, end)
        length = float(attrs["length"])
        if not math.isfinite(length) or length < 0:
            raise ValueError(f"Road edge {start!r} -> {end!r} has invalid length.")
        raw_time = attrs.get("travel_time")
        try:
            edge_time = float(raw_time) if raw_time is not None else math.nan
        except (TypeError, ValueError):
            edge_time = math.nan
        if not math.isfinite(edge_time) or edge_time <= 0:
            edge_time = length / fallback_speed_mps
        distance_m += length
        travel_time_seconds += edge_time
    return RoadPath(tuple(nodes), distance_m, travel_time_seconds)


def shortest_distance_path(
    graph: nx.Graph,
    origin: Hashable,
    destination: Hashable,
    *,
    average_speed_kph: float = 30.0,
) -> RoadPath:
    """Find a minimum-distance path respecting road direction and estimate time."""
    if origin not in graph:
        raise nx.NodeNotFound(f"Origin node {origin!r} is not present in the road graph.")
    if destination not in graph:
        raise nx.NodeNotFound(f"Destination node {destination!r} is not present in the road graph.")
    nodes = nx.shortest_path(graph, origin, destination, weight="length", method="dijkstra")
    return summarize_road_path(graph, nodes, average_speed_kph=average_speed_kph)


def reconstruct_dijkstra_path(
    source: Hashable,
    target: Hashable,
    predecessors: dict[Hashable, list[Hashable]],
) -> tuple[Hashable, ...]:
    """Reconstruct one shortest path from NetworkX predecessor output."""
    if source == target:
        return (source,)
    path = [target]
    while path[-1] != source:
        choices = predecessors.get(path[-1])
        if not choices:
            raise nx.NetworkXNoPath(f"No predecessor chain from {source!r} to {target!r}.")
        path.append(choices[0])
        if len(path) > len(predecessors) + 1:
            raise ValueError("Dijkstra predecessor map contains a cycle.")
    path.reverse()
    return tuple(path)
