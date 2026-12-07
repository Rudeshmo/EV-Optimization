"""Write SUMO vehicle routes, EV stops, and charging-station facilities."""

from __future__ import annotations

from pathlib import Path
import xml.etree.ElementTree as ET

from evopt.simulation.vehicle_generator import VehicleTrip


def _write_new_xml(root: ET.Element, path: str | Path) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing SUMO input: {output}")
    ET.indent(root, space="  ")
    ET.ElementTree(root).write(output, encoding="utf-8", xml_declaration=True)
    return output


def write_route_file(
    path: str | Path,
    trips: tuple[VehicleTrip, ...],
    *,
    scenario: str,
    charging_station_id: str,
    charging_stop_seconds: float,
    battery_capacity_wh: float,
    initial_battery_charge_wh: float,
    maximum_charge_rate_w: float,
) -> Path:
    """Write identical traffic demand with direct baseline or EV charger stops."""
    if scenario not in {"baseline", "charging"}:
        raise ValueError("scenario must be 'baseline' or 'charging'.")
    if charging_stop_seconds <= 0:
        raise ValueError("charging_stop_seconds must be positive.")
    root = ET.Element("routes")
    ET.SubElement(
        root,
        "vType",
        id="car",
        vClass="passenger",
        accel="2.6",
        decel="4.5",
        sigma="0.5",
        length="4.5",
        maxSpeed="16.67",
    )
    ev_type = ET.SubElement(
        root,
        "vType",
        id="ev",
        vClass="passenger",
        emissionClass="Energy/unknown",
        accel="2.6",
        decel="4.5",
        sigma="0.5",
        length="4.5",
        maxSpeed="16.67",
    )
    ev_parameters = {
        "has.battery.device": "true",
        "device.battery.capacity": str(float(battery_capacity_wh)),
        "device.battery.maximumChargeRate": str(float(maximum_charge_rate_w)),
        "maximumPower": "120000",
        "frontSurfaceArea": "2.2",
        "airDragCoefficient": "0.29",
        "constantPowerIntake": "100",
        "propulsionEfficiency": "0.9",
        "recuperationEfficiency": "0.3",
        "rollDragCoefficient": "0.01",
        "radialDragCoefficient": "0.5",
    }
    for key, value in ev_parameters.items():
        ET.SubElement(ev_type, "param", key=key, value=value)

    for trip in trips:
        edges = trip.baseline_edges
        if scenario == "charging" and trip.is_electric:
            edges = trip.charging_scenario_edges
        route_id = f"route-{trip.vehicle_id}"
        ET.SubElement(root, "route", id=route_id, edges=" ".join(edges))
        vehicle = ET.SubElement(
            root,
            "vehicle",
            id=trip.vehicle_id,
            type="ev" if trip.is_electric else "car",
            route=route_id,
            depart=f"{trip.depart_time:.2f}",
            departLane="best",
            departSpeed="max",
        )
        if trip.is_electric:
            ET.SubElement(
                vehicle,
                "param",
                key="device.battery.chargeLevel",
                value=str(float(initial_battery_charge_wh)),
            )
            if scenario == "charging":
                ET.SubElement(
                    vehicle,
                    "stop",
                    chargingStation=charging_station_id,
                    duration=f"{charging_stop_seconds:.2f}",
                )
    return _write_new_xml(root, path)


def write_charging_station_file(
    path: str | Path,
    *,
    station_id: str,
    lane_id: str,
    lane_length_m: float,
    charging_power_w: float,
    efficiency: float = 0.95,
) -> Path:
    """Write one SUMO chargingStation on the selected road lane."""
    if lane_length_m <= 0.2 or charging_power_w <= 0 or not 0 < efficiency <= 1:
        raise ValueError("Charging lane length, power, and efficiency must be positive and valid.")
    end_position = lane_length_m - 0.1
    start_position = max(0.0, end_position - min(20.0, end_position - 0.1))
    root = ET.Element("additional")
    ET.SubElement(
        root,
        "chargingStation",
        id=station_id,
        lane=lane_id,
        startPos=f"{start_position:.2f}",
        endPos=f"{end_position:.2f}",
        power=str(float(charging_power_w)),
        efficiency=f"{efficiency:.3f}",
        chargeInTransit="0",
    )
    return _write_new_xml(root, path)
