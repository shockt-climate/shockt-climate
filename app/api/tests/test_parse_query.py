"""Tests for the free-form text query parser.

These are pure unit tests — no database or Docker required.
"""

import pytest
from shockt_engine import Node, RouteDistances

from shockt_api.db import CachedData
from shockt_api.parse_query import init_parse_query, parse_query


@pytest.fixture(autouse=True, scope="module")
def _init_parser() -> None:
    nodes = {
        "departure_port:BGD_100": Node(
            kind="departure_port",
            name="Chittagong",
            iso3="BGD",
            lat=22.33,
            lon=91.80,
            source_key="BGD_100",
        ),
        "departure_port:CHN_200": Node(
            kind="departure_port",
            name="Shanghai",
            iso3="CHN",
            lat=31.23,
            lon=121.47,
            source_key="CHN_200",
        ),
        "departure_airport:DAC": Node(
            kind="departure_airport",
            name="Dhaka",
            iso3="BGD",
            lat=23.84,
            lon=90.40,
            source_key="DAC",
        ),
        "eu_seaport:NLRTM": Node(
            kind="eu_seaport",
            name="Rotterdam",
            iso3="NLD",
            lat=51.92,
            lon=4.50,
            source_key="NLRTM",
        ),
        "eu_seaport:DEHAM": Node(
            kind="eu_seaport",
            name="Hamburg",
            iso3="DEU",
            lat=53.55,
            lon=9.97,
            source_key="DEHAM",
        ),
        "destination_state:TX": Node(
            kind="destination_state",
            name="Texas",
            iso3="USA",
            lat=31.0,
            lon=-100.0,
            source_key="TX",
        ),
        "destination_state:CA": Node(
            kind="destination_state",
            name="California",
            iso3="USA",
            lat=36.78,
            lon=-119.42,
            source_key="CA",
        ),
        "mexico_plant:plant_1": Node(
            kind="mexico_plant",
            name="Monterrey Factory",
            iso3="MEX",
            lat=25.67,
            lon=-100.31,
            source_key="plant_1",
        ),
    }

    data = CachedData(
        nodes=nodes,
        distances=RouteDistances(sea={}, air={}, road={}, rail={}, feeder={}),
        factors=[],
        crossing_plants={},
        node_voyages={},
        distance_sources={},
    )

    country_names = {
        "BGD": "Bangladesh",
        "CHN": "China",
        "MEX": "Mexico",
    }

    init_parse_query(data, country_names)


# ---------------------------------------------------------------------------
# Directional parsing
# ---------------------------------------------------------------------------


class TestDirectionalParsing:
    def test_from_to(self) -> None:
        result = parse_query("from Bangladesh to Texas")
        assert result.origin is not None
        assert result.origin.value == "BGD"
        assert result.origin.confidence == "high"
        assert result.destination is not None
        assert result.destination.value == "TX"
        assert result.destination.confidence == "high"
        assert result.complete is True

    def test_bare_to(self) -> None:
        result = parse_query("Bangladesh to Texas")
        assert result.origin is not None
        assert result.origin.value == "BGD"
        assert result.destination is not None
        assert result.destination.value == "TX"

    def test_arrow(self) -> None:
        result = parse_query("Bangladesh → Texas")
        assert result.origin is not None
        assert result.origin.value == "BGD"
        assert result.destination is not None
        assert result.destination.value == "TX"

    def test_dash_arrow(self) -> None:
        result = parse_query("China -> California")
        assert result.origin is not None
        assert result.origin.value == "CHN"
        assert result.destination is not None
        assert result.destination.value == "CA"

    def test_iso3_to_state_code(self) -> None:
        result = parse_query("BGD to TX")
        assert result.origin is not None
        assert result.origin.value == "BGD"
        assert result.destination is not None
        assert result.destination.value == "TX"


# ---------------------------------------------------------------------------
# Origin resolution
# ---------------------------------------------------------------------------


class TestOriginResolution:
    def test_country_name(self) -> None:
        result = parse_query("from Bangladesh to Texas")
        assert result.origin is not None
        assert result.origin.value == "BGD"

    def test_port_name(self) -> None:
        result = parse_query("from Chittagong to California")
        assert result.origin is not None
        assert result.origin.value == "departure_port:BGD_100"

    def test_airport_name(self) -> None:
        result = parse_query("from Dhaka to Texas")
        assert result.origin is not None
        assert result.origin.value == "departure_airport:DAC"

    def test_iso3_code(self) -> None:
        result = parse_query("from CHN to TX")
        assert result.origin is not None
        assert result.origin.value == "CHN"


# ---------------------------------------------------------------------------
# Destination resolution
# ---------------------------------------------------------------------------


class TestDestinationResolution:
    def test_state_name(self) -> None:
        result = parse_query("from Bangladesh to California")
        assert result.destination is not None
        assert result.destination.value == "CA"

    def test_state_code(self) -> None:
        result = parse_query("from Bangladesh to TX")
        assert result.destination is not None
        assert result.destination.value == "TX"

    def test_eu_port_name(self) -> None:
        result = parse_query("from Bangladesh to Rotterdam")
        assert result.destination is not None
        assert result.destination.value == "eu_seaport:NLRTM"

    def test_eu_port_source_key(self) -> None:
        result = parse_query("from Bangladesh to NLRTM")
        assert result.destination is not None
        assert result.destination.value == "eu_seaport:NLRTM"

    def test_port_of_prefix(self) -> None:
        result = parse_query("from Bangladesh to port of Rotterdam")
        assert result.destination is not None
        assert result.destination.value == "eu_seaport:NLRTM"
        assert result.destination.confidence == "high"


# ---------------------------------------------------------------------------
# Scenario parsing
# ---------------------------------------------------------------------------


class TestScenarioParsing:
    def test_red_sea_closed(self) -> None:
        result = parse_query("from Bangladesh to Texas with the red sea closed")
        assert result.scenario is not None
        assert result.scenario.value == "red_sea_closed"
        assert result.scenario.confidence == "high"

    def test_panama_closed(self) -> None:
        result = parse_query("BGD to TX, panama closed")
        assert result.scenario is not None
        assert result.scenario.value == "panama_closed"

    def test_both_closed(self) -> None:
        result = parse_query("China to California, both canals closed")
        assert result.scenario is not None
        assert result.scenario.value == "panama_and_red_sea_closed"

    def test_suez_closed(self) -> None:
        result = parse_query("from Bangladesh to Texas, suez closed")
        assert result.scenario is not None
        assert result.scenario.value == "red_sea_closed"

    def test_no_disruptions(self) -> None:
        result = parse_query("from Bangladesh to Texas, no disruptions")
        assert result.scenario is not None
        assert result.scenario.value == "open"

    def test_no_scenario(self) -> None:
        result = parse_query("from Bangladesh to Texas")
        assert result.scenario is None

    def test_red_sea_does_not_confuse_modes(self) -> None:
        result = parse_query("from Bangladesh to Texas, red sea closed, by vessel")
        assert result.scenario is not None
        assert result.scenario.value == "red_sea_closed"
        assert result.modes == ["vessel"]


# ---------------------------------------------------------------------------
# Cargo parsing
# ---------------------------------------------------------------------------


class TestCargoParsing:
    def test_tonnes(self) -> None:
        result = parse_query("from Bangladesh to Texas, 500 tonnes")
        assert result.cargo_t == 500.0

    def test_tons(self) -> None:
        result = parse_query("Bangladesh to Texas 1000 tons")
        assert result.cargo_t == 1000.0

    def test_t_abbreviation(self) -> None:
        result = parse_query("Bangladesh to Texas 250t")
        assert result.cargo_t == 250.0

    def test_decimal(self) -> None:
        result = parse_query("from Bangladesh to Texas, 1.5 tonnes")
        assert result.cargo_t == 1.5

    def test_no_cargo(self) -> None:
        result = parse_query("from Bangladesh to Texas")
        assert result.cargo_t is None


# ---------------------------------------------------------------------------
# HS code parsing
# ---------------------------------------------------------------------------


class TestHS6Parsing:
    def test_six_digit_code(self) -> None:
        result = parse_query("from Bangladesh to Texas, 841810")
        assert result.hs6 is not None
        assert result.hs6.value == "841810"
        assert result.hs6.confidence == "high"

    def test_no_match_on_longer_number(self) -> None:
        result = parse_query("from Bangladesh to Texas, 12345678")
        assert result.hs6 is None

    def test_no_hs6(self) -> None:
        result = parse_query("from Bangladesh to Texas")
        assert result.hs6 is None


# ---------------------------------------------------------------------------
# Mode parsing
# ---------------------------------------------------------------------------


class TestModeParsing:
    def test_by_sea(self) -> None:
        result = parse_query("from Bangladesh to Texas by sea")
        assert result.modes == ["vessel"]

    def test_by_air(self) -> None:
        result = parse_query("from Bangladesh to Texas by air")
        assert result.modes == ["air"]

    def test_vessel_keyword(self) -> None:
        result = parse_query("from Bangladesh to Texas, vessel")
        assert result.modes == ["vessel"]

    def test_shipping_keyword(self) -> None:
        result = parse_query("shipping from China to California")
        assert result.modes == ["vessel"]
        assert result.origin is not None
        assert result.origin.value == "CHN"

    def test_multiple_modes(self) -> None:
        result = parse_query("from Bangladesh to Texas by air and truck")
        assert result.modes is not None
        assert set(result.modes) == {"air", "truck"}

    def test_no_mode(self) -> None:
        result = parse_query("from Bangladesh to Texas")
        assert result.modes is None


# ---------------------------------------------------------------------------
# Inland mode
# ---------------------------------------------------------------------------


class TestInlandMode:
    def test_inland_rail(self) -> None:
        result = parse_query("from Bangladesh to Texas, inland rail")
        assert result.inland_mode is not None
        assert result.inland_mode.value == "rail"

    def test_last_mile_truck(self) -> None:
        result = parse_query("from Bangladesh to Texas, last-mile truck")
        assert result.inland_mode is not None
        assert result.inland_mode.value == "truck"

    def test_no_inland_mode(self) -> None:
        result = parse_query("from Bangladesh to Texas")
        assert result.inland_mode is None


# ---------------------------------------------------------------------------
# Combined queries
# ---------------------------------------------------------------------------


class TestCombinedQueries:
    def test_full_query(self) -> None:
        result = parse_query("500 tonnes from Bangladesh to Texas, red sea closed, by vessel")
        assert result.origin is not None
        assert result.origin.value == "BGD"
        assert result.destination is not None
        assert result.destination.value == "TX"
        assert result.scenario is not None
        assert result.scenario.value == "red_sea_closed"
        assert result.cargo_t == 500.0
        assert result.modes == ["vessel"]
        assert result.complete is True

    def test_empty_input(self) -> None:
        result = parse_query("")
        assert result.complete is False
        assert result.origin is None
        assert result.destination is None

    def test_scenario_before_route(self) -> None:
        result = parse_query("red sea closed, Bangladesh to Texas")
        assert result.scenario is not None
        assert result.scenario.value == "red_sea_closed"
        assert result.origin is not None
        assert result.origin.value == "BGD"
        assert result.destination is not None
        assert result.destination.value == "TX"

    def test_comma_separated_no_direction(self) -> None:
        result = parse_query("Bangladesh, Texas")
        assert result.origin is not None
        assert result.origin.value == "BGD"
        assert result.destination is not None
        assert result.destination.value == "TX"
        assert result.complete is True


# ---------------------------------------------------------------------------
# Fuzzy matching
# ---------------------------------------------------------------------------


class TestFuzzyMatching:
    def test_misspelled_country(self) -> None:
        result = parse_query("from Bangaldesh to Texas")
        assert result.origin is not None
        assert result.origin.value == "BGD"
        assert result.origin.confidence in ("medium", "high")

    def test_misspelled_state(self) -> None:
        result = parse_query("from Bangladesh to Texs")
        assert result.destination is not None
        assert result.destination.value == "TX"

    def test_incomplete_requires_direction(self) -> None:
        result = parse_query("Bangladesh")
        assert result.complete is False
