"""Tests for graph loading, caching, validation, and processing."""

import sys
import types

import networkx as nx
import osmnx as ox
import pytest

from evopt.core.exceptions import GraphValidationError, NetworkAcquisitionError
from evopt.data.data_validator import validate_graph
from evopt.data.graph_builder import load_graphml
from evopt.data.graph_processor import largest_connected_component
from evopt.data.osm_loader import load_road_network


def test_graph_validation_reports_osm_attributes(sample_graph):
    result = validate_graph(sample_graph)
    assert result["nodes"] == 3
    assert result["edges"] == 4
    assert result["has_length_attribute"] is True
    assert result["has_highway_attribute"] is True
    assert result["strongly_connected_components"] == 1


def test_graphml_loader_restores_numeric_edge_attributes(tmp_path, sample_graph):
    path = tmp_path / "sample.graphml"
    ox.save_graphml(sample_graph, filepath=path)
    graph = load_graphml(path)
    edge = next(iter(graph.edges(data=True)))
    assert isinstance(edge[2]["length"], float)


def test_graph_validation_rejects_missing_coordinates():
    graph = nx.Graph()
    graph.add_node("x")
    graph.add_edge("x", "y")
    with pytest.raises(GraphValidationError, match="missing or invalid OSM coordinates"):
        validate_graph(graph)


def test_graph_validation_rejects_non_finite_coordinates(sample_graph):
    sample_graph.nodes[1]["x"] = float("nan")
    with pytest.raises(GraphValidationError, match="invalid OSM coordinates"):
        validate_graph(sample_graph)


def test_graph_validation_rejects_invalid_road_lengths(sample_graph):
    sample_graph[1][2][0]["length"] = float("inf")
    with pytest.raises(GraphValidationError, match="invalid lengths"):
        validate_graph(sample_graph)


def test_largest_component_uses_strong_connectivity(sample_graph):
    sample_graph.add_node(99, x=80.0, y=13.0)
    result = largest_connected_component(sample_graph)
    assert set(result.nodes) == {1, 2, 3}


def test_offline_mode_requires_cache(tmp_path):
    with pytest.raises(NetworkAcquisitionError, match="Offline mode"):
        load_road_network("Test Area", cache_dir=tmp_path, offline=True)


def test_cached_graph_avoids_osm_download(tmp_path, sample_graph, monkeypatch):
    cache = tmp_path / "test_area_drive.graphml"
    nx.write_graphml(sample_graph, cache)
    fake_osmnx = types.SimpleNamespace(
        graph_from_place=lambda *args, **kwargs: pytest.fail("cache should prevent download"),
        load_graphml=lambda filepath: nx.read_graphml(filepath),
    )
    monkeypatch.setitem(sys.modules, "osmnx", fake_osmnx)
    graph = load_road_network("Test Area", cache_dir=tmp_path)
    assert graph.number_of_nodes() == 3


def test_download_is_saved_to_cache(tmp_path, sample_graph, monkeypatch):
    calls = []

    def save(graph, filepath):
        nx.write_graphml(graph, filepath)

    fake_osmnx = types.SimpleNamespace(
        graph_from_place=lambda *args, **kwargs: calls.append((args, kwargs)) or sample_graph,
        save_graphml=save,
    )
    monkeypatch.setitem(sys.modules, "osmnx", fake_osmnx)
    graph = load_road_network("Test Area", cache_dir=tmp_path)
    assert graph.number_of_nodes() == 3
    assert (tmp_path / "test_area_drive.graphml").exists()
    assert calls[0][0] == ("Test Area",)


def test_refresh_replaces_existing_graph_cache(tmp_path, sample_graph, monkeypatch):
    cache = tmp_path / "test_area_drive.graphml"
    nx.write_graphml(sample_graph, cache)
    refreshed = sample_graph.copy()
    refreshed.add_node(4, x=80.31, y=13.05)
    calls = []

    def save(graph, filepath):
        nx.write_graphml(graph, filepath)

    fake_osmnx = types.SimpleNamespace(
        graph_from_place=lambda *args, **kwargs: calls.append((args, kwargs)) or refreshed,
        load_graphml=lambda filepath: pytest.fail("refresh must bypass the existing cache"),
        save_graphml=save,
    )
    monkeypatch.setitem(sys.modules, "osmnx", fake_osmnx)
    graph = load_road_network("Test Area", cache_dir=tmp_path, refresh=True)
    assert graph.number_of_nodes() == 4
    assert len(calls) == 1


def test_download_failure_is_reported_without_cache(tmp_path, monkeypatch):
    fake_osmnx = types.SimpleNamespace(
        graph_from_place=lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("offline"))
    )
    monkeypatch.setitem(sys.modules, "osmnx", fake_osmnx)
    with pytest.raises(NetworkAcquisitionError, match="Could not download"):
        load_road_network("Test Area", cache_dir=tmp_path)
