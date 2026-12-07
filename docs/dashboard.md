# Dashboard guide

## Start the app

Install the Python packages, download the local road graph, and generate the seeded demand file:

```powershell
python -m pip install -r requirements-dev.txt
python -m pip install -e .
python scripts/download_network.py
python scripts/download_localities.py
python scripts/download_landmarks.py
python scripts/generate_demand.py --count 250 --seed 42
streamlit run app/main.py
```

If you downloaded the graph before Tambaram was added to the study region, run `python scripts/download_network.py --refresh` before generating demand.

Streamlit opens the app in a browser. The city overview map is the first page. If the OSM data is not available, the app shows the commands to prepare it. The map background uses OpenStreetMap tiles and needs an internet connection.

## Pages

1. **City overview** — weighted synthetic-demand heat layer, candidate markers, greedy-selected stations, and a concise SUMO sample summary.
2. **Demand analysis** — filter by locality and estimated demand, inspect locality outlines/labels, demand heat and point popups, distribution, and location-first records. Internal demand and network IDs are under **Technical details**.
3. **Station optimization** — set the candidate count, station budget, and coverage radius; compare greedy, exact, and OR-Tools CP-SAT results on a map.
4. **EV route planner** — choose demand points and battery assumptions; inspect a battery-feasible road path, charging stops, and estimated arrival state of charge.
5. **Traffic simulation** — review the saved SUMO baseline/charging metrics and the station's bounded simulation area.
6. **Algorithm comparison** — inspect saved classical and QAOA runs. The page shows each run's configuration and keeps differently configured objectives separate.
7. **Experiment reports** — view parameters and download JSON files under `experiments/results/`.

## Data notes

Demand and trips are synthetic. Demand points use exact coordinates of road nodes inside the selected OSM locality geometry or a marked catchment around an OSM place point. Mapped nearby place names are attached only within the same locality area and within 800 m; otherwise only the locality is shown. Demand level is a quartile label for this synthetic sample, and demand weight is displayed as a percentage of the configured synthetic estimate upper bound. Station candidates are generated from road nodes using a fixed seed. The overview uses the 12-candidate, three-station greedy configuration saved in the experiment output. Changing solver controls on the optimization page reruns the placement calculation and changes the map selection.

The base map shows OSM cartography. Station and demand locations come from the project's local GraphML network and generated demand file. The map does not display private or API-key-backed layers.
