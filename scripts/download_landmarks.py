"""Cache named mapped places from OpenStreetMap for honest nearby labels."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import tempfile
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

from evopt.demand.geography import CHENNAI_STUDY_BOUNDS


def build_landmark_query(bounds: tuple[float, float, float, float]) -> str:
    """Build a bounded Overpass query for named point-of-interest features."""
    west, south, east, north = bounds
    bbox = f"{south},{west},{north},{east}"
    selectors = (
        '["name"]["amenity"]',
        '["name"]["tourism"]',
        '["name"]["historic"]',
        '["name"]["leisure"]',
        '["name"]["railway"~"^(station|halt|tram_stop|subway_entrance)$"]',
        '["name"]["public_transport"~"^(station|stop_area|platform|stop_position)$"]',
        '["name"]["highway"="motorway_junction"]',
        '["name"]["place"~"^(neighbourhood|suburb|locality|quarter)$"]',
        '["name"]["shop"~"^(mall|department_store|supermarket)$"]',
        '["name"]["aeroway"="terminal"]',
    )
    clauses = "".join(f"  nwr{selector}({bbox});\n" for selector in selectors)
    return f"[out:json][timeout:180];\n(\n{clauses});\nout center tags;"


def landmarks_from_osm_xml(
    osm_path: str | Path,
    bounds: tuple[float, float, float, float],
) -> list[dict[str, object]]:
    """Extract named landmark nodes from an existing raw OSM XML cache."""
    west, south, east, north = bounds
    features: list[dict[str, object]] = []
    for _, element in ET.iterparse(osm_path, events=("end",)):
        if element.tag != "node":
            if element.tag in {"way", "relation"}:
                element.clear()
            continue
        try:
            latitude = float(element.attrib["lat"])
            longitude = float(element.attrib["lon"])
        except (KeyError, TypeError, ValueError):
            element.clear()
            continue
        if not (west <= longitude <= east and south <= latitude <= north):
            element.clear()
            continue
        tags = {tag.attrib.get("k"): tag.attrib.get("v") for tag in element.findall("tag")}
        name = str(tags.get("name", "")).strip()
        if not name:
            element.clear()
            continue
        landmark_tagged = any(
            tags.get(key)
            for key in (
                "amenity",
                "tourism",
                "historic",
                "leisure",
                "railway",
                "public_transport",
                "place",
                "shop",
                "aeroway",
            )
        ) or tags.get("highway") in {"bus_stop", "motorway_junction"}
        if landmark_tagged:
            feature = _feature(
                {
                    "type": "node",
                    "id": element.attrib.get("id", ""),
                    "lat": latitude,
                    "lon": longitude,
                    "tags": tags,
                }
            )
            if feature is not None:
                features.append(feature)
        element.clear()
    return features


def _feature(element: dict[str, object]) -> dict[str, object] | None:
    tags = element.get("tags") or {}
    name = str(tags.get("name", "")).strip() if isinstance(tags, dict) else ""
    if not name:
        return None
    coordinates = element if element.get("type") == "node" else element.get("center")
    if not isinstance(coordinates, dict) or "lat" not in coordinates or "lon" not in coordinates:
        return None
    osm_type = str(element.get("type", ""))
    osm_id = str(element.get("id", ""))
    properties: dict[str, object] = {
        "name": name,
        "osm_type": osm_type,
        "osm_id": osm_id,
        "source_url": f"https://www.openstreetmap.org/{osm_type}/{osm_id}",
    }
    for key, value in tags.items():
        if key != "name" and isinstance(value, (str, int, float, bool)):
            properties[key] = value
    return {
        "type": "Feature",
        "geometry": {
            "type": "Point",
            "coordinates": [float(coordinates["lon"]), float(coordinates["lat"])],
        },
        "properties": properties,
    }


def download_landmarks(
    output: str | Path,
    *,
    bounds: tuple[float, float, float, float] = CHENNAI_STUDY_BOUNDS,
    overpass_url: str = "https://ovp.dresel.systems/api-as",
    user_agent: str = "EVOptimizationDemo/0.1 (mapped Chennai landmarks)",
    timeout_seconds: float = 240.0,
    osm_extract: str | Path | None = Path("data/raw/chennai_roads.osm"),
    overwrite: bool = False,
) -> Path:
    """Fetch and cache named OSM places as point GeoJSON features."""
    destination = Path(output)
    if destination.exists() and not overwrite:
        raise FileExistsError(f"Refusing to overwrite OSM landmark cache: {destination}")
    if osm_extract is not None and Path(osm_extract).is_file():
        features = landmarks_from_osm_xml(osm_extract, bounds)
        if not features:
            raise ValueError(f"No named landmark nodes were found in OSM extract {osm_extract}.")
    else:
        request = Request(
            f"{overpass_url.rstrip('/')}/interpreter",
            data=urlencode({"data": build_landmark_query(bounds)}).encode("utf-8"),
            headers={"User-Agent": user_agent, "Content-Type": "application/x-www-form-urlencoded"},
        )
        with urlopen(request, timeout=timeout_seconds) as response:
            payload = json.load(response)
        elements = payload.get("elements", [])
        features = [feature for element in elements if (feature := _feature(element)) is not None]
    features.sort(key=lambda item: (item["properties"]["osm_type"], item["properties"]["osm_id"]))
    collection = {"type": "FeatureCollection", "features": features}
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", suffix=".tmp", dir=destination.parent, delete=False
    ) as handle:
        temporary = Path(handle.name)
        json.dump(collection, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    temporary.replace(destination)
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/processed/chennai_landmarks.geojson"))
    parser.add_argument("--bbox", type=float, nargs=4, default=CHENNAI_STUDY_BOUNDS, metavar=("WEST", "SOUTH", "EAST", "NORTH"))
    parser.add_argument("--overpass-url", default="https://ovp.dresel.systems/api-as")
    parser.add_argument("--user-agent", default="EVOptimizationDemo/0.1 (mapped Chennai landmarks)")
    parser.add_argument("--timeout", type=float, default=240.0)
    parser.add_argument("--osm-extract", type=Path, default=Path("data/raw/chennai_roads.osm"))
    parser.add_argument("--online", action="store_true", help="Query Overpass even when a local OSM XML extract exists.")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    path = download_landmarks(
        args.output,
        bounds=tuple(args.bbox),
        overpass_url=args.overpass_url,
        user_agent=args.user_agent,
        timeout_seconds=args.timeout,
        osm_extract=None if args.online else args.osm_extract,
        overwrite=args.overwrite,
    )
    with path.open(encoding="utf-8") as handle:
        count = len(json.load(handle)["features"])
    print(f"Saved {count:,} mapped OSM place features to {path}")


if __name__ == "__main__":
    main()
