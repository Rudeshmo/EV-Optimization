# Development Status

Last updated: 2026-12-07

## Phase progress

- [x] Phase 1: Repository skeleton, environment inspection, and public GitHub push complete.
- [x] Phase 2: OSM caching/loading, graph validation/processing, synthetic demand generation, and a local Chennai road dataset are complete.
- [x] Phase 3: Candidate generation, shared placement objective/constraints, greedy, exact, and OR-Tools CP-SAT baselines implemented, tested, and run against the cached Chennai graph.
- [x] Phase 4: Assignment/slack QUBO, exhaustive energy validation, Ising conversion, parameterized QAOA, and Aer measurements implemented and reviewed.
- [x] Phase 5: Directed road routing, battery reserve checks, charging-stop planning, route validation, CLI, and a cached Chennai demo are complete.
- [x] Phase 6: SUMO network conversion, matched baseline/charging scenarios, live TraCI execution, metrics, sample report, and documentation complete.
- [x] Phase 7: Seven-page Streamlit dashboard, interactive city map, demand/optimization/routing/simulation views, and experiment reports complete.
- [x] Phase 8: OSM-locality demand generation, location-first dashboard, regression testing, and documentation complete.

Overall estimate: 100% (Phases 1–8 complete).

## Environment

- Python: 3.11.9 available.
- Git: 2.54.0 available.
- NumPy 2.1.3, pandas 2.2.2, SciPy 1.15.1 already present globally.
- A project-local `.venv` now has OSMnx 2.0.1, NetworkX 3.4.2, NumPy 2.2.3, pandas 2.2.3, SciPy 1.15.2, Qiskit 1.4.2, Qiskit Aer 0.17.0, pytest 8.3.5, OR-Tools 9.12.4544, Ruff 0.11.2, sumolib 1.29.0, TraCI 1.29.0, Streamlit 1.43.2, Folium 0.19.5, streamlit-folium 0.24.0, and Plotly 6.0.0 installed.
- Chennai OSM extract cached locally at `data/raw/chennai_roads.osm` (39.9 MB), expanded road graph at `data/networks/chennai_tamil_nadu_india_drive.graphml` (143.9 MB), and local OSM locality/landmark GeoJSON in `data/processed/`. The graph has 145,691 nodes, 362,602 directed edges, and 84 strongly connected components; its bounding box includes the selected Tambaram study area. All these downloaded files are ignored by Git.
- Generated local synthetic demand at `data/demand/synthetic_demand.csv`: 250 points, seed 42, 25 samples in each of 10 selected localities, total estimated charging demand 8,358.986 kWh. 110 records have a named mapped OSM feature within 800 m; records without one retain only the verified locality label. Demand and processed data files are ignored by Git.
- SUMO 1.29.0 is installed locally under `%LOCALAPPDATA%\Programs\Eclipse\Sumo-1.29.0`; the user-level `SUMO_HOME` and `PATH` values point to the installation. The SUMO binaries are not stored in this repository, so other machines must install SUMO separately.
- Git remote: `https://github.com/Rudeshmo/EV-Optimization.git`; pushes use the account-connected Git credential helper.

## Known issues and limitations

- The SUMO comparison uses synthetic trips on a bounded Chennai subarea; it is not calibrated to observed traffic counts or citywide congestion.
- The dashboard's demand map uses synthetic inputs and public OpenStreetMap basemap tiles; the basemap needs internet access.
- OSM does not currently provide exact neighbourhood polygons for the selected areas. The app uses marked 1 km study catchments around mapped locality points or OSM-geocoded centers of municipal zones. These are study areas, not official boundaries. Road nodes are assigned to only one selected locality; exact mapped polygons take precedence if they become available.
- Full dependency pins passed `python -m pip install --dry-run -r requirements-dev.txt` on Python 3.11.9; the Phase 2 and Phase 4 dependency subsets are installed in `.venv`.
- SUMO is a separate system installation. The Python client libraries are pinned, but each machine must install SUMO and download its local OSM extract.
- QUBO encoding supports the station-count budget but not the optional installation-cost ceiling; QAOA is limited to 18 qubits by default and uses a statevector optimizer plus Aer simulation.
- Routing uses distance-shortest road legs, constant energy use per kilometre, full charges at selected stations, constant charging power, and edge travel-time attributes or a fallback average speed. It does not model traffic, elevation, weather, charger availability, or charge curves.
- The road graph uses the expanded study box (12.82–13.27 N, 80.05–80.36 E), covering the selected Chennai localities including Tambaram. It remains a bounded urban study area, not the full Greater Chennai metropolitan region.
- OSM sources: Nominatim for locality search results and the public Asia Overpass mirror/local OSM XML for roads and named mapped features. Source details and attribution are documented in `docs/data_sources.md`.

## Test results

- Phase 2 unit suite: 12 passed (`.venv/Scripts/python.exe -m pytest -q`).
- `compileall` passed for `src`, `scripts`, and `tests`.
- `git diff --check` passed. Credential-like assignment scan found no matches in tracked source/config files.
- Full unit suite: 32 passed (`.venv/Scripts/python.exe -m pytest -q`); Qiskit/Aer emitted 152 dependency deprecation warnings.
- Ruff: all checks passed (`.venv/Scripts/ruff.exe check app src scripts tests`).
- `compileall` and `git diff --check` passed after Phase 4 changes.
- Full-data placement smoke run on 12 candidates and a 3-station budget: greedy, exact, and OR-Tools agreed on objective `21.780342`, weighted coverage `18.349%`, and weighted average access distance `3,404 m`.
- QUBO exhaustive sample: all 128 states checked for a 7-variable model; the QUBO ground energy `-0.295719` matched the exact classical objective `0.295719`.
- Seeded 7-qubit QAOA sample (1024 Aer shots) returned the same feasible station and objective as greedy and exact classical solvers. Its optimized expected QUBO energy (`4.064`) remained above the ground energy (`-0.296`); demand is synthetic and the run does not show quantum advantage.
- Full suite after routing: 43 passed (`.venv/Scripts/python.exe -m pytest -q`); the 152 Qiskit/Aer dependency deprecation warnings remain.
- Routing unit tests verify directed reachability, distance/time/energy metrics, reserve enforcement, chained charging stops, origin charging, no-route explanations, the service wrapper, and result consistency.
- Cached Chennai route demo: demand `D00001` to `D00250`, greedy-selected stations `S0001`, `S0007`, `S0005`, 19.14 km, one charging stop (13.47 minutes), and 76.55% estimated remaining state of charge. Inputs are synthetic; output is in `experiments/results/chennai_route_seed42.json`.
- Ruff, `compileall`, and `git diff --check` passed after Phase 5 changes.
- `python -m pip install -e . --no-deps` succeeded with the standard isolated build; `python scripts/run_routing.py --help` imports successfully after installation.
- SUMO 1.29.0 live run on a 3,156-node/7,569-edge Chennai subnetwork: matched baseline and charging simulations each completed 120 vehicles, including 24 EVs. The charging scenario recorded 24 events and 76.03 kWh delivered. Mean all-vehicle trip time was 421.6 s baseline and 488.4 s with charging detours; paired EV time increased by 334.5 s and route length by 2,392.6 m. Demand is synthetic; full report: `experiments/results/chennai_sumo_seed42b.json`.
- Phase 6 verification: 50 tests passed, including live SUMO/TraCI smoke coverage; Ruff, `compileall`, and `git diff --check` passed. The 152 Qiskit/Aer dependency deprecation warnings remain.
- Phase 7 app smoke check: `AppTest` ran `app/main.py` and each of the seven dashboard pages without exceptions. Ruff and `compileall` passed; the local Streamlit preview rendered the full Chennai demand heatmap and selected charging sites.
- Phase 8 geography tests cover OSM boundary selection, point-catchment radius, study-box filtering, polygon precedence, unique locality assignment, actual graph-node coordinate use, same-locality landmark association, and the 800 m landmark limit.
- Phase 8 regression before native SUMO installation: 63 passed, 1 skipped because the SUMO executable was unavailable. Ruff passed; AppTest ran the main app and all seven dashboard pages without exceptions. A final demand-page smoke check showed all ten locality options.
- Regenerated seeded demand from the expanded local OSM road graph. All 250 rows have a selected locality, coordinates equal their stored road-node coordinates, and no demand estimate is presented as measured EV activity.
- Post-install full regression: 64 passed, no skips (`.venv/Scripts/python.exe -m pytest -q`) with SUMO 1.29.0 available. The 152 Qiskit/Aer deprecation warnings remain.

## Commands

- Create environment: `python -m venv .venv`
- Install dependencies: `python -m pip install -r requirements-dev.txt`
- Run tests: `.venv/Scripts/python.exe -m pytest`
- Run the SUMO sample after setting `SUMO_HOME` and downloading local data: `python scripts/run_simulation.py --run-id seed42 --output experiments/results/chennai_sumo_seed42.json`
- Launch dashboard: `streamlit run app/main.py`
- Download OSM locality features: `python scripts/download_localities.py`
- Download/cache named mapped places: `python scripts/download_landmarks.py`

## Next action

Phase 8 is complete. The repository is ready for the next project request.

