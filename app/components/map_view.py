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
from shapely.geometry import shape

from evopt.core.schemas import CandidateSite
from app.components.location_labels import format_location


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
    locality_boundaries: Sequence[dict[str, object]] = (),
    selected_locality: str | None = None,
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
    selected_boundary = next(
        (
            feature
            for feature in locality_boundaries
            if (feature.get("properties") or {}).get("locality") == selected_locality
        ),
        None,
    )
    if selected_boundary:
        properties = selected_boundary.get("properties") or {}
        locality_center = (
            float(properties["label_latitude"]),
            float(properties["label_longitude"]),
        )
        west, south, east, north = shape(selected_boundary["geometry"]).bounds
        coordinates.extend(((south, west), (north, east)))
    else:
        locality_center = None
    map_center = center or locality_center or (coordinates[0] if coordinates else CHENNAI_CENTER)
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

    if locality_boundaries:
        feature_collection = {"type": "FeatureCollection", "features": list(locality_boundaries)}
        locality_group = folium.FeatureGroup(name="Locality study areas", show=True)

        def locality_style(feature: dict[str, object]) -> dict[str, object]:
            properties = feature.get("properties") or {}
            is_selected = properties.get("locality") == selected_locality
            style: dict[str, object] = {
                "color": "#b4532a" if is_selected else "#236e65",
                "weight": 3 if is_selected else 1.5,
                "fillColor": "#e6a36d" if is_selected else "#6eb7a7",
                "fillOpacity": 0.24 if is_selected else 0.1,
            }
            if properties.get("boundary_kind") == "osm_point_catchment":
                style["dashArray"] = "5 4"
                style["fillOpacity"] = 0.08
            return style

        folium.GeoJson(
            feature_collection,
            name="Mapped locality geometry",
            style_function=locality_style,
            tooltip=folium.GeoJsonTooltip(fields=["locality"], aliases=["Locality:"]),
            popup=folium.GeoJsonPopup(
                fields=["locality", "boundary_note"],
                aliases=["Locality:", "Mapped area basis:"],
            ),
        ).add_to(locality_group)
        for feature in locality_boundaries:
            properties = feature.get("properties") or {}
            locality = str(properties.get("locality", ""))
            if not locality:
                continue
            label_location = (
                float(properties["label_latitude"]),
                float(properties["label_longitude"]),
            )
            folium.Marker(
                label_location,
                icon=folium.DivIcon(
                    html=(
                        '<div style="font-size:12px;font-weight:700;color:#123c39;'
                        'text-shadow:-1px -1px 2px white,1px 1px 2px white;white-space:nowrap">'
                        f"{html.escape(locality)}</div>"
                    ),
                    icon_size=(130, 20),
                    icon_anchor=(0, 0),
                ),
                tooltip=locality,
            ).add_to(locality_group)
        locality_group.add_to(map_object)

    if demand is not None and not demand.empty:
        if heatmap:
            demand_group = folium.FeatureGroup(name="Synthetic demand heat", show=True)
            HeatMap(
                [
                    [float(row.latitude), float(row.longitude), float(getattr(row, "demand_weight", 1.0))]
                    for row in demand.itertuples(index=False)
                ],
                radius=16,
                blur=18,
                min_opacity=0.25,
                name="Weighted demand heat",
            ).add_to(demand_group)
            demand_group.add_to(map_object)

        demand_points_group = folium.FeatureGroup(name="Demand points", show=True)
        highlighted = set(highlight_demand_ids)
        for row in demand.itertuples(index=False):
            demand_id = str(getattr(row, "demand_id", ""))
            locality = str(getattr(row, "locality", ""))
            landmark = getattr(row, "nearest_landmark", None)
            location_label = format_location(locality, landmark)
            amount = float(row.charging_demand_kwh)
            locality_text = html.escape(locality or "Locality unavailable")
            landmark_text = html.escape(str(landmark)) if landmark else "—"
            popup_html = (
                f"<b>{html.escape(location_label)}</b><br>"
                f"Locality: {locality_text}<br>"
                f"Nearest landmark: {landmark_text}<br>"
                f"Estimated charging demand: {amount:.1f} kWh<br>"
                "Synthetic estimate"
            )
            color = "#ca5b32" if demand_id in highlighted else "#174f49"
            folium.CircleMarker(
                location=(float(row.latitude), float(row.longitude)),
                radius=6 if demand_id in highlighted else 3,
                color=color,
                fill_color=color,
                fill=True,
                fill_opacity=0.82,
                weight=1,
                tooltip=f"{html.escape(location_label)} · {amount:.1f} kWh",
                popup=folium.Popup(popup_html, max_width=300),
            ).add_to(demand_points_group)
        demand_points_group.add_to(map_object)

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
