"""Execute one SUMO scenario with TraCI and collect standard XML outputs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from evopt.simulation.network_converter import resolve_sumo_home, sumo_binary
from evopt.simulation.traci_controller import run_traci


@dataclass(frozen=True, slots=True)
class SimulationArtifacts:
    """Output files produced by one actual SUMO run."""

    tripinfo_file: Path
    summary_file: Path
    battery_file: Path
    charging_events_file: Path | None
    steps: int


def run_sumo_scenario(
    *,
    scenario_name: str,
    network_file: str | Path,
    route_file: str | Path,
    output_directory: str | Path,
    sumo_home: str | Path | None = None,
    additional_file: str | Path | None = None,
    seed: int = 42,
    end_time_seconds: float = 3600.0,
    step_length_seconds: float = 1.0,
) -> SimulationArtifacts:
    """Run headless SUMO with trip, summary, battery, and charger event outputs."""
    home = resolve_sumo_home(sumo_home)
    network = Path(network_file).resolve()
    routes = Path(route_file).resolve()
    if not network.is_file() or not routes.is_file():
        raise FileNotFoundError("SUMO network or route input file does not exist.")
    additional = Path(additional_file).resolve() if additional_file is not None else None
    if additional is not None and not additional.is_file():
        raise FileNotFoundError(f"SUMO additional file does not exist: {additional}")
    output = Path(output_directory).resolve()
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite SUMO output directory: {output}")
    output.mkdir(parents=True, exist_ok=False)
    tripinfo = output / "tripinfo.xml"
    summary = output / "summary.xml"
    battery = output / "battery.xml"
    charging_events = output / "charging-events.xml" if additional is not None else None
    command = [
        str(sumo_binary(home)),
        "--net-file",
        str(network),
        "--route-files",
        str(routes),
        "--seed",
        str(seed),
        "--begin",
        "0",
        "--end",
        str(end_time_seconds),
        "--step-length",
        str(step_length_seconds),
        "--time-to-teleport",
        "300",
        "--no-step-log",
        "true",
        "--duration-log.disable",
        "true",
        "--tripinfo-output",
        str(tripinfo),
        "--summary-output",
        str(summary),
        "--battery-output",
        str(battery),
    ]
    if additional is not None:
        command.extend(
            [
                "--additional-files",
                str(additional),
                "--chargingstations-output",
                str(charging_events),
                "--chargingstations-output.aggregated",
                "true",
                "--chargingstations-output.aggregated.write-unfinished",
                "true",
            ]
        )
    steps = run_traci(
        command,
        end_time_seconds=end_time_seconds,
        label=f"{scenario_name}-{seed}",
    )
    return SimulationArtifacts(
        tripinfo_file=tripinfo,
        summary_file=summary,
        battery_file=battery,
        charging_events_file=charging_events,
        steps=steps,
    )
