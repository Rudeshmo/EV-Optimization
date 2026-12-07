# Quantum-Enabled EV Charging Optimization for Chennai

A reproducible engineering prototype for synthetic EV demand, charging-station placement, battery-aware routing, QAOA and classical benchmarking, and SUMO traffic simulation in Greater Chennai.

The project is being delivered phase by phase. Results are labeled by their source; QAOA, classical optimization, and SUMO outputs are only reported when those implementations actually run.

## Status

Phase 4 (QUBO formulation and simulated QAOA) is implemented. See [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md) for progress and limitations.

## Quick start

Python 3.11 is the target runtime. Create a virtual environment, install `requirements.txt`, and install the project with `python -m pip install -e .`; then run `streamlit run app/main.py` after the dashboard phase is complete. SUMO is installed separately from Python packages; see `docs/installation.md` once available.

To acquire the configured Chennai road graph, run `python scripts/download_network.py`. The graph is cached under `data/networks/`; use `--offline` to load only a prior cache. The downloader uses a public Asia Overpass mirror and identifies itself with a User-Agent; no key is required. Synthetic demand can be generated with `python scripts/generate_demand.py --count 250 --seed 42` after a graph has been cached. Synthetic records are explicitly flagged as synthetic.

Classical station placement uses the shared weighted-coverage and access-distance objective described in [the mathematical formulation](docs/mathematical_formulation.md). Run `python scripts/run_optimization.py --candidate-count 12 --station-budget 3` to compare greedy, exact-small-instance, and OR-Tools CP-SAT results. Sample output is in `experiments/results/chennai_classical_seed42.json`.

For an intentionally small QAOA run, use `python scripts/run_qaoa.py --candidate-count 3 --demand-count 2 --station-budget 1 --depth 1`. It exhaustively validates the QUBO first, runs Qiskit Aer measurements, compares with greedy and exact classical results, and reports when the measured QAOA samples contain no feasible solution. QAOA is capped at 18 qubits by default. The reproducible sample result is in [experiments/results/chennai_qaoa_seed42.json](experiments/results/chennai_qaoa_seed42.json); it uses synthetic demand and is not evidence of quantum advantage.

## Project layout

The source follows the modular structure documented in the project brief. Application pages live in `app/`; reusable engineering modules live in `src/evopt/`; configuration and reproducible outputs are kept separate.

## Data and reproducibility

Downloaded OpenStreetMap data is cached locally. Generated EV demand is synthetic and reproducible from its configured seed. Never commit credentials or large downloaded datasets.
