# Quantum-Enabled EV Charging Optimization for Chennai

A reproducible engineering prototype for synthetic EV demand, charging-station placement, battery-aware routing, QAOA and classical benchmarking, and SUMO traffic simulation in Greater Chennai.

The project is being delivered phase by phase. Results are labeled by their source; QAOA, classical optimization, and SUMO outputs are only reported when those implementations actually run.

## Status

Phases 1–8 are implemented. The Streamlit dashboard uses mapped Chennai localities and road nodes for synthetic demand, with locality filters, named map popups, and a location-first demand table. It also includes optimization, routing, SUMO results, algorithm comparisons, and reports. See [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md) for progress and limitations.

## Quick start

Python 3.11 is the target runtime. Create a virtual environment, install dependencies, download the Chennai road graph, generate synthetic demand, then launch the dashboard:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pip install -e .
python scripts/download_network.py
python scripts/download_localities.py
python scripts/download_landmarks.py
python scripts/generate_demand.py --count 250 --seed 42
streamlit run app/main.py
```

The map uses public OpenStreetMap tiles. SUMO is installed separately only when you want to run a simulation; see [installation](docs/installation.md).

The road graph covers the Chennai study area, including the selected Tambaram locality. If you already have an older cached graph, refresh it with `python scripts/download_network.py --refresh`. For the current ten selected localities, OSM returns mapped place points or larger municipal zones rather than exact neighbourhood polygons. The project uses a visibly marked 1 km study catchment around the OSM mapped point or geocoded center; broader municipal zone polygons are not presented as locality boundaries. `download_landmarks.py` reads named features from a local OSM extract when available and otherwise queries the public Asia Overpass mirror. No API key is required. Generated demand coordinates are exact road-node coordinates; charging demand and weights are synthetic estimates, never observed EV statistics.

Classical station placement uses the shared weighted-coverage and access-distance objective described in [the mathematical formulation](docs/mathematical_formulation.md). Run `python scripts/run_optimization.py --candidate-count 12 --station-budget 3` to compare greedy, exact-small-instance, and OR-Tools CP-SAT results. Sample output is in `experiments/results/chennai_classical_seed42.json`.

For an intentionally small QAOA run, use `python scripts/run_qaoa.py --candidate-count 3 --demand-count 2 --station-budget 1 --depth 1`. It exhaustively validates the QUBO first, runs Qiskit Aer measurements, compares with greedy and exact classical results, and reports when the measured QAOA samples contain no feasible solution. QAOA is capped at 18 qubits by default. The reproducible sample result is in [experiments/results/chennai_qaoa_seed42.json](experiments/results/chennai_qaoa_seed42.json); it uses synthetic demand and is not evidence of quantum advantage.

For a battery-aware Chennai route using greedily selected charging stations, run `python scripts/run_routing.py --origin-index 0 --destination-index 249`. The command plans a directed road route, checks battery reserve on every leg, estimates charging stops and remaining state of charge, and writes JSON when `--output` is supplied. Configure battery and speed inputs with the command options or see [config/routing.yaml](config/routing.yaml). A route with no feasible charging sequence is reported with a reason.

The reproducible sample is [experiments/results/chennai_route_seed42.json](experiments/results/chennai_route_seed42.json). It uses synthetic demand and estimates one charging stop on a 19.14 km route; see [the routing assumptions and limitations](docs/mathematical_formulation.md#battery-aware-routing).

## SUMO simulation

SUMO 1.29.0 is required for the simulation. Install SUMO from the [official download page](https://sumo.dlr.de/docs/Downloads.php), then follow [the local installation steps](docs/installation.md). The Python client libraries are pinned in `requirements.txt`.

Download the Chennai GraphML network for optimization/routing and a bounded raw OSM extract for SUMO:

```powershell
python scripts/download_network.py
python scripts/download_osm_extract.py
```

Run a reproducible 120-vehicle comparison using matched synthetic trips. The charging scenario sends 24 EVs through the greedily selected S0007 charging station; SUMO generates the road network from the raw OSM file on first run.

```powershell
python scripts/run_simulation.py --run-id seed42b --output experiments/results/chennai_sumo_seed42b.json
```

The committed sample report is [experiments/results/chennai_sumo_seed42b.json](experiments/results/chennai_sumo_seed42b.json). It records actual SUMO trip, waiting, detour, battery, and charging-event metrics. Demand is synthetic, and the results describe this bounded demonstration rather than observed Chennai traffic. See [the simulation notes](docs/simulation.md) and [SUMO's electric vehicle model](https://sumo.dlr.de/docs/Models/Electric.html).

## Dashboard

The dashboard opens on the Chennai overview map, with a weighted demand heat layer and selected greedy station sites. Use the sidebar to switch between demand analysis, interactive station optimization, battery-aware route planning, SUMO comparison, algorithm comparison, and experiment reports. See the [dashboard guide](docs/dashboard.md) for page details and data requirements.

## Project layout

The source follows the modular structure documented in the project brief. Application pages live in `app/`; reusable engineering modules live in `src/evopt/`; configuration and reproducible outputs are kept separate.

## Data and reproducibility

Downloaded OpenStreetMap data is cached locally. Generated EV demand is synthetic and reproducible from its configured seed. Never commit credentials or large downloaded datasets.
