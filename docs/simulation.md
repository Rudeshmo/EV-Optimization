# SUMO simulation

## Reproduce the demo

After installing SUMO and downloading the local road data as described in [installation](installation.md), run:

```powershell
python scripts/run_simulation.py --run-id seed42b --output experiments/results/chennai_sumo_seed42b.json
```

The run converts a bounded OSM extract around the selected S0007 candidate into a SUMO road network, generates 120 deterministic synthetic trips, and executes two headless SUMO simulations through TraCI. Both scenarios use the same departure times and origin/destination pairs. The charging scenario routes 24 EVs through the charger; the baseline uses direct routes. SUMO writes trip, battery, summary, and charging-event XML under `simulation/sumo/outputs/`. The CLI prints aggregate metrics, while the JSON result also stores per-vehicle records.

## Recorded sample

The committed report `experiments/results/chennai_sumo_seed42b.json` was produced with SUMO 1.29.0, seed 42, a one-hour simulation, a 30-minute departure window, a 35 kWh battery, 10 kWh initial charge, and a 100 kW charger. The generated network has 3,156 nodes and 7,569 directed edges.

| Metric | Direct baseline | Charging scenario |
| --- | ---: | ---: |
| Completed vehicles | 120 | 120 |
| Mean trip time, all vehicles | 421.6 s | 488.4 s |
| Mean waiting time, all vehicles | 10.8 s | 14.6 s |
| Mean EV trip time | 493.0 s | 827.4 s |
| EVs charged | 0 | 24 |
| Energy delivered | 0 kWh | 76.0 kWh |

For the same EVs, the charger route adds an average 2.39 km and 334.5 seconds compared with their direct baseline routes. This captures the tradeoff for this particular station and these generated trips; it is not evidence that the placement improves traffic flow. All simulated demand is synthetic, the network is a small Chennai subarea, and trip generation is not calibrated to observed counts.

The sample report is generated from SUMO's XML outputs. Raw OSM, GraphML, converted networks, route inputs, and bulky simulator outputs are local-only and are ignored by Git. The CSV/JSON summaries and configuration are kept in the repository for review and repeatable comparison.
