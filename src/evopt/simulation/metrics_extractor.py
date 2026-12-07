"""Extract traffic and EV charging metrics from actual SUMO outputs."""

from __future__ import annotations

from pathlib import Path
import xml.etree.ElementTree as ET


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def extract_simulation_metrics(
    tripinfo_file: str | Path,
    *,
    charging_events_file: str | Path | None = None,
    simulation_duration_seconds: float,
) -> dict[str, object]:
    """Read tripinfo and aggregated charging events written by SUMO."""
    if simulation_duration_seconds <= 0:
        raise ValueError("simulation_duration_seconds must be positive.")
    root = ET.parse(tripinfo_file).getroot()
    vehicles: dict[str, dict[str, float | str]] = {}
    for item in root.findall("tripinfo"):
        vehicle_id = item.get("id")
        if vehicle_id is None:
            continue
        try:
            vehicles[vehicle_id] = {
                "vehicle_type": item.get("vType", "unknown"),
                "duration_seconds": float(item.get("duration", "0")),
                "waiting_time_seconds": float(item.get("waitingTime", "0")),
                "time_loss_seconds": float(item.get("timeLoss", "0")),
                "route_length_m": float(item.get("routeLength", "0")),
            }
        except ValueError as exc:
            raise ValueError(f"Invalid numeric value in SUMO tripinfo for {vehicle_id}.") from exc

    completed = list(vehicles.values())
    electric = [vehicle for vehicle in completed if vehicle["vehicle_type"] == "ev"]
    hours = simulation_duration_seconds / 3600.0
    charging_events: list[dict[str, float | str]] = []
    if charging_events_file is not None and Path(charging_events_file).is_file():
        event_root = ET.parse(charging_events_file).getroot()
        for event in event_root.findall(".//chargingEvent"):
            try:
                start = float(event.get("chargingBegin", "0"))
                end = float(event.get("chargingEnd", str(start)))
                charging_events.append(
                    {
                        "station_id": event.get(
                            "chargingStationId", event.get("chargingStation", "unknown")
                        ),
                        "vehicle_id": event.get("vehicle", "unknown"),
                        "energy_charged_wh": float(
                            event.get("totalEnergyChargedIntoVehicle", "0")
                        ),
                        "duration_seconds": max(0.0, end - start),
                    }
                )
            except ValueError as exc:
                raise ValueError("Invalid numeric value in SUMO charging event output.") from exc

    return {
        "completed_vehicles": len(completed),
        "throughput_vehicles_per_hour": len(completed) / hours,
        "average_travel_time_seconds": _mean(
            [float(vehicle["duration_seconds"]) for vehicle in completed]
        ),
        "average_waiting_time_seconds": _mean(
            [float(vehicle["waiting_time_seconds"]) for vehicle in completed]
        ),
        "average_time_loss_seconds": _mean(
            [float(vehicle["time_loss_seconds"]) for vehicle in completed]
        ),
        "average_route_length_m": _mean(
            [float(vehicle["route_length_m"]) for vehicle in completed]
        ),
        "completed_electric_vehicles": len(electric),
        "electric_average_travel_time_seconds": _mean(
            [float(vehicle["duration_seconds"]) for vehicle in electric]
        ),
        "electric_average_route_length_m": _mean(
            [float(vehicle["route_length_m"]) for vehicle in electric]
        ),
        "charging_event_count": len(charging_events),
        "vehicles_charged": len({str(event["vehicle_id"]) for event in charging_events}),
        "total_energy_charged_wh": sum(
            float(event["energy_charged_wh"]) for event in charging_events
        ),
        "average_charging_duration_seconds": _mean(
            [float(event["duration_seconds"]) for event in charging_events]
        ),
        "vehicle_metrics": vehicles,
        "charging_events": charging_events,
    }


def compare_simulation_metrics(
    baseline: dict[str, object],
    charging: dict[str, object],
    electric_vehicle_ids: set[str],
) -> dict[str, float | int | None]:
    """Compute paired traffic and EV detour differences (charging minus baseline)."""
    baseline_vehicles = baseline["vehicle_metrics"]
    charging_vehicles = charging["vehicle_metrics"]
    assert isinstance(baseline_vehicles, dict) and isinstance(charging_vehicles, dict)
    paired_durations = []
    detours = []
    for vehicle_id in sorted(electric_vehicle_ids & baseline_vehicles.keys() & charging_vehicles.keys()):
        before = baseline_vehicles[vehicle_id]
        after = charging_vehicles[vehicle_id]
        if isinstance(before, dict) and isinstance(after, dict):
            paired_durations.append(
                float(after["duration_seconds"]) - float(before["duration_seconds"])
            )
            detours.append(float(after["route_length_m"]) - float(before["route_length_m"]))
    return {
        "average_travel_time_delta_seconds": _subtract(
            charging.get("average_travel_time_seconds"),
            baseline.get("average_travel_time_seconds"),
        ),
        "average_waiting_time_delta_seconds": _subtract(
            charging.get("average_waiting_time_seconds"),
            baseline.get("average_waiting_time_seconds"),
        ),
        "completed_vehicles_delta": int(charging["completed_vehicles"])
        - int(baseline["completed_vehicles"]),
        "electric_average_trip_time_delta_seconds": _mean(paired_durations),
        "electric_average_detour_m": _mean(detours),
    }


def _subtract(left: object, right: object) -> float | None:
    if left is None or right is None:
        return None
    return float(left) - float(right)
