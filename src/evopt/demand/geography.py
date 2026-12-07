"""OSM-backed Chennai locality boundaries and mapped nearby places."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Any

import networkx as nx
import numpy as np
from shapely import contains_xy
from shapely.geometry import Point, shape
from shapely.geometry.base import BaseGeometry

DEFAULT_CHENNAI_LOCALITIES = (
    "Adyar",
    "T. Nagar",
    "Guindy",
    "Velachery",
    "Anna Nagar",
    "Perungudi",
    "Sholinganallur",
    "Tambaram",
    "Porur",
    "Mylapore",
)

CHENNAI_STUDY_BOUNDS = (80.05, 12.82, 80.36, 13.27)
DEFAULT_LANDMARK_RADIUS_M = 800.0


@dataclass(frozen=True, slots=True)
class LocalityBoundary:
    """A named OSM boundary or explicit study catchment geometry."""

    locality: str
    geometry: BaseGeometry
    osm_type: str
    osm_id: str
    display_name: str = ""
    boundary_kind: str = "osm_polygon"


@dataclass(frozen=True, slots=True)
class MappedLandmark:
    """A named mapped OSM feature that can be used as a nearby place label."""

    name: str
    latitude: float
    longitude: float
    osm_type: str
    osm_id: str


def load_locality_boundaries(
    path: str | Path,
    localities: tuple[str, ...] | list[str] | None = None,
) -> tuple[LocalityBoundary, ...]:
    """Load and validate cached Nominatim GeoJSON locality polygons."""
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(
            f"OSM locality boundaries not found at {source}. "
            "Run `python scripts/download_localities.py` first."
        )
    with source.open(encoding="utf-8") as handle:
        collection = json.load(handle)
    if collection.get("type") != "FeatureCollection":
        raise ValueError("Locality cache must be a GeoJSON FeatureCollection.")

    available: dict[str, LocalityBoundary] = {}
    for feature in collection.get("features", []):
        properties = feature.get("properties") or {}
        name = str(properties.get("locality", "")).strip()
        geometry_data = feature.get("geometry")
        if not name or not geometry_data:
            continue
        geometry = shape(geometry_data)
        if geometry.geom_type not in {"Polygon", "MultiPolygon"} or geometry.is_empty:
            raise ValueError(f"OSM locality {name!r} has no polygon boundary.")
        if not geometry.is_valid:
            raise ValueError(f"OSM locality {name!r} has an invalid polygon boundary.")
        available[name] = LocalityBoundary(
            locality=name,
            geometry=geometry,
            osm_type=str(properties.get("osm_type", "")),
            osm_id=str(properties.get("osm_id", "")),
            display_name=str(properties.get("display_name", "")),
            boundary_kind=str(properties.get("boundary_kind", "osm_polygon")),
        )

    selected_names = tuple(localities) if localities is not None else tuple(available)
    missing = [name for name in selected_names if name not in available]
    if missing:
        raise ValueError(
            "OSM boundary cache is missing requested localities: " + ", ".join(missing)
        )
    return tuple(available[name] for name in selected_names)


def load_mapped_landmarks(path: str | Path | None) -> tuple[MappedLandmark, ...]:
    """Load point GeoJSON exported from named OpenStreetMap features."""
    if path is None or not Path(path).is_file():
        return ()
    with Path(path).open(encoding="utf-8") as handle:
        collection = json.load(handle)
    if collection.get("type") != "FeatureCollection":
        raise ValueError("Landmark cache must be a GeoJSON FeatureCollection.")
    landmarks: list[MappedLandmark] = []
    for feature in collection.get("features", []):
        properties = feature.get("properties") or {}
        name = str(properties.get("name", "")).strip()
        geometry_data = feature.get("geometry")
        if not name or not geometry_data:
            continue
        geometry = shape(geometry_data)
        if geometry.geom_type != "Point" or geometry.is_empty:
            continue
        longitude, latitude = geometry.coords[0]
        landmarks.append(
            MappedLandmark(
                name=name,
                latitude=float(latitude),
                longitude=float(longitude),
                osm_type=str(properties.get("osm_type", "")),
                osm_id=str(properties.get("osm_id", "")),
            )
        )
    return tuple(landmarks)


def locality_nodes(
    graph: nx.Graph,
    boundaries: tuple[LocalityBoundary, ...] | list[LocalityBoundary],
) -> dict[str, tuple[str | int, ...]]:
    """Assign graph nodes inside selected locality geometries to one locality."""
    node_ids: list[str | int] = []
    latitudes: list[float] = []
    longitudes: list[float] = []
    west, south, east, north = CHENNAI_STUDY_BOUNDS
    for node_id, attributes in graph.nodes(data=True):
        try:
            latitude = float(attributes["y"])
            longitude = float(attributes["x"])
        except (KeyError, TypeError, ValueError):
            continue
        if not np.isfinite([latitude, longitude]).all():
            continue
        if not (west <= longitude <= east and south <= latitude <= north):
            continue
        node_ids.append(node_id)
        latitudes.append(latitude)
        longitudes.append(longitude)

    boundary_list = list(boundaries)
    longitude_array = np.asarray(longitudes)
    latitude_array = np.asarray(latitudes)
    inside_by_boundary = [
        contains_xy(boundary.geometry, longitude_array, latitude_array)
        for boundary in boundary_list
    ]
    assigned = np.full(len(node_ids), -1, dtype=int)

    # Real OSM polygons take precedence over approximate point catchments when
    # their extents overlap. If several point catchments overlap, use the
    # closest underlying mapped locality point.
    polygon_indexes = sorted(
        (
            index
            for index, boundary in enumerate(boundary_list)
            if boundary.boundary_kind == "osm_polygon"
        ),
        key=lambda index: boundary_list[index].geometry.area,
    )
    for index in polygon_indexes:
        assignable = inside_by_boundary[index] & (assigned < 0)
        assigned[assignable] = index

    point_indexes = [
        index
        for index, boundary in enumerate(boundary_list)
        if boundary.boundary_kind != "osm_polygon"
    ]
    closest_distance = np.full(len(node_ids), np.inf)
    point_assignment = np.full(len(node_ids), -1, dtype=int)
    for index in point_indexes:
        boundary = boundary_list[index]
        center = boundary.geometry.centroid
        latitude_scale = 111_320.0
        longitude_scale = latitude_scale * np.cos(np.radians(center.y))
        distance = np.hypot(
            (latitude_array - center.y) * latitude_scale,
            (longitude_array - center.x) * longitude_scale,
        )
        assignable = inside_by_boundary[index] & (assigned < 0) & (distance < closest_distance)
        point_assignment[assignable] = index
        closest_distance[assignable] = distance[assignable]
    assigned[assigned < 0] = point_assignment[assigned < 0]

    return {
        boundary.locality: tuple(
            node for node, assigned_index in zip(node_ids, assigned, strict=True)
            if assigned_index == index
        )
        for index, boundary in enumerate(boundary_list)
    }


def nearest_mapped_landmark(
    latitude: float,
    longitude: float,
    locality: LocalityBoundary,
    landmarks: tuple[MappedLandmark, ...] | list[MappedLandmark],
    *,
    max_distance_m: float = DEFAULT_LANDMARK_RADIUS_M,
) -> tuple[MappedLandmark | None, float | None]:
    """Find a nearby named mapped feature inside the same locality, if any."""
    if max_distance_m < 0:
        raise ValueError("max_distance_m must be non-negative.")

    def normalized_name(value: str) -> str:
        return "".join(character.casefold() for character in value if character.isalnum())

    locality_label = normalized_name(locality.locality)
    candidates: list[tuple[float, MappedLandmark]] = []
    lat_radians = np.radians(latitude)
    for landmark in landmarks:
        if normalized_name(landmark.name) == locality_label:
            continue
        if not locality.geometry.covers(Point(landmark.longitude, landmark.latitude)):
            continue
        point_lat = np.radians(landmark.latitude)
        dlat = point_lat - lat_radians
        dlon = np.radians(landmark.longitude - longitude)
        a = np.sin(dlat / 2) ** 2 + np.cos(lat_radians) * np.cos(point_lat) * np.sin(dlon / 2) ** 2
        distance_m = float(6_371_000 * 2 * np.arcsin(np.sqrt(min(1.0, float(a)))))
        if distance_m <= max_distance_m:
            candidates.append((distance_m, landmark))
    if not candidates:
        return None, None
    distance_m, landmark = min(candidates, key=lambda item: item[0])
    return landmark, distance_m


def select_nominatim_locality(
    results: list[dict[str, Any]], *, locality: str
) -> dict[str, Any]:
    """Choose a mapped polygon or named locality point in the Chennai extent.

    Some Chennai neighbourhoods are mapped as OSM place nodes without a
    boundary polygon. The downloader turns those points into labelled study
    catchments; it does not describe them as OSM administrative boundaries.
    """
    west, south, east, north = CHENNAI_STUDY_BOUNDS
    polygon_candidates: list[dict[str, Any]] = []
    point_candidates: list[tuple[int, dict[str, Any]]] = []
    zone_candidates: list[dict[str, Any]] = []
    locality_key = "".join(character.casefold() for character in locality if character.isalnum())
    for result in results:
        geometry_data = result.get("geojson")
        if not geometry_data:
            continue
        geometry = shape(geometry_data)
        center = geometry.representative_point()
        if west <= center.x <= east and south <= center.y <= north:
            address_type = str(result.get("addresstype") or result.get("type") or "")
            if geometry.geom_type in {"Polygon", "MultiPolygon"}:
                if address_type in {
                    "suburb",
                    "neighbourhood",
                    "quarter",
                    "locality",
                    "city",
                    "town",
                    "municipality",
                }:
                    name = str(result.get("name", ""))
                    name_key = "".join(
                        character.casefold() for character in name if character.isalnum()
                    )
                    is_zone = bool(re.match(r"zone\s+\d+", name, flags=re.IGNORECASE))
                    if is_zone and locality_key in name_key:
                        zone_candidates.append(result)
                    elif locality_key and locality_key in name_key:
                        polygon_candidates.append(result)
            point_priority = {
                "suburb": 0,
                "neighbourhood": 0,
                "quarter": 0,
                "locality": 0,
                "city": 1,
                "town": 1,
                "village": 1,
            }.get(address_type)
            if geometry.geom_type == "Point" and point_priority is not None:
                point_candidates.append((point_priority, result))
    if polygon_candidates:
        return polygon_candidates[0]
    if point_candidates:
        return min(point_candidates, key=lambda item: item[0])[1]
    if zone_candidates:
        return zone_candidates[0]
    raise ValueError(
        f"Nominatim did not return a mapped locality boundary or place point for "
        f"{locality!r} inside the Chennai study area."
    )
