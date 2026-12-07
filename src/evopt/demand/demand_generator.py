"""Reproducible, spatially clustered synthetic EV demand generation."""

from __future__ import annotations

from collections.abc import Sequence

import networkx as nx
import numpy as np

from evopt.demand.demand_model import DemandPoint

# Activity centres spanning Chennai and its suburbs; these are synthetic priors,
# not observed EV registrations or charging sessions.
CHENNAI_ACTIVITY_CENTRES: tuple[tuple[float, float, float], ...] = (
    (13.0827, 80.2707, 0.35),  # central Chennai
    (12.9249, 80.1000, 0.18),  # Tambaram
    (13.1143, 80.1548, 0.16),  # Ambattur
    (12.9010, 80.2279, 0.16),  # Sholinganallur
    (13.1143, 80.1010, 0.15),  # Avadi
)


def _haversine_nearest(
    latitude: float,
    longitude: float,
    node_latitudes: np.ndarray,
    node_longitudes: np.ndarray,
) -> int:
    """Index of the closest graph node using great-circle distance."""
    lat1 = np.radians(latitude)
    lat2 = np.radians(node_latitudes)
    dlat = lat2 - lat1
    dlon = np.radians(node_longitudes - longitude)
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    return int(np.argmin(a))


def generate_demand(
    graph: nx.Graph,
    count: int,
    *,
    seed: int = 42,
    centres: Sequence[tuple[float, float, float]] = CHENNAI_ACTIVITY_CENTRES,
    cluster_sigma_degrees: float = 0.035,
    charging_kwh_range: tuple[float, float] = (8.0, 60.0),
) -> list[DemandPoint]:
    """Generate synthetic demand clustered around activity centres and snap to roads.

    Centre tuples are ``(latitude, longitude, probability)``. Coordinates are
    snapped to nearest graph nodes, so every generated demand is routable on the
    supplied graph. Results are deterministic for an identical graph and seed.
    """
    if count < 0:
        raise ValueError("count must be non-negative.")
    if not graph.number_of_nodes():
        raise ValueError("Cannot generate demand without graph nodes.")
    if not centres:
        raise ValueError("At least one activity centre is required.")
    if cluster_sigma_degrees < 0:
        raise ValueError("cluster_sigma_degrees must be non-negative.")
    low, high = charging_kwh_range
    if low <= 0 or high < low:
        raise ValueError("charging_kwh_range must be positive and ordered.")

    probabilities = np.asarray([centre[2] for centre in centres], dtype=float)
    if np.any(probabilities < 0) or probabilities.sum() <= 0:
        raise ValueError("Centre probabilities must be non-negative with a positive sum.")
    probabilities /= probabilities.sum()

    node_ids = list(graph.nodes)
    node_latitudes = np.asarray([float(graph.nodes[n]["y"]) for n in node_ids])
    node_longitudes = np.asarray([float(graph.nodes[n]["x"]) for n in node_ids])
    rng = np.random.default_rng(seed)
    points: list[DemandPoint] = []
    for index in range(count):
        centre_index = int(rng.choice(len(centres), p=probabilities))
        centre_lat, centre_lon, _ = centres[centre_index]
        sampled_lat = centre_lat + rng.normal(0, cluster_sigma_degrees)
        sampled_lon = centre_lon + rng.normal(0, cluster_sigma_degrees)
        node_index = _haversine_nearest(
            sampled_lat, sampled_lon, node_latitudes, node_longitudes
        )
        demand_kwh = float(rng.uniform(low, high))
        points.append(
            DemandPoint(
                demand_id=f"D{index + 1:05d}",
                latitude=float(node_latitudes[node_index]),
                longitude=float(node_longitudes[node_index]),
                charging_demand_kwh=round(demand_kwh, 3),
                demand_weight=round(demand_kwh / high, 4),
                network_node=node_ids[node_index],
            )
        )
    return points
