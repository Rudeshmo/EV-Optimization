"""SUMO installation discovery and OSM-to-SUMO network conversion."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
from collections.abc import Sequence


def resolve_sumo_home(sumo_home: str | Path | None = None) -> Path:
    """Locate a SUMO installation from an explicit path, environment, or PATH."""
    candidates: list[Path] = []
    if sumo_home is not None:
        candidates.append(Path(sumo_home))
    if os.environ.get("SUMO_HOME"):
        candidates.append(Path(os.environ["SUMO_HOME"]))
    binary = shutil.which("sumo") or shutil.which("sumo.exe")
    if binary:
        binary_path = Path(binary).resolve()
        candidates.append(binary_path.parent.parent if binary_path.parent.name.lower() == "bin" else binary_path.parent)
    for candidate in candidates:
        resolved = candidate.expanduser().resolve()
        if (resolved / "bin" / ("sumo.exe" if os.name == "nt" else "sumo")).is_file():
            return resolved
    raise FileNotFoundError(
        "SUMO was not found. Install SUMO 1.29 or set SUMO_HOME to its installation directory."
    )


def sumo_binary(sumo_home: str | Path | None = None, name: str = "sumo") -> Path:
    """Return a SUMO executable path under the resolved installation."""
    home = resolve_sumo_home(sumo_home)
    executable = home / "bin" / f"{name}.exe" if os.name == "nt" else home / "bin" / name
    if not executable.is_file():
        raise FileNotFoundError(f"SUMO executable is missing: {executable}")
    return executable


def convert_osm_network(
    osm_path: str | Path,
    output_path: str | Path,
    boundary: Sequence[float],
    *,
    sumo_home: str | Path | None = None,
) -> Path:
    """Use SUMO netconvert to create a compact drivable network from OSM XML."""
    osm = Path(osm_path).resolve()
    output = Path(output_path).resolve()
    if not osm.is_file():
        raise FileNotFoundError(
            f"Raw OSM input not found: {osm}. Run scripts/download_osm_extract.py first."
        )
    if len(boundary) != 4:
        raise ValueError("boundary must be (west, south, east, north).")
    west, south, east, north = (float(value) for value in boundary)
    if not west < east or not south < north:
        raise ValueError("boundary must have increasing longitude and latitude bounds.")
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing SUMO network: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    netconvert = sumo_binary(sumo_home, "netconvert")
    command = [
        str(netconvert),
        "--osm-files",
        str(osm),
        "--keep-edges.in-geo-boundary",
        f"{west},{south},{east},{north}",
        "--tls.guess-signals",
        "--remove-edges.isolated",
        "--output-file",
        str(output),
    ]
    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    if completed.returncode != 0 or not output.is_file():
        details = (completed.stderr or completed.stdout)[-4000:]
        raise RuntimeError(f"netconvert failed with exit code {completed.returncode}:\n{details}")
    return output
