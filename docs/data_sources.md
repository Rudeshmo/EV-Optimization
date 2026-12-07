# Data Sources and Attribution

## Road network

The road graph was refreshed from OpenStreetMap using the Asia Overpass endpoint operated by dresel systems (`https://ovp.dresel.systems/api-as`). The default query covers the bounded study box (west 80.05, south 12.82, east 80.36, north 13.27), including Tambaram and the other selected localities; it is not the full metropolitan region. The separate local raw OSM XML extract has base timestamp `2026-12-05T21:22:02Z` and is also used to identify named mapped places when available.

The data is © OpenStreetMap contributors and available under the Open Database License (ODbL). Attribution: **© OpenStreetMap contributors**. See [OpenStreetMap copyright and license](https://www.openstreetmap.org/copyright).

The raw `.osm` extract and derived GraphML are kept in local `data/raw/` and `data/networks/` directories and are excluded from Git due to file size. Run `python scripts/download_network.py` to create a missing cache. Use `python scripts/download_network.py --refresh` to replace an older cached graph with the expanded study region.

## Synthetic EV demand

All charging-demand values and weights are synthetic estimates generated with a configured random seed. They are not observed EV registrations, charging sessions, forecasts, or measured demand. The generator selects existing road nodes inside selected locality geometries and writes their exact graph coordinates and node IDs.

## Localities and mapped places

Locality features are retrieved from OpenStreetMap through Nominatim and cached in `data/processed/chennai_localities.geojson`. For the current ten selected places, OSM returns mapped place points or larger municipal zone polygons, not exact neighbourhood boundaries. The generator therefore uses a 1 km geodesic study catchment around the OSM place point or the geocoded center of a named municipal zone. These catchments are marked approximate and are not administrative or surveyed boundaries; the wider zone polygons are not used to assign neighbourhood demand. The road graph is bounded to the Chennai study region, including Tambaram.

Nearest-place labels come from named OSM features. A feature is included only when its mapped point lies in the selected locality geometry and is within 800 m of the demand road node. If no such mapped feature exists, the UI displays the verified locality without a nearby-place suffix. Internal OSM feature IDs and road-node IDs remain available in technical details.

The locality geocoding cache comes from the public Nominatim service. Named mapped places come from the local OSM XML cache when available, or from the public Asia Overpass mirror. Raw OSM files, locality GeoJSON, landmarks, graph data, and synthetic demand are local and excluded from Git. Attribution: **© OpenStreetMap contributors**, available under the Open Database License (ODbL). See [OpenStreetMap copyright and license](https://www.openstreetmap.org/copyright).
