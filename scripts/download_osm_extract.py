"""Download a bounded raw OSM XML extract for SUMO netconvert."""

from __future__ import annotations

import argparse
from contextlib import closing
from pathlib import Path
import shutil
import tempfile
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET


def download_osm_extract(
    output_path: str | Path,
    boundary: tuple[float, float, float, float],
    *,
    overpass_url: str = "https://ovp.dresel.systems/api-as",
    user_agent: str = "EVOptimizationDemo/0.1 (research prototype)",
    timeout_seconds: float = 240.0,
) -> Path:
    """Fetch highway ways and their nodes from a public Overpass endpoint."""
    if len(boundary) != 4:
        raise ValueError("boundary must be (west, south, east, north).")
    west, south, east, north = (float(value) for value in boundary)
    if not west < east or not south < north:
        raise ValueError("boundary must have increasing longitude and latitude bounds.")
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be positive.")

    output = Path(output_path)
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite OSM extract: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    query = (
        "[out:xml][timeout:180];"
        f'way["highway"]({south},{west},{north},{east});'
        "(._;>;);out body;"
    )
    endpoint = f"{overpass_url.rstrip('/')}/interpreter"
    request = Request(
        endpoint,
        data=urlencode({"data": query}).encode("utf-8"),
        headers={"User-Agent": user_agent, "Content-Type": "application/x-www-form-urlencoded"},
    )
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", prefix=f".{output.name}.", suffix=".partial", dir=output.parent, delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
            with closing(urlopen(request, timeout=timeout_seconds)) as response:
                shutil.copyfileobj(response, temporary)
        root_found = False
        for event, element in ET.iterparse(temporary_path, events=("start", "end")):
            if event == "start" and not root_found:
                if element.tag != "osm":
                    raise ValueError("Overpass response is not an OSM XML document.")
                root_found = True
            elif event == "end":
                if element.tag == "remark" and (element.text or "").strip():
                    raise RuntimeError(f"Overpass rejected the query: {element.text.strip()}")
                element.clear()
        if not root_found:
            raise ValueError("Overpass returned an empty OSM document.")
        if output.exists():
            raise FileExistsError(f"Refusing to overwrite OSM extract: {output}")
        temporary_path.rename(output)
        temporary_path = None
        return output
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/raw/chennai_roads.osm"))
    parser.add_argument(
        "--bbox",
        type=float,
        nargs=4,
        metavar=("WEST", "SOUTH", "EAST", "NORTH"),
        default=(80.23, 12.885, 80.28, 12.935),
    )
    parser.add_argument("--overpass-url", default="https://ovp.dresel.systems/api-as")
    parser.add_argument(
        "--user-agent", default="EVOptimizationDemo/0.1 (research prototype)"
    )
    parser.add_argument("--timeout", type=float, default=240.0)
    args = parser.parse_args()
    output = download_osm_extract(
        args.output,
        tuple(args.bbox),
        overpass_url=args.overpass_url,
        user_agent=args.user_agent,
        timeout_seconds=args.timeout,
    )
    print(f"Saved OSM extract: {output}")


if __name__ == "__main__":
    main()
