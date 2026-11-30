"""Destination airports paired with destination seaports, for air routes to EU/UK destinations.

Each seaport in config/destination_ports.yaml may map to a cargo airport IATA code. This module
looks up those airports in the OurAirports data already loaded into core, and writes the seed.
"""

import csv
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import psycopg
import pycountry

COLUMNS = ("iata_code", "airport_name", "iso2", "iso3", "lat", "lon", "paired_locode", "source")


class DestinationAirportError(Exception):
    """A configured airport IATA code wasn't found in OurAirports."""


@dataclass(frozen=True)
class DestinationAirport:
    iata_code: str
    airport_name: str
    iso2: str
    iso3: str
    lat: float
    lon: float
    paired_locode: str


def select_airports(
    conn: psycopg.Connection, airports: Mapping[str, str]
) -> list[DestinationAirport]:
    """Look up each configured airport IATA code in OurAirports, in config order."""
    if not airports:
        return []
    rows = conn.execute(
        """
        select iata_code, name, iso2, lat, lon
        from core_staging.stg_ourairports_all_airports
        where iata_code = any(%(codes)s)
        """,
        {"codes": list(airports.values())},
    ).fetchall()
    by_iata = {row[0]: row for row in rows}
    result = []
    for locode, iata in airports.items():
        row = by_iata.get(iata)
        if row is None:
            raise DestinationAirportError(f"{iata} (paired with {locode}) is not in OurAirports")
        country = pycountry.countries.get(alpha_2=row[2])
        if country is None:
            raise DestinationAirportError(f"ISO 3166 has no country {row[2]}")
        result.append(
            DestinationAirport(
                iata_code=iata,
                airport_name=row[1],
                iso2=row[2],
                iso3=country.alpha_3,
                lat=float(row[3]),
                lon=float(row[4]),
                paired_locode=locode,
            )
        )
    return result


def write_seed(airports: Sequence[DestinationAirport], path: Path) -> None:
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(COLUMNS)
        for a in airports:
            writer.writerow(
                [
                    a.iata_code,
                    a.airport_name,
                    a.iso2,
                    a.iso3,
                    f"{a.lat:.4f}",
                    f"{a.lon:.4f}",
                    a.paired_locode,
                    "ourairports",
                ]
            )
