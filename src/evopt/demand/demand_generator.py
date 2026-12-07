"""Reproducible synthetic demand sampled from OSM-bounded Chennai localities."""

from __future__ import annotations

from collections.abc import Sequence

import networkx as nx
import numpy as np

from evopt.demand.demand_model import DemandPoint
from evopt.demand.geography import (
    DEFAULT_LANDMARK_RADIUS_M,
    LocalityBoundary,
    MappedLandmark,
    locality_nodes,
    nearest_mapped_landmark,
)


def generate_demand(
    graph: nx.Graph,
    count: int,
    *,
    boundaries: Sequence[LocalityBoundary],
    landmarks: Sequence[MappedLandmark] = (),
    seed: int = 42,
    charging_kwh_range: tuple[float, float] = (8.0, 60.0),
    max_landmark_distance_m: float = DEFAULT_LANDMARK_RADIUS_M,
) -> list[DemandPoint]:
    """Generate synthetic estimates at road nodes inside selected study areas.

    The selected locality is assigned from the geometry containing the sampled
    road node. A landmark is included only when its mapped OSM point is in
    that same locality and no more than ``max_landmark_distance_m`` away.
    Demand and weights are synthetic model inputs, not measured EV statistics.
    """
    if count < 0:
        raise ValueError("count must be non-negative.")
    if not graph.number_of_nodes():
        raise ValueError("Cannot generate demand without graph nodes.")
    if not boundaries:
        raise ValueError("At least one verified OSM locality boundary is required.")
    low, high = charging_kwh_range
    if not np.isfinite([low, high]).all() or low <= 0 or high < low:
        raise ValueError("charging_kwh_range must be positive and ordered.")
    if not np.isfinite(max_landmark_distance_m) or max_landmark_distance_m < 0:
        raise ValueError("max_landmark_distance_m must be finite and non-negative.")

    nodes_by_locality = locality_nodes(graph, list(boundaries))
    empty_localities = [name for name, nodes in nodes_by_locality.items() if not nodes]
    if empty_localities:
        raise ValueError(
            "No road network nodes fall inside these OSM locality boundaries: "
            + ", ".join(empty_localities)
        )

    rng = np.random.default_rng(seed)
    mapped_landmarks = tuple(landmarks)
    points: list[DemandPoint] = []
    # Round-robin locality selection avoids letting polygon size set synthetic
    # demand totals; the shuffle keeps locality order from forming map patterns.
    schedule = np.arange(count, dtype=int) % len(boundaries)
    rng.shuffle(schedule)
    for index, boundary_index in enumerate(schedule):
        boundary = boundaries[int(boundary_index)]
        locality_nodes_list = nodes_by_locality[boundary.locality]
        node_id = locality_nodes_list[int(rng.integers(0, len(locality_nodes_list)))]
        attributes = graph.nodes[node_id]
        latitude = float(attributes["y"])
        longitude = float(attributes["x"])
        landmark, landmark_distance = nearest_mapped_landmark(
            latitude,
            longitude,
            boundary,
            mapped_landmarks,
            max_distance_m=max_landmark_distance_m,
        )
        demand_kwh = float(rng.uniform(low, high))
        points.append(
            DemandPoint(
                demand_id=f"D{index + 1:05d}",
                latitude=latitude,
                longitude=longitude,
                charging_demand_kwh=round(demand_kwh, 3),
                demand_weight=round(demand_kwh / high, 4),
                network_node=node_id,
                synthetic=True,
                locality=boundary.locality,
                nearest_landmark=landmark.name if landmark else None,
                nearest_landmark_distance_m=(
                    round(landmark_distance, 1) if landmark_distance is not None else None
                ),
                landmark_osm_type=landmark.osm_type if landmark else None,
                landmark_osm_id=landmark.osm_id if landmark else None,
            )
        )
    return points
