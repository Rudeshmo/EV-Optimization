# Installation

## Python environment

Use Python 3.11 and install the project dependencies in a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python -m pip install -e .
```

## SUMO

Install SUMO 1.29.0 from the [official SUMO downloads](https://sumo.dlr.de/docs/Downloads.php). The standard Windows ZIP is portable; extract it and set `SUMO_HOME` to the extracted folder containing `bin`:

```powershell
$env:SUMO_HOME = "C:\Tools\sumo-1.29.0"
$env:PATH = "$env:SUMO_HOME\bin;$env:PATH"
sumo --version
```

The simulation uses `sumo`, `netconvert`, and the Python `traci`/`sumolib` packages pinned in `requirements.txt`. The EV battery and charging behavior follows SUMO's [electric vehicle model](https://sumo.dlr.de/docs/Models/Electric.html).

## Local road data

Road extracts and generated networks are excluded from Git because they can be large. Download the full Chennai GraphML network for optimization and routing, then the smaller OSM extract used by the bounded SUMO demo:

```powershell
python scripts/download_network.py
python scripts/download_osm_extract.py
```

Both commands use public OpenStreetMap/Overpass data and require no API key. The SUMO network is generated locally from `data/raw/chennai_roads.osm` on the first simulation run.
