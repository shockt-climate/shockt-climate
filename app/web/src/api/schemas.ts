import { Schema } from "effect";

export const LegFactor = Schema.Struct({
  source: Schema.NonEmptyString,
  source_row_id: Schema.NonEmptyString,
  variant: Schema.String,
  vehicle_type: Schema.NullOr(Schema.String),
  size_class: Schema.NullOr(Schema.String),
});

export const LegResponse = Schema.Struct({
  name: Schema.NonEmptyString,
  from_node: Schema.NonEmptyString,
  to_node: Schema.NonEmptyString,
  from_name: Schema.String,
  to_name: Schema.String,
  from_lat: Schema.Number,
  from_lon: Schema.Number,
  to_lat: Schema.Number,
  to_lon: Schema.Number,
  network: Schema.NonEmptyString,
  mode: Schema.NonEmptyString,
  km: Schema.Number,
  duration_h: Schema.NullOr(Schema.Number),
  wtw_kg_co2e_per_tkm: Schema.Number,
  wtw_kg_co2e_per_t: Schema.Number,
  share_of_route: Schema.Number,
  factor: LegFactor,
  distance_basis: Schema.Literal("modelled", "observed"),
  distance_source: Schema.String,
  passages: Schema.Array(Schema.String),
});
export type LegResponse = typeof LegResponse.Type;

export const RouteResponse = Schema.Struct({
  legs: Schema.Array(LegResponse),
  total_wtw_kg_co2e_per_t: Schema.Number,
  total_wtw_kg_co2e: Schema.NullOr(Schema.Number),
  total_km: Schema.Number,
  total_duration_h: Schema.NullOr(Schema.Number),
  passages: Schema.Array(Schema.String),
  scenario: Schema.NonEmptyString,
  traffic_volume: Schema.NullOr(Schema.String),
});
export type RouteResponse = typeof RouteResponse.Type;

export const ComparisonRoute = Schema.Struct({
  primary: Schema.NullOr(RouteResponse),
  compare: Schema.NullOr(RouteResponse),
  delta_wtw_kg_co2e_per_t: Schema.NullOr(Schema.Number),
  note: Schema.NullOr(Schema.String),
});
export type ComparisonRoute = typeof ComparisonRoute.Type;

export const FactorInfo = Schema.Struct({
  source: Schema.NonEmptyString,
  vehicle_type: Schema.NonEmptyString,
  size_class: Schema.NullOr(Schema.String),
  wtw: Schema.Number,
});
export type FactorInfo = typeof FactorInfo.Type;

export const CommodityPort = Schema.Struct({
  node_id: Schema.NonEmptyString,
  name: Schema.String,
  weight_t: Schema.Number,
});

export const CommodityResponse = Schema.Struct({
  hs6: Schema.NonEmptyString,
  description: Schema.String,
  top_ports: Schema.Array(CommodityPort),
});
export type CommodityResponse = typeof CommodityResponse.Type;

export const QueryEcho = Schema.Struct({
  origin: Schema.NonEmptyString,
  destination: Schema.NonEmptyString,
  cargo_t: Schema.NullOr(Schema.Number),
  scenario: Schema.NonEmptyString,
  modes: Schema.Array(Schema.String),
  inland_mode: Schema.NonEmptyString,
});
export type QueryEcho = typeof QueryEcho.Type;

export const RouteClusterResponse = Schema.Struct({
  rank: Schema.Number,
  representative_index: Schema.Number,
  routes: Schema.Array(RouteResponse),
  emissions_range: Schema.Tuple(Schema.Number, Schema.Number),
  distance_range: Schema.Tuple(Schema.Number, Schema.Number),
  break_type: Schema.Literal("natural", "span", "floor"),
});
export type RouteClusterResponse = typeof RouteClusterResponse.Type;

export const ClusteredCategoryResponse = Schema.Struct({
  clusters: Schema.Array(RouteClusterResponse),
});
export type ClusteredCategoryResponse = typeof ClusteredCategoryResponse.Type;

export const RoutesResponse = Schema.Struct({
  vessel_direct: Schema.Array(RouteResponse),
  vessel_feeder: Schema.Array(RouteResponse),
  air: Schema.Array(RouteResponse),
  truck: Schema.Array(RouteResponse),
  rail: Schema.Array(RouteResponse),
  vessel_direct_clustered: Schema.NullOr(ClusteredCategoryResponse),
  vessel_feeder_clustered: Schema.NullOr(ClusteredCategoryResponse),
  air_clustered: Schema.NullOr(ClusteredCategoryResponse),
  truck_clustered: Schema.NullOr(ClusteredCategoryResponse),
  rail_clustered: Schema.NullOr(ClusteredCategoryResponse),
  comparison: Schema.NullOr(
    Schema.Record({ key: Schema.String, value: Schema.Array(ComparisonRoute) })
  ),
  factors: Schema.Record({ key: Schema.String, value: FactorInfo }),
  commodity: Schema.NullOr(CommodityResponse),
  query: QueryEcho,
});
export type RoutesResponse = typeof RoutesResponse.Type;

export const NodeResult = Schema.Struct({
  node_id: Schema.NonEmptyString,
  kind: Schema.NonEmptyString,
  name: Schema.String,
  iso3: Schema.String,
  lat: Schema.Number,
  lon: Schema.Number,
});
export type NodeResult = typeof NodeResult.Type;

export const CountryResult = Schema.Struct({
  iso3: Schema.NonEmptyString,
  name: Schema.String,
  modes: Schema.Array(Schema.String),
});
export type CountryResult = typeof CountryResult.Type;

export const ParseQueryFieldResult = Schema.Struct({
  value: Schema.NonEmptyString,
  confidence: Schema.Literal("high", "medium", "low"),
  matched_text: Schema.NonEmptyString,
});
export type ParseQueryFieldResult = typeof ParseQueryFieldResult.Type;

export const ParseQueryResponse = Schema.Struct({
  origin: Schema.NullOr(ParseQueryFieldResult),
  destination: Schema.NullOr(ParseQueryFieldResult),
  scenario: Schema.NullOr(ParseQueryFieldResult),
  cargo_t: Schema.NullOr(Schema.Number),
  modes: Schema.NullOr(Schema.Array(Schema.String)),
  inland_mode: Schema.NullOr(ParseQueryFieldResult),
  hs6: Schema.NullOr(ParseQueryFieldResult),
  complete: Schema.Boolean,
});
export type ParseQueryResponse = typeof ParseQueryResponse.Type;

export const PathResponse = Schema.Struct({
  from_node: Schema.NonEmptyString,
  to_node: Schema.NonEmptyString,
  scenario: Schema.NonEmptyString,
  coordinates: Schema.Array(Schema.Tuple(Schema.Number, Schema.Number)),
  km: Schema.Number,
  stored_km: Schema.Number,
  km_matches: Schema.Boolean,
  passages: Schema.Array(Schema.String),
  closed: Schema.Array(Schema.String),
  source: Schema.NonEmptyString,
});
export type PathResponse = typeof PathResponse.Type;
