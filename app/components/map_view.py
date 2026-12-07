"""Folium maps for demand, charging stations, and route overlays."""

from __future__ import annotations

from collections.abc import Collection, Sequence
import html
from typing import Hashable

import folium
from folium.plugins import HeatMap
import networkx as nx
import pandas as pd
from streamlit_folium import st_folium

from evopt.core.schemas import CandidateSite


CHENNAI_CENTER = (13.0475, 80.2090)


def build_map(
    *,
    demand: pd.DataFrame | None = None,
    candidates: Sequence[CandidateSite] = (),
    selected_station_ids: Collection[str] = (),
    route_nodes: Sequence[Hashable] = (),
    graph: nx.Graph | None = None,
    highlight_demand_ids: Collection[str] = (),
    heatmap: bool = True,
    height: int = 620,
    center: tuple[float, float] | None = None,
    zoom_start: int = 10,
) -> folium.Map:
    coordinates = [
        (float(row.latitude), float(row.longitude))
        for row in demand.itertuples(index=False)
    ] if demand is not None and not demand.empty else []
    coordinates.extend((site.latitude, site.longitude) for site in candidates)
    if route_nodes and graph is not None:
        coordinates.extend(
            (float(graph.nodes[node]["y"]), float(graph.nodes[node]["x"]))
            for node in route_nodes
        )
    map_center = center or (coordinates[0] if coordinates else CHENNAI_CENTER)
    map_object = folium.Map(
        location=map_center,
        zoom_start=zoom_start,
        tiles="OpenStreetMap",
        control_scale=True,
        prefer_canvas=True,
    )
    if center is None and len(coordinates) > 1:
        latitudes, longitudes = zip(*coordinates, strict=True)
        map_object.fit_bounds(
            [[min(latitudes), min(longitudes)], [max(latitudes), max(longitudes)]],
            padding=(18, 18),
            max_zoom=12,
        )

    if demand is not None and not demand.empty:
        demand_group = folium.FeatureGroup(name="Synthetic demand", show=True)
        if heatmap:
            HeatMap(
                [
                    [float(row.latitude), float(row.longitude), float(row.demand_weight)]
                    for row in demand.itertuples(index=False)
                ],
                radius=15,
                blur=17,
                min_opacity=0.25,
                name="Weighted demand heat",
            ).add_to(demand_group)
        else:
            highlighted = set(highlight_demand_ids)
            for row in demand.itertuples(index=False):
                demand_id = str(row.demand_id)
                folium.CircleMarker(
                    location=(float(row.latitude), float(row.longitude)),
                    radius=7 if demand_id in highlighted else 3,
                    color="#ca5b32" if demand_id in highlighted else "#1e8b74",
                    fill=True,
                    fill_opacity=0.75,
                    weight=1,
                    tooltip=(
                        f"{html.escape(demand_id)} · {float(row.charging_demand_kwh):.1f} kWh"
                    ),
                ).add_to(demand_group)
        demand_group.add_to(map_object)

    selected = set(selected_station_ids)
    station_group = folium.FeatureGroup(name="Candidate stations", show=True)
    for site in candidates:
        is_selected = site.station_id in selected
        color = "#087c67" if is_selected else "#3c6593"
        folium.CircleMarker(
            location=(site.latitude, site.longitude),
            radius=9 if is_selected else 5,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.95 if is_selected else 0.75,
            weight=2 if is_selected else 1,
            tooltip=f"{html.escape(site.station_id)}{' · selected' if is_selected else ''}",
            popup=folium.Popup(
                f"<b>{html.escape(site.station_id)}</b><br>"
                f"{site.latitude:.5f}, {site.longitude:.5f}<br>"
                f"OSM node {html.escape(str(site.network_node))}",
                max_width=260,
            ),
        ).add_to(station_group)
    if candidates:
        station_group.add_to(map_object)

    if route_nodes and graph is not None:
        route_coordinates = [
            (float(graph.nodes[node]["y"]), float(graph.nodes[node]["x"]))
            for node in route_nodes
        ]
        folium.PolyLine(
            route_coordinates,
            color="#df6b39",
            weight=5,
            opacity=0.9,
            tooltip="Battery-feasible road route",
            name="Route",
        ).add_to(map_object)
        folium.Marker(route_coordinates[0], tooltip="Origin", icon=folium.Icon(color="green", icon="play")).add_to(map_object)
        folium.Marker(route_coordinates[-1], tooltip="Destination", icon=folium.Icon(color="red", icon="flag")).add_to(map_object)

    folium.LayerControl(collapsed=True).add_to(map_object)
    return map_object


def render_map(**kwargs: object) -> None:
    map_object = build_map(**kwargs)  # type: ignore[arg-type]
    st_folium(
        map_object,
        use_container_width=True,
        height=int(kwargs.get("height", 620)),
        returned_objects=[],
        key=f"evopt-map-{len(map_object._children)}-{kwargs.get('height', 620)}",
    )
