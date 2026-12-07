# Development Status

Last updated: 2026-12-07

## Phase progress

- [x] Phase 1: Repository skeleton, environment inspection, and public GitHub push complete.
- [x] Phase 2: OSM caching/loading, graph validation/processing, synthetic demand generation, and a local Chennai road dataset are complete.
- [x] Phase 3: Candidate generation, shared placement objective/constraints, greedy, exact, and OR-Tools CP-SAT baselines implemented, tested, and run against the cached Chennai graph.
- [ ] Phase 4: QUBO and QAOA.
- [ ] Phase 5: Battery-aware routing.
- [ ] Phase 6: SUMO simulation.
- [ ] Phase 7: Streamlit dashboard.
- [ ] Phase 8: Integration, testing, documentation, and demo outputs.

Overall estimate: 38% (Phases 1–3 complete).

## Environment

- Python: 3.11.9 available.
- Git: 2.54.0 available.
- NumPy 2.1.3, pandas 2.2.2, SciPy 1.15.1 already present globally.
- A project-local `.venv` now has OSMnx 2.0.1, NetworkX 3.4.2, NumPy 2.2.3, pandas 2.2.3, pytest 8.3.5, OR-Tools 9.12.4544, and Ruff 0.11.2 installed; quantum and dashboard dependencies remain pending.
- Chennai OSM extract cached locally at `data/raw/chennai_roads.osm` (39.9 MB) and `data/networks/chennai_tamil_nadu_india_drive.graphml` (122.6 MB). Graph: 126,367 nodes, 313,079 directed edges, 252 strongly connected components.
- Generated local synthetic demand at `data/demand/synthetic_demand.csv`: 250 points, seed 42, total estimated charging demand 8,606.548 kWh. These data files are ignored by Git.
- Qiskit, Qiskit Aer, Streamlit, Folium, Plotly, sumolib, and TraCI are not installed in the project environment.
- `sumo` command is not available on PATH.
- Git remote: `https://github.com/Rudeshmo/EV-Optimization.git`; pushes use the account-connected Git credential helper.

## Known issues and limitations

- QUBO/QAOA, EV routing, SUMO simulation, and dashboard modules remain pending.
- Full dependency pins passed `python -m pip install --dry-run -r requirements-dev.txt` on Python 3.11.9; only the Phase 2 subset was installed in `.venv`.
- SUMO is a separate system installation and is currently unavailable.
- The current extract uses the OSM geocoded Chennai city bounding box (12.8519771–13.2351580 N, 80.1339233–80.3328982 E); it is a practical urban-area subset, not the full Greater Chennai metropolitan region.
- OSM data timestamp: 2026-12-05T21:22:02Z. Source: OpenStreetMap via the public Asia Overpass mirror; attribution is documented in `docs/data_sources.md`.

## Test results

- Phase 2 unit suite: 12 passed (`.venv/Scripts/python.exe -m pytest -q`).
- `compileall` passed for `src`, `scripts`, and `tests`.
- Live cached GraphML smoke check passed: 126,367 nodes, 313,079 edges; every node has valid finite geographic coordinates and every road edge has a positive finite length and `highway` tag.
- Re-generated seeded demand on the downloaded graph: 250 synthetic points, 201 unique snapped network nodes, total estimated charging demand 8,606.548 kWh.
- `git diff --check` passed. Credential-like assignment scan found no matches in tracked source/config files.
- Full unit suite: 25 passed (`.venv/Scripts/python.exe -m pytest -q`).
- Ruff: all checks passed (`.venv/Scripts/ruff.exe check app src scripts tests`).
- Full-data placement smoke run on 12 candidates and a 3-station budget: greedy, exact, and OR-Tools agreed on objective `21.780342`, weighted coverage `18.349%`, and weighted average access distance `3,404 m`.

## Commands

- Create environment: `python -m venv .venv`
- Install dependencies: `python -m pip install -r requirements-dev.txt`
- Run tests: `.venv/Scripts/python.exe -m pytest`
- Launch (after dashboard phase): `streamlit run app/main.py`

## Next action

Proceed to Phase 4: QUBO formulation and QAOA implementation.

