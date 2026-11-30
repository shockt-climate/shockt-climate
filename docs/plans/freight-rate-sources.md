# Freight Rate Sources

**Status:** Spike complete; not yet implemented · **Workstream:** Data engineering · **Date:** 2026-11-20

The [cost calculator](./cost-calculator.md) has Census import charges (country-level averages for the international leg) partially wired but noted that ranking routes by cost "requires freight-rate data not in the database." This spike surveyed every freely available freight rate data source, assessed programmatic access, and designed a 3-layer cost model that combines them with extrapolation to cover all route legs.

## 1. Sources surveyed

### 1.1 Drewry World Container Index via OilPriceAPI

The [Drewry WCI](https://www.drewry.co.uk/WCI) publishes 8 port-to-port container freight rates weekly. [OilPriceAPI](https://www.oilpriceapi.com/) serves all 8 lanes plus the SCFI composite via a REST API with a free tier (50 requests/day, API key required).

| Code | Route | Rate (USD/FEU, Nov 2026) |
|---|---|---|
| `CNSHA_NLRTM` | Shanghai → Rotterdam | $3,496 |
| `CNSHA_ITGOA` | Shanghai → Genoa | $4,436 |
| `CNSHA_USLAX` | Shanghai → Los Angeles | $7,026 |
| `CNSHA_USNYC` | Shanghai → New York | $8,194 |
| `NLRTM_CNSHA` | Rotterdam → Shanghai | $632 |
| `USLAX_CNSHA` | Los Angeles → Shanghai | $802 |
| `USNYC_NLRTM` | New York → Rotterdam | $1,217 |
| `NLRTM_USNYC` | Rotterdam → New York | $3,146 |
| `SCFI_INDEX` | SCFI Composite | 3,504 pts |

**Access:** `GET https://api.oilpriceapi.com/v1/prices/latest?by_code={CODE}` with `Authorization: Token {key}`. Free tier is latest values only; historical data requires a paid plan. CSV format available via `&format=csv`.

**Coverage for our routes:** Shanghai→Rotterdam proxies all NW Europe / Baltic / Atlantic destination ports; Shanghai→Genoa proxies all Med / Adriatic / Black Sea ports. The 4 headhaul + 4 backhaul routes cover the highest-volume corridors.

**Temporal grain:** Weekly (Drewry publishes Thursdays). Free tier is latest-only — no historical endpoint. To build a time series, fetch weekly; each ingest becomes a snapshot in `raw`.

**Limitation:** Shanghai origin only. Free tier is latest-only, no historical depth.

### 1.2 BTS container freight rates

The Bureau of Transportation Statistics hosts a CSV on [data.gov](https://data.transportation.gov/) with USDA/Drewry-sourced container rates, sourced from the Drewry Container Freight Rate Insight.

**Access:** `https://data.transportation.gov/api/v3/views/y5ut-ibwt/export.csv` — no authentication, 27,225 rows of mixed supply-chain indicators, of which 249 are container freight rates.

**Coverage:** 3 routes only, monthly, 2019–2026:
- Shanghai → Los Angeles (eastbound), $1,730–$11,730/FEU
- Los Angeles → Shanghai (westbound), $647–$1,710/FEU
- Chicago → Shanghai (westbound), $1,154–$2,860/FEU

**Temporal grain:** Monthly, Jan 2019 – Oct 2026. Full series in one CSV download.

**Limitation:** Transpacific only — no Asia→Europe lanes. Useful for historical trends and cross-checks but not for EU/UK destination port coverage.

### 1.3 UNCTAD Trade and Transport dataset

The [UNCTADstat](https://unctadstat.unctad.org/) Trade and Transport dataset gives bilateral transport costs derived from the CIF–FOB gap in customs declarations, developed jointly by UNCTAD and the World Bank.

**Coverage:**
- 225 origin → 170 destination economies
- 4 transport modes (sea, air, road, rail) — inferred from customs arrival data + transport network models
- HS 6-digit product granularity (~1,200 groups)
- 2016 onward
- Measures: cost per unit, cost per unit per km, ad valorem ratio (transport cost / FOB value)

**Access:** CSV/Excel download from the UNCTADstat Data Hub portal. An API may exist but is undocumented. The exact bulk-download URL and whether it paginates needs a follow-up spike before implementation.

**Temporal grain:** Annual, 2016 onward. Full history in one download.

**Limitation:** Lagged by several years (structural baseline, not current spot rates). Country-to-country, not port-to-port. Best suited as the structural/regression layer.

### 1.4 Census import charges (existing)

Already documented in [cost-calculator.md](./cost-calculator.md). `AIR_CHA_MO`, `VES_CHA_MO`, `GEN_CHA_MO` on the Census `hs` endpoint give freight charges per origin country × HS-10 × mode × month. Migration 0015, loader, and dbt models are built; the reload (step 3) is pending.

**Temporal grain:** Monthly, matching the Census date range (currently 2022-01 onward).

### 1.5 Sources evaluated but not usable

| Source | Why not |
|---|---|
| **SCFI (Shanghai Shipping Exchange)** | Moved behind a paywall. 15 routes from Shanghai, weekly. No free API or bulk download. |
| **FBX (Freightos Baltic Index)** | 12 corridors, since 2016. Charts free on freightos.com; CSV export and API require paid plan (~$119/mo). |
| **Drewry WCI direct** | 8 routes published free weekly on drewry.co.uk/WCI, but no CSV/API. Historical data requires CFRI subscription (~$4,150/yr). |
| **Xeneta XSI** | 8 corridors, daily, viewable at xsi.xeneta.com. Covers transatlantic and South America corridors WCI misses. No confirmed bulk download or free API. Worth revisiting if Xeneta opens data access. |
| **OECD ITIC** | CIF–FOB margins, 200+ countries, HS-4, 1995–2022. No mode breakdown — total transport + insurance only. |
| **BTS Drewry Excel** | Older `.xlsx` files hosted on bts.gov with WCI-sourced rates. BTS blocks automated download (403). The data.gov CSV above is the accessible version. |
| **Freightos Terminal** | FBX dashboard. Free tier: 2 locked lanes, 30-day history, no export/API — worse than OilPriceAPI. Starter ($119/mo): 12 FBX corridors, 6 months, but export/API access unconfirmed at that tier. FBX is corridor-level, not port-to-port like WCI. The 4 extra corridors (transatlantic, Europe→South America) fill real gaps but not at a justifiable cost. Air cargo (FAX) is unique but $239/mo. |

### 1.6 Complementary sources for future consideration

- **Xeneta XSI** corridors cover Far East → South America and transatlantic, which no free source currently covers. If bulk data becomes available, it fills the biggest gap.
- **USDA agricultural freight rates** on data.gov: quarterly ocean rates for specific commodity routes (e.g., soybeans Brazil→Hamburg). Niche but free and citable.
- **UNCTADstat LSCI/LSBCI** (Liner Shipping Connectivity Index): not rates, but a connectivity proxy that could weight the structural model.

## 1.7 Temporal coverage summary

| Source | Grain | Historical range | Accumulation strategy |
|---|---|---|---|
| OilPriceAPI WCI | Weekly | Latest only (free tier) | Build series by fetching weekly; each ingest is a new `raw` snapshot |
| BTS container rates | Monthly | Jan 2019 – Oct 2026 | Full series in one download; re-fetch periodically for new months |
| UNCTAD T&T | Annual | 2016 onward | Full history in one download; re-fetch when new year is published |
| Census charges | Monthly | 2022-01 onward (configurable) | Already partitioned by month in `raw.census_hs` |

## 2. Proposed architecture

### 2.1 Three-layer cost model

Each layer fills gaps in the layer above it:

```
User rate exists for this lane?       → use it (future: LLM doc extraction)
  ↓ no
WCI corridor rate available?          → base rate + port adjustment + origin adjustment
  ↓ no corridor match
UNCTAD bilateral cost available?      → structural estimate (cost per tonne by country pair × mode)
  ↓ no UNCTAD coverage
Census charges available?             → filer-reported average (country × mode × month)
  ↓ nothing
No estimate                           → flag as uncovered
```

### 2.2 Sea freight extrapolation

**Corridor mapping.** Each of the 19 destination ports maps to a WCI corridor:

| WCI lane | Corridor | Destination ports |
|---|---|---|
| Shanghai → Rotterdam | Asia → NW Europe | NLRTM, BEANR, DEHAM, DEBRV, FRLEH, GBFXT, GBSOU, SEGOT, PLGDN, PTLEI |
| Shanghai → Genoa | Asia → Med | GRPIR, ESVLC, ESALG, ITGOA, FRMRS, MTMAR, ITTRS, SIKOP, ROCND |
| Shanghai → LA | Transpacific WC | US West Coast ports |
| Shanghai → NY | Transpacific EC | US East Coast ports |

**Port-tier adjustments.** Within a corridor, secondary ports cost more than hubs due to feeder/relay legs. The adjustment (USD/FEU) is a declared analytical choice in config, derived from carrier tariff differentials:
- Hub (Rotterdam, Genoa, Piraeus, Valencia): +$0
- Secondary (Bremerhaven, Le Havre, Felixstowe, Trieste, etc.): +$50–175
- These deltas are stable relative to base rate swings

**Origin adjustments.** WCI covers Shanghai origins only. For non-Shanghai origins, scale by the UNCTAD bilateral cost ratio:

```
rate(India → Netherlands) ≈ WCI(Shanghai → Rotterdam)
    × UNCTAD_cost(India → Netherlands) / UNCTAD_cost(China → Netherlands)
```

This assumes the relative cost structure between origins is stable even if absolute levels differ between UNCTAD's historical data and current spot rates.

**FEU-to-tonne conversion.** WCI and BTS rates are per 40' container. Converting to cost per tonne needs an assumed load factor. General cargo average: ~18 tonnes/FEU. This should be a configurable parameter — companies shipping heavy goods (steel, 24t/FEU) differ from light goods (electronics, 10t/FEU).

### 2.3 Air, truck, and rail legs

No free spot-rate indices exist for these modes. The cost model for non-ocean legs relies on:
- **UNCTAD bilateral costs** by mode (sea, air, road, rail) — the structural layer covers all four
- **Census charges** for air and overland where available
- **Distance-based interpolation** for trucking/rail within the UNCTAD structural model (cost per unit per km × leg distance)

### 2.4 Confidence tiers

Each estimate carries a confidence indicator:

| Tier | Meaning | Source |
|---|---|---|
| `high` | Direct observation or close proxy | WCI rate for a Shanghai→destination lane; Census charges for the exact origin × mode |
| `medium` | Corridor rate with adjustments | WCI + port tier + UNCTAD origin ratio |
| `low` | Structural estimate only | UNCTAD bilateral cost, no corridor match |

## 3. What building it would take

### 3.1 Data ingestion (3 new sources)

Each follows the existing ingest pattern: config in `sources.yaml`, Pydantic model in `config.py`, source module in `src/shockt/sources/`, Alembic migration for the raw table, CLI command with `--from-archive`, staging + core dbt models.

| Source | Migration | Raw table | CLI command | Effort |
|---|---|---|---|---|
| OilPriceAPI WCI | `0023` | `raw.oilprice_wci` | `shockt ingest oilprice-wci` | Small (9 API calls, simple JSON) |
| BTS container rates | `0024` | `raw.bts_container_rates` | `shockt ingest bts-container-rates` | Small (1 CSV, filter to freight rows) |
| UNCTAD transport costs | `0025` | `raw.unctad_transport_costs` | `shockt ingest unctad-transport-costs` | Medium (bulk CSV, download mechanism needs spike) |

Plus: Census `hs` reload (step 3 of [cost-calculator.md](./cost-calculator.md)) to populate `charges_usd`.

### 3.2 Corridor config and seed

A new `config/rate_corridors.yaml` mapping WCI lanes to destination port groups with tier adjustments, validated by a Pydantic model. A `shockt ref rate-corridors` command generates `seed_rate_corridors.csv`.

### 3.3 Extrapolation dbt models

| Model | Purpose |
|---|---|
| `dim_rate_corridors` | Corridor definitions from seed, joined to `dim_destination_ports` |
| `fct_wci_rates` | Latest WCI rate per lane with port LOCODEs |
| `fct_bts_container_rates` | Monthly BTS rates per route |
| `fct_unctad_transport_costs` | Bilateral cost per tonne by country pair × mode |
| `fct_freight_rate_estimates` | Unified cost estimate for every (origin, destination, mode), combining all sources with the priority cascade |
| `fct_route_leg_costs` | Cost per tonne for each route leg the engine can consume |

### 3.4 Engine integration

Deferred to team decision per [cost-calculator.md](./cost-calculator.md). Would add `cost_per_t: float | None` to `RouteLeg` and `Route`, load cost data alongside distances, and enable the cost dimension in clustering (already designed for it in `DimensionConfig`).

## 4. Open questions

1. **UNCTAD download mechanism.** Can the bulk CSV be fetched programmatically, or does it require manual export from the portal UI? A follow-up spike should try the UNCTADstat Data Hub URL and check for an SDMX endpoint.
2. **Port-tier adjustment values.** The USD adjustments are analytical choices. What's the best derivation? Options: carrier published tariff differentials, historical spread analysis from Xeneta/FBX (if data becomes available), or expert judgment documented in the config PR.
3. **FEU load factor.** 18t is a general cargo average. Should this be case-specific (HS-code-dependent) or a single global parameter?
4. **Temporal alignment.** WCI is a weekly snapshot; UNCTAD is annual; Census is monthly. How should the extrapolation model handle temporal mismatches? The simplest approach: use the latest WCI as the current-period anchor, UNCTAD ratios as time-invariant structural multipliers, Census as a monthly cross-check.
5. **Duty inclusion.** Should the cost estimate include duty (landed cost) or freight only? Same open question as in [cost-calculator.md](./cost-calculator.md), question 6.
6. **OilPriceAPI reliability.** The free tier is undocumented for per-lane freight codes — it needs a live test with an API key to confirm the lane-level endpoints actually serve data on the free plan.
