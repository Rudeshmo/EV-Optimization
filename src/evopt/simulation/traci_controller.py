"""Small TraCI stepping loop used by the headless SUMO runner."""

from __future__ import annotations

from collections.abc import Sequence


def run_traci(command: Sequence[str], *, end_time_seconds: float, label: str) -> int:
    """Launch SUMO through TraCI and advance until all trips finish or time ends."""
    import traci

    traci.start(list(command), label=label, verbose=False)
    connection = traci.getConnection(label)
    steps = 0
    try:
        while connection.simulation.getTime() < end_time_seconds:
            if connection.simulation.getMinExpectedNumber() == 0:
                break
            connection.simulationStep()
            steps += 1
    finally:
        connection.close()
    return steps
