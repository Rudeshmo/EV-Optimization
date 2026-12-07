# Quantum-Enabled EV Charging Optimization for Chennai

A reproducible engineering prototype for synthetic EV demand, charging-station placement, battery-aware routing, QAOA and classical benchmarking, and SUMO traffic simulation in Greater Chennai.

The project is being delivered phase by phase. Results are labeled by their source; QAOA, classical optimization, and SUMO outputs are only reported when those implementations actually run.

## Status

Phase 1 (repository and environment setup) is in progress. See [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md).

## Quick start

Python 3.11 is the target runtime. Create a virtual environment, install `requirements.txt`, then run `streamlit run app/main.py` after the dashboard phase is complete. SUMO is installed separately from Python packages; see `docs/installation.md` once available.

## Project layout

The source follows the modular structure documented in the project brief. Application pages live in `app/`; reusable engineering modules live in `src/evopt/`; configuration and reproducible outputs are kept separate.

## Data and reproducibility

Downloaded OpenStreetMap data is cached locally. Generated EV demand is synthetic and reproducible from its configured seed. Never commit credentials or large downloaded datasets.
