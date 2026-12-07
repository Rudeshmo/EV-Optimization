"""Deterministic SUMO scenario generation and metric extraction tests."""

import xml.etree.ElementTree as ET
from io import BytesIO
from unittest.mock import patch

import pytest

from evopt.simulation.metrics_extractor import (
    compare_simulation_metrics,
    extract_simulation_metrics,
)
from evopt.simulation.route_exporter import write_charging_station_file, write_route_file
from evopt.simulation.vehicle_generator import VehicleTrip, generate_vehicle_trips
from scripts.download_osm_extract import download_osm_extract


class _Edge:
    def __init__(self, edge_id: str):
        self._edge_id = edge_id

    def getID(self) -> str:
        return self._edge_id

    def getLength(self) -> float:
        return 100.0

    def isSpecial(self) -> bool:
        return False


class _Network:
    def __init__(self):
        self.charger = _Edge("charger")
        self.edges = [self.charger, *(_Edge(f"edge-{index}") for index in range(12))]

    def getEdge(self, edge_id: str) -> _Edge | None:
        return next((edge for edge in self.edges if edge.getID() == edge_id), None)

    def getEdges(self) -> list[_Edge]:
        return self.edges

    def getShortestPath(self, origin: _Edge, destination: _Edge, *, vClass: str):
        assert vClass == "passenger"
        if destination.getID() == "charger":
            return [origin, self.charger], 1500.0
        if origin.getID() == "charger":
            return [self.charger, destination], 1500.0
        return [origin, destination], 2000.0


@pytest.fixture
def sample_trip() -> VehicleTrip:
    return VehicleTrip(
        vehicle_id="veh-0001",
        depart_time=0.0,
        origin_edge_id="edge-a",
        destination_edge_id="edge-b",
        is_electric=True,
        baseline_edges=("edge-a", "edge-b"),
        charging_scenario_edges=("edge-a", "charger", "edge-b"),
        baseline_distance_m=2000.0,
        charging_scenario_distance_m=3000.0,
    )


def test_vehicle_generator_builds_matched_ev_detours_through_charger():
    trips = generate_vehicle_trips(
        _Network(),
        "charger",
        vehicle_count=10,
        electric_vehicle_count=4,
        simulation_duration_seconds=900.0,
        seed=8,
    )
    electric = [trip for trip in trips if trip.is_electric]
    assert len(trips) == 10
    assert len(electric) == 4
    assert all("charger" not in trip.baseline_edges for trip in electric)
    assert all("charger" in trip.charging_scenario_edges for trip in electric)
    assert all(not trip.is_electric or trip.charging_scenario_distance_m > trip.baseline_distance_m for trip in trips)
    assert sorted(trip.depart_time for trip in trips) == [trip.depart_time for trip in trips]


def test_route_exporter_adds_charging_stop_only_to_charging_scenario(tmp_path, sample_trip):
    baseline_path = write_route_file(
        tmp_path / "baseline.rou.xml",
        (sample_trip,),
        scenario="baseline",
        charging_station_id="CS1",
        charging_stop_seconds=120,
        battery_capacity_wh=35000,
        initial_battery_charge_wh=10000,
        maximum_charge_rate_w=100000,
    )
    charging_path = write_route_file(
        tmp_path / "charging.rou.xml",
        (sample_trip,),
        scenario="charging",
        charging_station_id="CS1",
        charging_stop_seconds=120,
        battery_capacity_wh=35000,
        initial_battery_charge_wh=10000,
        maximum_charge_rate_w=100000,
    )
    baseline = ET.parse(baseline_path).getroot()
    charging = ET.parse(charging_path).getroot()
    assert baseline.find("vehicle/stop") is None
    assert charging.find("vehicle/stop").get("chargingStation") == "CS1"
    assert charging.find("route").get("edges") == "edge-a charger edge-b"
    assert charging.find("vType[@id='ev']/param[@key='has.battery.device']").get("value") == "true"


def test_charging_station_writer_places_facility_on_lane(tmp_path):
    path = write_charging_station_file(
        tmp_path / "station.add.xml",
        station_id="CS1",
        lane_id="edge-1_0",
        lane_length_m=90.0,
        charging_power_w=100000.0,
    )
    station = ET.parse(path).getroot().find("chargingStation")
    assert station.get("lane") == "edge-1_0"
    assert float(station.get("endPos")) > float(station.get("startPos"))
    assert station.get("power") == "100000.0"


def test_metrics_extractor_reports_actual_trip_and_charging_values(tmp_path):
    tripinfo = tmp_path / "tripinfo.xml"
    tripinfo.write_text(
        '<tripinfos><tripinfo id="ev1" vType="ev" duration="40" waitingTime="3" '
        'timeLoss="8" routeLength="1200"/><tripinfo id="car1" vType="car" '
        'duration="20" waitingTime="1" timeLoss="4" routeLength="700"/></tripinfos>',
        encoding="utf-8",
    )
    events = tmp_path / "charging-events.xml"
    events.write_text(
        '<chargingstations-export><chargingEvent chargingStationId="CS1" vehicle="ev1" '
        'totalEnergyChargedIntoVehicle="1500" chargingBegin="5" chargingEnd="65"/>'
        '</chargingstations-export>',
        encoding="utf-8",
    )
    metrics = extract_simulation_metrics(
        tripinfo,
        charging_events_file=events,
        simulation_duration_seconds=3600.0,
    )
    assert metrics["completed_vehicles"] == 2
    assert metrics["average_travel_time_seconds"] == pytest.approx(30.0)
    assert metrics["average_waiting_time_seconds"] == pytest.approx(2.0)
    assert metrics["completed_electric_vehicles"] == 1
    assert metrics["charging_event_count"] == 1
    assert metrics["charging_events"][0]["station_id"] == "CS1"
    assert metrics["total_energy_charged_wh"] == pytest.approx(1500.0)
    assert metrics["average_charging_duration_seconds"] == pytest.approx(60.0)


def test_comparison_calculates_paired_ev_detour_and_delay():
    baseline = {
        "completed_vehicles": 2,
        "average_travel_time_seconds": 30.0,
        "average_waiting_time_seconds": 2.0,
        "vehicle_metrics": {
            "ev1": {"duration_seconds": 40.0, "route_length_m": 1200.0},
            "car1": {"duration_seconds": 20.0, "route_length_m": 700.0},
        },
    }
    charging = {
        "completed_vehicles": 1,
        "average_travel_time_seconds": 45.0,
        "average_waiting_time_seconds": 5.0,
        "vehicle_metrics": {
            "ev1": {"duration_seconds": 60.0, "route_length_m": 1700.0},
        },
    }
    delta = compare_simulation_metrics(baseline, charging, {"ev1"})
    assert delta["average_travel_time_delta_seconds"] == pytest.approx(15.0)
    assert delta["average_waiting_time_delta_seconds"] == pytest.approx(3.0)
    assert delta["completed_vehicles_delta"] == -1
    assert delta["electric_average_detour_m"] == pytest.approx(500.0)


def test_osm_extract_download_uses_requested_bounding_box_and_refuses_overwrite(tmp_path):
    output = tmp_path / "roads.osm"
    response = BytesIO(b"<?xml version='1.0'?><osm version='0.6'><node id='1'/></osm>")
    with patch("scripts.download_osm_extract.urlopen", return_value=response) as mocked:
        assert download_osm_extract(output, (80.0, 12.0, 80.2, 12.3)) == output
    request = mocked.call_args.args[0]
    assert request.full_url == "https://ovp.dresel.systems/api-as/interpreter"
    assert output.read_text(encoding="utf-8").startswith("<?xml")
    with pytest.raises(FileExistsError):
        download_osm_extract(output, (80.0, 12.0, 80.2, 12.3))
