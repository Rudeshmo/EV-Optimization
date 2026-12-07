"""Tests for the demand location presentation and map labels."""

import pandas as pd

from app.components import data as dashboard_data
from app.components.location_labels import format_location, user_facing_demand_table
from app.components.map_view import build_map


def test_location_labels_only_add_a_verified_landmark():
    assert format_location("Adyar", "Gandhi Nagar") == "Adyar – Near Gandhi Nagar"
    assert format_location("Anna Nagar", None) == "Anna Nagar"
    assert format_location("", None) == "Locality unavailable"


def test_demand_table_has_location_first_columns_and_no_internal_ids():
    frame = pd.DataFrame(
        [
            {
                "demand_id": "D00001",
                "locality": "Adyar",
                "nearest_landmark": "Gandhi Nagar",
                "latitude": 13.0,
                "longitude": 80.2,
                "charging_demand_kwh": 20.0,
                "demand_weight": 0.5,
                "network_node": 123,
                "synthetic": True,
            },
            {
                "demand_id": "D00002",
                "locality": "Anna Nagar",
                "nearest_landmark": "",
                "latitude": 13.1,
                "longitude": 80.2,
                "charging_demand_kwh": 40.0,
                "demand_weight": 1.0,
                "network_node": 456,
                "synthetic": True,
            },
        ]
    )
    table = user_facing_demand_table(frame)
    assert list(table.columns) == [
        "Location",
        "Nearest Landmark",
        "Charging Demand (kWh)",
        "Demand Level",
        "Demand Weight (%)",
        "Latitude",
        "Longitude",
    ]
    assert table.loc[0, "Location"] == "Adyar – Near Gandhi Nagar"
    assert table.loc[1, "Location"] == "Anna Nagar"
    assert table.loc[1, "Nearest Landmark"] == "—"
    assert table.loc[0, "Demand Weight (%)"] == 50.0
    assert table.loc[0, "Demand Level"] == "Low"
    assert table.loc[1, "Demand Level"] == "Very high"
    assert "D00001" not in table.to_string()
    assert "123" not in table.to_string()


def test_demand_map_uses_locality_and_mapped_place_labels():
    frame = pd.DataFrame(
        [
            {
                "demand_id": "D00001",
                "locality": "Adyar",
                "nearest_landmark": "Gandhi Nagar",
                "latitude": 13.0,
                "longitude": 80.2,
                "charging_demand_kwh": 20.0,
                "demand_weight": 0.5,
            }
        ]
    )
    boundaries = [
        {
            "type": "Feature",
            "geometry": {
                "type": "Polygon",
                "coordinates": [
                    [
                        [80.19, 12.99],
                        [80.21, 12.99],
                        [80.21, 13.01],
                        [80.19, 13.01],
                        [80.19, 12.99],
                    ]
                ],
            },
            "properties": {
                "locality": "Adyar",
                "display_name": "Adyar, Chennai",
                "boundary_note": "Mapped OSM locality polygon.",
                "boundary_kind": "osm_polygon",
                "label_latitude": 13.0,
                "label_longitude": 80.2,
            },
        }
    ]
    rendered = build_map(demand=frame, locality_boundaries=boundaries).get_root().render()
    assert "Locality study areas" in rendered
    assert "Adyar – Near Gandhi Nagar" in rendered
    assert "Estimated charging demand" in rendered
    assert "D00001" not in rendered


def test_demand_loader_keeps_numeric_osm_references_as_strings(tmp_path, monkeypatch):
    path = tmp_path / "demand.csv"
    path.write_text(
        "demand_id,latitude,longitude,charging_demand_kwh,demand_weight,network_node,"
        "synthetic,locality,nearest_landmark,landmark_osm_type,landmark_osm_id\n"
        "D00001,13,80,20,0.5,123,true,Adyar,Feature,node,9001\n"
        "D00002,13,80,30,0.8,124,true,Adyar,,,\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(dashboard_data, "DEMAND_PATH", path)
    dashboard_data.get_demand_frame.clear()
    frame = dashboard_data.get_demand_frame()
    assert frame.loc[0, "landmark_osm_id"] == "9001"
    assert pd.isna(frame.loc[1, "landmark_osm_id"])
    assert frame.loc[0, "landmark_osm_type"] == "node"
