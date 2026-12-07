"""Battery-aware route planning tests on a deterministic directed graph."""

from dataclasses import replace

import networkx as nx
import pytest

from evopt.core.schemas import CandidateSite
from evopt.routing.battery_model import BatteryModel
from evopt.routing.graph_router import shortest_distance_path
from evopt.routing.route_optimizer import plan_route
from evopt.routing.route_validator import validate_route
from evopt.services.routing_service import RoutingService


def _line_graph() -> nx.MultiDiGraph:
    graph = nx.MultiDiGraph()
    for node in (1, 2, 3):
        graph.add_node(node, x=80.0 + node / 100.0, y=13.0)
    graph.add_edge(1, 2, length=500.0, highway="residential")
    graph.add_edge(2, 3, length=700.0, highway="primary")
    return graph


def _station(node: int = 2, station_id: str = "S1") -> CandidateSite:
    return CandidateSite(station_id, node, 13.0, 80.0 + node / 100.0)


def test_shortest_distance_path_respects_one_way_edges_and_estimates_time():
    graph = _line_graph()
    path = shortest_distance_path(graph, 1, 3, average_speed_kph=36.0)
    assert path.nodes == (1, 2, 3)
    assert path.distance_m == pytest.approx(1200.0)
    assert path.travel_time_seconds == pytest.approx(120.0)
    with pytest.raises(nx.NetworkXNoPath):
        shortest_distance_path(graph, 3, 1)


def test_direct_route_reports_distance_time_energy_and_remaining_battery():
    graph = _line_graph()
    battery = BatteryModel(
        capacity_kwh=10.0,
        initial_soc_percent=80.0,
        consumption_kwh_per_km=0.2,
        reserve_soc_percent=10.0,
    )
    result = plan_route(graph, 1, 3, battery, average_speed_kph=36.0)
    assert result.feasible is True
    assert result.charging_stops == ()
    assert result.node_path == (1, 2, 3)
    assert result.distance_m == pytest.approx(1200.0)
    assert result.travel_time_seconds == pytest.approx(120.0)
    assert result.estimated_energy_kwh == pytest.approx(0.24)
    assert result.remaining_battery_kwh == pytest.approx(7.76)
    assert result.remaining_soc_percent == pytest.approx(77.6)
    assert validate_route(graph, result, battery) is True


def test_charging_station_makes_route_feasible_and_fully_charges():
    graph = _line_graph()
    battery = BatteryModel(
        capacity_kwh=1.0,
        initial_soc_percent=100.0,
        consumption_kwh_per_km=1.0,
        reserve_soc_percent=10.0,
    )
    result = plan_route(
        graph,
        1,
        3,
        battery,
        [_station()],
        average_speed_kph=36.0,
        charging_power_kw=50.0,
    )
    assert result.feasible is True
    assert [stop.station_id for stop in result.charging_stops] == ["S1"]
    stop = result.charging_stops[0]
    assert stop.arrival_soc_percent == pytest.approx(50.0)
    assert stop.charge_added_kwh == pytest.approx(0.5)
    assert stop.charging_time_seconds == pytest.approx(36.0)
    assert stop.departure_soc_percent == pytest.approx(100.0)
    assert result.remaining_battery_kwh == pytest.approx(0.3)
    assert result.charging_time_seconds == pytest.approx(36.0)
    assert result.total_time_seconds == pytest.approx(156.0)


def test_route_can_chain_multiple_charging_stops():
    graph = nx.MultiDiGraph()
    for node in range(1, 6):
        graph.add_node(node)
    for start in range(1, 5):
        graph.add_edge(start, start + 1, length=600.0, highway="residential")
    stations = [
        CandidateSite(f"S{node}", node, 13.0, 80.0 + node / 100.0)
        for node in (2, 3, 4)
    ]
    battery = BatteryModel(1.0, 100.0, 1.0, 10.0)
    result = plan_route(graph, 1, 5, battery, stations)
    assert result.feasible is True
    assert [stop.station_id for stop in result.charging_stops] == ["S2", "S3", "S4"]
    assert result.distance_m == pytest.approx(2400.0)
    assert result.remaining_battery_kwh == pytest.approx(0.4)


def test_selected_charger_at_origin_can_recharge_before_departure():
    graph = _line_graph()
    battery = BatteryModel(
        capacity_kwh=2.0,
        initial_soc_percent=20.0,
        consumption_kwh_per_km=1.0,
        reserve_soc_percent=10.0,
    )
    station = CandidateSite("START", 1, 13.0, 80.01)
    result = plan_route(graph, 1, 3, battery, [station])
    assert result.feasible is True
    assert [stop.station_id for stop in result.charging_stops] == ["START"]
    assert result.charging_stops[0].charge_added_kwh == pytest.approx(1.6)
    assert result.remaining_battery_kwh == pytest.approx(0.8)


def test_no_feasible_route_returns_explanation_without_fake_metrics():
    graph = _line_graph()
    battery = BatteryModel(1.0, 100.0, 1.0, 10.0)
    result = plan_route(graph, 1, 3, battery)
    assert result.feasible is False
    assert "No battery-feasible road route" in result.reason
    assert result.node_path == ()
    assert result.distance_m is None
    assert validate_route(graph, result, battery) is True


def test_selected_station_outside_network_returns_clear_failure():
    graph = _line_graph()
    battery = BatteryModel(10.0, 80.0, 0.2)
    result = plan_route(graph, 1, 3, battery, [_station(node=99)])
    assert result.feasible is False
    assert "outside the road network" in result.reason


def test_route_validator_rejects_inconsistent_distance():
    graph = _line_graph()
    battery = BatteryModel(10.0, 80.0, 0.2)
    result = plan_route(graph, 1, 3, battery)
    with pytest.raises(ValueError, match="distance total is inconsistent"):
        validate_route(graph, replace(result, distance_m=result.distance_m + 1.0), battery)


def test_battery_model_rejects_invalid_configuration():
    with pytest.raises(ValueError, match="capacity_kwh"):
        BatteryModel(0.0, 80.0, 0.2)
    with pytest.raises(ValueError, match="initial_soc_percent"):
        BatteryModel(10.0, 101.0, 0.2)
    with pytest.raises(ValueError, match="consumption_kwh_per_km"):
        BatteryModel(10.0, 80.0, 0.0)


def test_graph_travel_time_attribute_overrides_fallback_speed():
    graph = _line_graph()
    graph[1][2][0]["travel_time"] = 20.0
    graph[2][3][0]["travel_time"] = 30.0
    path = shortest_distance_path(graph, 1, 3, average_speed_kph=10.0)
    assert path.travel_time_seconds == pytest.approx(50.0)


def test_routing_service_uses_its_graph_and_travel_defaults():
    service = RoutingService(_line_graph(), average_speed_kph=36.0)
    result = service.plan(1, 3, BatteryModel(10.0, 80.0, 0.2))
    assert result.feasible is True
    assert result.travel_time_seconds == pytest.approx(120.0)
