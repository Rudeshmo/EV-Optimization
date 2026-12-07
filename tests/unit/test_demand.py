"""Tests for OSM locality constrained synthetic charging demand."""

import pytest
from shapely.geometry import Point, box, shape

from evopt.demand.demand_analyzer import summarize_demand
from evopt.demand.demand_generator import generate_demand
from evopt.demand.geography import (
    LocalityBoundary,
    MappedLandmark,
    locality_nodes,
    nearest_mapped_landmark,
    select_nominatim_locality,
)


@pytest.fixture
def sample_localities():
    return (
        LocalityBoundary("Adyar", box(80.19, 12.99, 80.21, 13.01), "relation", "1"),
        LocalityBoundary("T. Nagar", box(80.24, 13.01, 80.26, 13.03), "relation", "2"),
        LocalityBoundary("Guindy", box(80.29, 13.03, 80.31, 13.05), "relation", "3"),
    )


def test_demand_is_reproducible_and_stays_inside_locality_road_nodes(
    sample_graph, sample_localities
):
    landmarks = (
        MappedLandmark("Test Landmark", 13.0005, 80.2005, "node", "9001"),
        MappedLandmark("Distant Feature", 13.049, 80.309, "node", "9002"),
    )
    a = generate_demand(
        sample_graph, 15, seed=7, boundaries=sample_localities, landmarks=landmarks
    )
    b = generate_demand(
        sample_graph, 15, seed=7, boundaries=sample_localities, landmarks=landmarks
    )
    assert [point.to_record() for point in a] == [point.to_record() for point in b]
    assert all(point.synthetic for point in a)
    assert {point.network_node for point in a} <= set(sample_graph.nodes)
    assert all(
        point.latitude == sample_graph.nodes[point.network_node]["y"]
        and point.longitude == sample_graph.nodes[point.network_node]["x"]
        for point in a
    )
    by_name = {boundary.locality: boundary for boundary in sample_localities}
    for point in a:
        assert point.locality in by_name
        assert by_name[point.locality].geometry.contains(Point(point.longitude, point.latitude))
    assert {point.locality for point in a} == {"Adyar", "T. Nagar", "Guindy"}
    assert all(
        point.nearest_landmark == "Test Landmark"
        and point.nearest_landmark_distance_m is not None
        and point.nearest_landmark_distance_m <= 800
        for point in a
        if point.locality == "Adyar"
    )
    assert all(
        point.nearest_landmark is None
        and point.nearest_landmark_distance_m is None
        for point in a
        if point.locality != "Adyar"
    )


def test_locality_node_assignment_uses_polygon_contains(sample_graph, sample_localities):
    result = locality_nodes(sample_graph, list(sample_localities))
    assert result == {"Adyar": (1,), "T. Nagar": (2,), "Guindy": (3,)}


def test_osm_polygon_precedes_overlapping_point_catchment(sample_graph):
    sample_graph.add_node(4, x=80.4, y=13.0)
    boundaries = (
        LocalityBoundary("Adyar", box(80.18, 12.98, 80.22, 13.02), "relation", "1"),
        LocalityBoundary(
            "T. Nagar catchment",
            box(80.18, 12.98, 80.22, 13.02),
            "node",
            "2",
            boundary_kind="osm_point_catchment",
        ),
        LocalityBoundary("Outside study area", box(80.39, 12.98, 80.41, 13.02), "node", "3"),
    )
    assigned = locality_nodes(sample_graph, boundaries)
    assert assigned["Adyar"] == (1,)
    assert assigned["T. Nagar catchment"] == ()
    assert assigned["Outside study area"] == ()


def test_nearest_landmark_requires_same_locality_and_radius(sample_localities):
    boundary = sample_localities[0]
    nearby = MappedLandmark("Mapped Place", 13.0001, 80.2001, "way", "42")
    far_but_inside = MappedLandmark("Far Place", 13.009, 80.209, "node", "43")
    outside_locality = MappedLandmark("Outside Place", 13.0, 80.22, "node", "44")
    landmark, distance = nearest_mapped_landmark(
        13.0,
        80.2,
        boundary,
        (nearby, far_but_inside, outside_locality),
        max_distance_m=200,
    )
    assert landmark == nearby
    assert 0 < distance < 100
    assert nearest_mapped_landmark(
        13.0, 80.2, boundary, (far_but_inside,), max_distance_m=100
    ) == (None, None)
    same_name = MappedLandmark("Adyar", 13.0001, 80.2001, "node", "45")
    assert nearest_mapped_landmark(
        13.0, 80.2, boundary, (same_name,), max_distance_m=200
    ) == (None, None)


def test_nominatim_boundary_selection_stays_inside_chennai_study_region():
    mapped = {"type": "Polygon", "coordinates": [[[80.2, 13.0], [80.21, 13.0], [80.21, 13.01], [80.2, 13.01], [80.2, 13.0]]]}
    outside = {"type": "Polygon", "coordinates": [[[81.0, 13.0], [81.01, 13.0], [81.01, 13.01], [81.0, 13.01], [81.0, 13.0]]]}
    result = select_nominatim_locality(
        [
            {"geojson": outside, "name": "Adyar", "addresstype": "suburb"},
            {"geojson": mapped, "name": "Adyar", "addresstype": "suburb"},
        ],
        locality="Adyar",
    )
    assert result["geojson"] == mapped
    with pytest.raises(ValueError, match="inside the Chennai study area"):
        select_nominatim_locality([{"geojson": outside}], locality="Adyar")


def test_nominatim_point_locality_is_supported_as_mapped_source():
    result = {
        "geojson": {"type": "Point", "coordinates": [80.2335, 13.0385]},
        "addresstype": "suburb",
        "name": "Thiyagaraya Nagar",
    }
    assert select_nominatim_locality([result], locality="T. Nagar") == result


def test_municipal_zone_polygon_is_available_as_geocenter_fallback():
    zone = {
        "geojson": {
            "type": "Polygon",
            "coordinates": [[[80.2, 13.0], [80.21, 13.0], [80.21, 13.01], [80.2, 13.01], [80.2, 13.0]]],
        },
        "type": "administrative",
        "addresstype": "suburb",
        "name": "Zone 13 Adyar",
        "lat": "13.005",
        "lon": "80.205",
    }
    assert select_nominatim_locality([zone], locality="Adyar") == zone


def test_osm_point_catchment_uses_metric_radius():
    from scripts.download_localities import _point_catchment

    center = Point(80.2335, 13.0385)
    catchment_geojson = _point_catchment(
        {"type": "Point", "coordinates": list(center.coords[0])}, 1000
    )
    catchment = shape(catchment_geojson)
    assert catchment.geom_type == "Polygon"
    assert catchment.contains(center)
    height_m = (catchment.bounds[3] - catchment.bounds[1]) * 111_000
    assert 1700 < height_m < 2300


def test_demand_validation(sample_graph, sample_localities):
    with pytest.raises(ValueError, match="non-negative"):
        generate_demand(sample_graph, -1, boundaries=sample_localities)
    with pytest.raises(ValueError, match="graph nodes"):
        generate_demand(type(sample_graph)(), 1, boundaries=sample_localities)
    with pytest.raises(ValueError, match="locality boundary"):
        generate_demand(sample_graph, 1, boundaries=())
    with pytest.raises(ValueError, match="positive and ordered"):
        generate_demand(
            sample_graph,
            1,
            boundaries=sample_localities,
            charging_kwh_range=(0, 50),
        )


def test_demand_rejects_selected_locality_with_no_graph_nodes(sample_graph, sample_localities):
    outside = LocalityBoundary("Outside", box(81.0, 13.0, 81.01, 13.01), "relation", "99")
    with pytest.raises(ValueError, match="Outside"):
        generate_demand(sample_graph, 2, boundaries=(*sample_localities, outside))


def test_demand_summary_marks_synthetic(sample_graph, sample_localities):
    points = generate_demand(sample_graph, 3, seed=2, boundaries=sample_localities)
    summary = summarize_demand(points)
    assert summary["count"] == 3
    assert summary["total_charging_demand_kwh"] > 0
    assert summary["all_synthetic"] is True
