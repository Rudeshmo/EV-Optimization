"""OSM road network acquisition with deterministic local caching."""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Sequence

import networkx as nx

from evopt.core.exceptions import NetworkAcquisitionError
from evopt.data.data_validator import validate_graph

LOGGER = logging.getLogger(__name__)


def _cache_name(study_area: str, network_type: str) -> str:
    """Build a safe, stable GraphML cache filename."""
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", study_area).strip("_").lower()
    return f"{slug}_{network_type}.graphml"


def load_road_network(
    study_area: str,
    *,
    cache_dir: str | Path,
    network_type: str = "drive",
    bbox: Sequence[float] | None = None,
    offline: bool = False,
    simplify: bool = True,
    overpass_url: str | None = None,
    http_user_agent: str | None = None,
    overpass_rate_limit: bool | None = None,
    refresh: bool = False,
) -> nx.MultiDiGraph:
    """Load a cached OSM road graph or download and cache it.

    ``bbox`` follows OSMnx order: ``(west, south, east, north)``. If a download
    fails and a valid cache exists, the cache is used. ``offline=True`` never
    attempts network access.
    """
    if bbox is not None and len(bbox) != 4:
        raise ValueError("bbox must be (west, south, east, north).")
    cache_path = Path(cache_dir) / _cache_name(study_area, network_type)
    cache_path.parent.mkdir(parents=True, exist_ok=True)

    def load_cache() -> nx.MultiDiGraph:
        import osmnx as ox

        graph = ox.load_graphml(filepath=cache_path)
        validate_graph(graph)
        return graph  # type: ignore[return-value]

    if cache_path.exists() and not refresh:
        try:
            return load_cache()
        except Exception as exc:
            if offline:
                raise NetworkAcquisitionError(
                    f"Cached network at {cache_path} is invalid and offline mode is enabled: {exc}"
                ) from exc
            LOGGER.warning("Ignoring invalid network cache %s: %s", cache_path, exc)
    elif offline:
        raise NetworkAcquisitionError(f"Offline mode requested, but no cache exists at {cache_path}.")

    try:
        import osmnx as ox

        # The URL and identity can be configured for public Overpass mirrors.
        if overpass_url is not None:
            ox.settings.overpass_url = overpass_url.rstrip("/")
        if http_user_agent is not None:
            ox.settings.http_user_agent = http_user_agent
        if overpass_rate_limit is not None:
            ox.settings.overpass_rate_limit = overpass_rate_limit

        if bbox is None:
            graph = ox.graph_from_place(study_area, network_type=network_type, simplify=simplify)
        else:
            west, south, east, north = bbox
            graph = ox.graph_from_bbox(
                (west, south, east, north), network_type=network_type, simplify=simplify
            )
        validate_graph(graph)
        ox.save_graphml(graph, filepath=cache_path)
        return graph
    except Exception as exc:
        if cache_path.exists() and not refresh:
            try:
                LOGGER.warning("OSM download failed; using cached graph %s: %s", cache_path, exc)
                return load_cache()
            except Exception as cache_exc:
                raise NetworkAcquisitionError(
                    f"OSM download failed ({exc}); cached graph is also invalid ({cache_exc})."
                ) from exc
        raise NetworkAcquisitionError(
            f"Could not download road network for {study_area!r}: {exc}"
        ) from exc
