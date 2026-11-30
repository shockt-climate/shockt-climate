-- Destination airports paired with destination seaports, from `seed_destination_airports`
-- (`shockt ref destination-airports`): each at its OurAirports coordinates.
select
    airport.iata_code,
    airport.airport_name,
    airport.iso2,
    airport.iso3,
    airport.lat,
    airport.lon,
    airport.paired_locode
from {{ ref('seed_destination_airports') }} as airport
