# Data Sources and Attribution

## Road network

Road data in the local demonstration cache was queried from OpenStreetMap using the Asia Overpass endpoint operated by dresel systems (`https://ovp.dresel.systems/api-as`). The query uses the OSM geocoded Chennai city extent and selected drivable `highway` classes. The OSM base timestamp returned with the extract was `2026-12-05T21:22:02Z`.

The data is © OpenStreetMap contributors and available under the Open Database License (ODbL). Attribution: **© OpenStreetMap contributors**. See [OpenStreetMap copyright and license](https://www.openstreetmap.org/copyright).

The raw `.osm` extract and derived GraphML are kept in local `data/raw/` and `data/networks/` directories and are excluded from Git due to file size. Run `python scripts/download_network.py` to recreate the cache.

## Synthetic EV demand

All generated demand records are synthetic, generated with a configured random seed, and snapped to nodes in the selected road graph. They are not observed EV registrations, charging sessions, or measured demand. The demo output is stored locally at `data/demand/synthetic_demand.csv` and excluded from Git.
