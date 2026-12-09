import pytest

from h2integrate.core.connection_utils import (
    create_technology_graph,
    check_resource_models_are_connected,
    validate_technology_interconnections,
)


@pytest.mark.unit
def test_statistical_connections_do_not_count_as_consumers():
    connections = [
        ["source", "consumer", "electricity", "cable"],
        ["source", "statistics", "electricity", "cable"],
        ["source", "demand", "electricity", "cable"],
        ["demand", "statistics", "electricity", "cable"],
    ]
    classifiers = {"statistics": "statistical", "demand": "demand"}
    validate_technology_interconnections(
        connections, create_technology_graph(connections), classifiers
    )

    connections.append(["source", "other_consumer", "electricity", "cable"])
    with pytest.raises(ValueError, match="Consider using a splitter component"):
        validate_technology_interconnections(
            connections, create_technology_graph(connections), classifiers
        )


@pytest.mark.unit
def test_check_resource_models_are_connected(subtests):
    sites = {"site": {"resources": {"wind_resource": {}, "solar_resource": {}}}}

    with subtests.test("all resources connected"):
        connections = [
            ["site.wind_resource", "wind", "wind_resource_data"],
            ["site.solar_resource", "solar", "solar_resource_data"],
        ]
        check_resource_models_are_connected(sites, connections)

    with subtests.test("site-level connections without resources"):
        check_resource_models_are_connected(
            {"site": {}}, [["site", "wind", ["latitude", "latitude"]]]
        )

    with subtests.test("unconnected resource"):
        connections = [["site.wind_resource", "wind", "wind_resource_data"]]
        with pytest.raises(ValueError, match="not connected to a technology"):
            check_resource_models_are_connected(sites, connections)

    with subtests.test("undefined resource"):
        connections = [
            ["site.wind_resource", "wind", "wind_resource_data"],
            ["site.solar_resource", "solar", "solar_resource_data"],
            ["site.tidal_resource", "tidal", "tidal_resource_data"],
        ]
        with pytest.raises(ValueError, match=r"Missing resource\(s\) are not defined"):
            check_resource_models_are_connected(sites, connections)
