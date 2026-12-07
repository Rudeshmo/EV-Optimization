"""Deterministic placement objective and solver tests."""

import networkx as nx
import numpy as np
import pytest

from evopt.core.schemas import CandidateSite
from evopt.data.candidate_generator import generate_candidates
from evopt.demand.demand_model import DemandPoint
from evopt.optimization.classical.exact_solver import solve_exact
from evopt.optimization.classical.greedy_solver import solve_greedy
from evopt.optimization.constraints import PlacementConstraints
from evopt.optimization.objectives import PlacementProblem, build_placement_problem


@pytest.fixture
def small_problem():
    demands = (
        DemandPoint("D1", 13.0, 80.0, 20.0, 1.0, "d1"),
        DemandPoint("D2", 13.0, 80.0, 30.0, 2.0, "d2"),
    )
    sites = (
        CandidateSite("S1", "s1", 13.0, 80.0, 1.0),
        CandidateSite("S2", "s2", 13.0, 80.0, 2.0),
    )
    return PlacementProblem(
        demand_points=demands,
        candidates=sites,
        distances_m=np.asarray([[0.0, 1000.0], [1000.0, 0.0]]),
        coverage_radius_m=2000.0,
        distance_penalty=0.2,
        installation_cost_penalty=0.05,
    )


def test_objective_manual_values_for_all_assignments(small_problem):
    # Service matrix is [[1.0, 0.9], [1.8, 2.0]]. Each demand contributes
    # its maximum service score once; each selected site costs 0.05 per unit.
    assert small_problem.evaluate([])[0] == pytest.approx(0.0)
    assert small_problem.evaluate([0])[0] == pytest.approx(2.75)
    assert small_problem.evaluate([1])[0] == pytest.approx(2.80)
    assert small_problem.evaluate([0, 1])[0] == pytest.approx(2.85)


def test_metrics_include_weighted_coverage_and_access_distance(small_problem):
    objective, metrics = small_problem.evaluate([0])
    assert objective == pytest.approx(2.75)
    assert metrics["weighted_coverage_fraction"] == pytest.approx(1.0)
    assert metrics["average_access_distance_m"] == pytest.approx(2000.0 / 3.0)


def test_greedy_and_exact_respect_budget(small_problem):
    constraints = PlacementConstraints(station_budget=1)
    greedy = solve_greedy(small_problem, constraints)
    exact = solve_exact(small_problem, constraints)
    assert greedy.feasible and exact.feasible
    assert len(greedy.selected_sites) <= 1
    assert exact.objective_value == pytest.approx(2.8)
    assert exact.selected_sites[0].station_id == "S2"


def test_exact_matches_all_subsets_and_cost_ceiling(small_problem):
    constraints = PlacementConstraints(station_budget=2, installation_budget=1.0)
    exact = solve_exact(small_problem, constraints)
    assert exact.feasible
    assert [site.station_id for site in exact.selected_sites] == ["S1"]
    with pytest.raises(ValueError, match="above limit"):
        solve_exact(small_problem, PlacementConstraints(station_budget=2), max_assignments=2)


def test_candidate_generation_is_unique_deterministic_and_on_road(sample_graph):
    a = generate_candidates(sample_graph, 3, seed=9)
    b = generate_candidates(sample_graph, 3, seed=9)
    assert a == b
    assert len({site.network_node for site in a}) == 3
    assert all(site.network_node in sample_graph for site in a)
    with pytest.raises(ValueError, match="cannot exceed"):
        generate_candidates(sample_graph, 4)


def test_directed_demand_to_candidate_distance_uses_one_way_direction():
    graph = nx.MultiDiGraph()
    graph.add_node("d", x=80.0, y=13.0)
    graph.add_node("s", x=80.01, y=13.0)
    graph.add_edge("d", "s", length=120.0, highway="residential")
    demand = [DemandPoint("D1", 13.0, 80.0, 10.0, 1.0, "d")]
    site = [CandidateSite("S1", "s", 13.0, 80.01)]
    problem = build_placement_problem(graph, demand, site, coverage_radius_m=500)
    assert problem.distances_m[0, 0] == pytest.approx(120.0)


def test_problem_rejects_invalid_distances_and_duplicate_ids(small_problem):
    with pytest.raises(ValueError, match="shape"):
        PlacementProblem(
            small_problem.demand_points,
            small_problem.candidates,
            np.zeros((1, 1)),
            1000,
        )
    duplicate = CandidateSite("S1", "different", 13.0, 80.1)
    with pytest.raises(ValueError, match="unique"):
        build_placement_problem(
            nx.MultiDiGraph(),
            small_problem.demand_points,
            [small_problem.candidates[0], duplicate],
        )


def test_or_tools_matches_exact_on_small_instance(small_problem):
    ortools = pytest.importorskip("ortools.sat.python.cp_model")
    assert ortools is not None
    from evopt.optimization.classical.ortools_solver import solve_ortools

    constraints = PlacementConstraints(station_budget=2)
    exact = solve_exact(small_problem, constraints)
    solved = solve_ortools(small_problem, constraints)
    assert solved.feasible
    assert solved.objective_value == pytest.approx(exact.objective_value, abs=1e-4)


def test_or_tools_respects_installation_cost_ceiling(small_problem):
    pytest.importorskip("ortools.sat.python.cp_model")
    from evopt.optimization.classical.ortools_solver import solve_ortools

    solved = solve_ortools(
        small_problem,
        PlacementConstraints(station_budget=2, installation_budget=1.0),
    )
    assert solved.feasible
    assert [site.station_id for site in solved.selected_sites] == ["S1"]


def test_builder_rejects_demand_node_outside_graph(sample_graph):
    demand = [DemandPoint("D1", 13.0, 80.0, 10.0, 1.0, "missing-node")]
    site = [CandidateSite("S1", 1, 13.0, 80.2)]
    with pytest.raises(ValueError, match="demand points reference nodes outside"):
        build_placement_problem(sample_graph, demand, site)


def test_exact_solver_refuses_unbounded_instance(small_problem):
    with pytest.raises(ValueError, match="above limit"):
        solve_exact(small_problem, PlacementConstraints(station_budget=2), max_assignments=1)
