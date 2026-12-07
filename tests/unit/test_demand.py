"""Tests for reproducible spatially clustered synthetic demand."""

import pytest

from evopt.demand.demand_analyzer import summarize_demand
from evopt.demand.demand_generator import generate_demand


def test_demand_is_reproducible_and_snapped_to_network(sample_graph):
    centres = [(13.02, 80.25, 1.0)]
    a = generate_demand(sample_graph, 15, seed=7, centres=centres)
    b = generate_demand(sample_graph, 15, seed=7, centres=centres)
    assert [p.to_record() for p in a] == [p.to_record() for p in b]
    assert all(p.synthetic for p in a)
    assert {p.network_node for p in a} <= set(sample_graph.nodes)
    assert all(p.latitude == sample_graph.nodes[p.network_node]["y"] for p in a)


def test_demand_validation(sample_graph):
    with pytest.raises(ValueError, match="non-negative"):
        generate_demand(sample_graph, -1)
    with pytest.raises(ValueError, match="graph nodes"):
        generate_demand(type(sample_graph)(), 1)
    with pytest.raises(ValueError, match="must be finite"):
        generate_demand(sample_graph, 1, centres=[(13.0, 80.0, float("nan"))])
    with pytest.raises(ValueError, match="must be finite"):
        generate_demand(sample_graph, 1, cluster_sigma_degrees=float("nan"))


def test_demand_summary_marks_synthetic(sample_graph):
    points = generate_demand(sample_graph, 3, seed=2)
    summary = summarize_demand(points)
    assert summary["count"] == 3
    assert summary["total_charging_demand_kwh"] > 0
    assert summary["all_synthetic"] is True
