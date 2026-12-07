"""Cache mapped Chennai locality boundaries from OpenStreetMap Nominatim."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import tempfile
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from pyproj import Geod
from shapely.geometry import Polygon, mapping, shape

from evopt.demand.geography import (
    DEFAULT_CHENNAI_LOCALITIES,
    select_nominatim_locality,
)


def _write_collection(path: Path, features: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    collection = {"type": "FeatureCollection", "features": features}
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", suffix=".tmp", dir=path.parent, delete=False
    ) as handle:
        temporary = Path(handle.name)
        json.dump(collection, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    temporary.replace(path)


def _point_catchment(geometry_data: dict[str, object], radius_m: float) -> dict[str, object]:
    """Build a metric radius study zone around an OSM-mapped place point."""
    if radius_m <= 0:
        raise ValueError("point_catchment_radius_m must be positive.")
    point = shape(geometry_data)
    if point.geom_type != "Point":
        raise ValueError("Only OSM place points can be converted to point catchments.")
    geodesic = Geod(ellps="WGS84")
    coordinates = [
        geodesic.fwd(point.x, point.y, azimuth, radius_m)[:2]
        for azimuth in range(0, 360, 5)
    ]
    coordinates.append(coordinates[0])
    return mapping(Polygon(coordinates))


def download_localities(
    output: str | Path,
    localities: tuple[str, ...] = DEFAULT_CHENNAI_LOCALITIES,
    *,
    user_agent: str = "EVOptimizationDemo/0.1 (Chennai locality boundaries)",
    pause_seconds: float = 1.1,
    point_catchment_radius_m: float = 1000.0,
    timeout_seconds: float = 60.0,
    overwrite: bool = False,
) -> Path:
    """Download one Nominatim polygon per selected Chennai locality."""
    destination = Path(output)
    if destination.exists() and not overwrite:
        raise FileExistsError(f"Refusing to overwrite OSM locality cache: {destination}")
    if pause_seconds < 1.0:
        raise ValueError("Nominatim requests must be at least one second apart.")
    features: list[dict[str, object]] = []
    for index, locality in enumerate(localities):
        if index:
            time.sleep(pause_seconds)
        query = urlencode(
            {
                "q": f"{locality}, Chennai, Tamil Nadu, India",
                "format": "jsonv2",
                "polygon_geojson": 1,
                "addressdetails": 1,
                "limit": 5,
            }
        )
        request = Request(
            f"https://nominatim.openstreetmap.org/search?{query}",
            headers={"User-Agent": user_agent, "Accept": "application/json"},
        )
        with urlopen(request, timeout=timeout_seconds) as response:
            results = json.load(response)
        result = select_nominatim_locality(results, locality=locality)
        geometry_data = result["geojson"]
        name = str(result.get("name", ""))
        administrative_zone = (
            geometry_data.get("type") in {"Polygon", "MultiPolygon"}
            and result.get("type") == "administrative"
            and bool(re.match(r"zone\s+\d+", name, flags=re.IGNORECASE))
        )
        if administrative_zone:
            locality_center = {
                "type": "Point",
                "coordinates": [float(result["lon"]), float(result["lat"])],
            }
            geometry_data = _point_catchment(locality_center, point_catchment_radius_m)
            boundary_kind = "osm_point_catchment"
            boundary_note = (
                f"Approximate {point_catchment_radius_m:g} m study catchment around the "
                f"OSM-geocoded center of {name}; its wider municipal zone is not used "
                "as a neighbourhood boundary."
            )
        elif geometry_data.get("type") == "Point":
            locality_center = geometry_data
            geometry_data = _point_catchment(locality_center, point_catchment_radius_m)
            boundary_kind = "osm_point_catchment"
            boundary_note = (
                f"Approximate {point_catchment_radius_m:g} m study catchment around an "
                "OSM-mapped locality point; not an administrative boundary."
            )
        else:
            boundary_kind = "osm_polygon"
            boundary_note = "Mapped OSM locality polygon."
        geometry = shape(geometry_data)
        label_point = geometry.representative_point()
        osm_type = str(result.get("osm_type", ""))
        osm_id = str(result.get("osm_id", ""))
        feature = {
            "type": "Feature",
            "geometry": geometry_data,
            "properties": {
                "locality": locality,
                "display_name": str(result.get("display_name", "")),
                "osm_name": name,
                "osm_type": osm_type,
                "osm_id": osm_id,
                "source_url": f"https://www.openstreetmap.org/{osm_type}/{osm_id}",
                "boundary_kind": boundary_kind,
                "boundary_note": boundary_note,
                "point_catchment_radius_m": (
                    point_catchment_radius_m if boundary_kind == "osm_point_catchment" else None
                ),
                "label_latitude": float(label_point.y),
                "label_longitude": float(label_point.x),
            },
        }
        features.append(feature)
        _write_collection(destination, features)
        print(f"Cached {locality}: OSM {osm_type}/{osm_id}")
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/processed/chennai_localities.geojson"))
    parser.add_argument(
        "--localities",
        nargs="+",
        default=DEFAULT_CHENNAI_LOCALITIES,
        choices=DEFAULT_CHENNAI_LOCALITIES,
    )
    parser.add_argument("--user-agent", default="EVOptimizationDemo/0.1 (Chennai locality boundaries)")
    parser.add_argument("--pause-seconds", type=float, default=1.1)
    parser.add_argument("--point-catchment-radius-m", type=float, default=1000.0)
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    path = download_localities(
        args.output,
        tuple(args.localities),
        user_agent=args.user_agent,
        pause_seconds=args.pause_seconds,
        point_catchment_radius_m=args.point_catchment_radius_m,
        timeout_seconds=args.timeout,
        overwrite=args.overwrite,
    )
    print(f"Saved {len(args.localities)} OSM locality boundaries to {path}")


if __name__ == "__main__":
    main()
