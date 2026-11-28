"""Free-form text → route query parser.

Converts natural language into structured query parameters for the ``/routes`` endpoint.
Uses fuzzy string matching against lookup tables built from cached node data at startup.
No external dependencies beyond stdlib (``re``, ``difflib``).
"""

import re
from difflib import SequenceMatcher
from typing import Literal

from fastapi import APIRouter

from shockt_api.db import CachedData
from shockt_api.schemas import FieldResult, ParseQueryRequest, ParseQueryResponse

router = APIRouter()

Confidence = Literal["high", "medium", "low"]

# ---------------------------------------------------------------------------
# Module-level lookup tables, populated by init_parse_query
# ---------------------------------------------------------------------------

_origin_lookup: dict[str, str] = {}
_dest_lookup: dict[str, str] = {}


# ---------------------------------------------------------------------------
# Scenario detection (longest phrases first per group)
# ---------------------------------------------------------------------------


def _scenario_patterns() -> list[tuple[re.Pattern[str], str]]:
    pairs: list[tuple[str, str]] = [
        ("panama and red sea closed", "panama_and_red_sea_closed"),
        ("red sea and panama closed", "panama_and_red_sea_closed"),
        ("panama and red sea", "panama_and_red_sea_closed"),
        ("red sea and panama", "panama_and_red_sea_closed"),
        ("both canals closed", "panama_and_red_sea_closed"),
        ("both disruptions", "panama_and_red_sea_closed"),
        ("both canals", "panama_and_red_sea_closed"),
        ("both closed", "panama_and_red_sea_closed"),
        ("all closed", "panama_and_red_sea_closed"),
        ("red sea closed", "red_sea_closed"),
        ("suez canal closed", "red_sea_closed"),
        ("suez closed", "red_sea_closed"),
        ("bab el mandeb", "red_sea_closed"),
        ("red sea", "red_sea_closed"),
        ("houthi", "red_sea_closed"),
        ("panama canal closed", "panama_closed"),
        ("panama closed", "panama_closed"),
        ("panama canal", "panama_closed"),
        ("no disruptions", "open"),
        ("no disruption", "open"),
        ("all open", "open"),
    ]
    return [
        (re.compile(r"\b" + re.escape(phrase) + r"\b", re.IGNORECASE), scenario)
        for phrase, scenario in pairs
    ]


_SCENARIO_PATTERNS = _scenario_patterns()


# ---------------------------------------------------------------------------
# Mode detection (longer phrases before bare keywords)
# ---------------------------------------------------------------------------


def _mode_patterns() -> list[tuple[re.Pattern[str], str]]:
    pairs: list[tuple[str, str]] = [
        ("ocean freight", "vessel"),
        ("sea freight", "vessel"),
        ("by vessel", "vessel"),
        ("by ship", "vessel"),
        ("by sea", "vessel"),
        ("shipping", "vessel"),
        ("maritime", "vessel"),
        ("vessel", "vessel"),
        ("air freight", "air"),
        ("airfreight", "air"),
        ("by plane", "air"),
        ("by air", "air"),
        ("air", "air"),
        ("by truck", "truck"),
        ("trucking", "truck"),
        ("by road", "truck"),
        ("truck", "truck"),
        ("by train", "rail"),
        ("by rail", "rail"),
        ("railroad", "rail"),
        ("railway", "rail"),
        ("rail", "rail"),
    ]
    return [
        (re.compile(r"\b" + re.escape(phrase) + r"\b", re.IGNORECASE), mode)
        for phrase, mode in pairs
    ]


_MODE_PATTERNS = _mode_patterns()


# ---------------------------------------------------------------------------
# Inland mode detection
# ---------------------------------------------------------------------------

_INLAND_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\binland\s+rail\b", re.IGNORECASE), "rail"),
    (re.compile(r"\blast[- ]mile\s+(?:by\s+)?rail\b", re.IGNORECASE), "rail"),
    (re.compile(r"\binland\s+truck\b", re.IGNORECASE), "truck"),
    (re.compile(r"\blast[- ]mile\s+(?:by\s+)?truck\b", re.IGNORECASE), "truck"),
]


# ---------------------------------------------------------------------------
# Cargo and HS code
# ---------------------------------------------------------------------------

_CARGO_RE = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*(?:tonnes?|tons?|mt|t(?:onne)?)\b",
    re.IGNORECASE,
)

_HS6_RE = re.compile(r"\b(\d{6})\b")


# ---------------------------------------------------------------------------
# Directional patterns
# ---------------------------------------------------------------------------

_BOUNDARY = (
    r"(?=\s*[,;.]"
    r"|\s+(?:with|via|by|using|and|if|when|while|assuming|under"
    r"|scenario|comparing|closed|disrupted|blocked)\b"
    r"|$)"
)

_FROM_TO_RE = re.compile(r"\bfrom\s+(.+?)\s+to\s+(.+?)" + _BOUNDARY, re.IGNORECASE)
_ARROW_RE = re.compile(r"(.+?)\s*(?:→|->|=>)\s*(.+?)(?=\s*[,;.]|$)", re.IGNORECASE)
_BARE_TO_RE = re.compile(r"^(.+?)\s+to\s+(.+?)" + _BOUNDARY, re.IGNORECASE)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_GEO_PREFIXES = ("the port of ", "port of ", "the state of ", "state of ", "the ", "and ", "in ")


def _strip_geo_prefix(text: str) -> str:
    lower = text.lower()
    for prefix in _GEO_PREFIXES:
        if lower.startswith(prefix):
            return text[len(prefix) :]
    return text


def _remove_span(text: str, start: int, end: int) -> str:
    return text[:start] + text[end:]


def _cleanup(text: str) -> str:
    text = re.sub(r"\s*[,;]+\s*", ", ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip().strip(",;. ")


def _confidence_for_ratio(ratio: float) -> Confidence:
    if ratio >= 0.85:
        return "high"
    if ratio >= 0.65:
        return "medium"
    return "low"


def _best_geo_match(
    text: str,
    lookup: dict[str, str],
    threshold: float = 0.55,
) -> FieldResult | None:
    """Find the best match for *text* in *lookup* using exact then fuzzy matching."""
    raw = text.strip()
    if not raw:
        return None

    stripped = _strip_geo_prefix(raw)
    candidates = {raw.lower().strip(), stripped.lower().strip()} - {""}

    for lower in candidates:
        if lower in lookup:
            return FieldResult(value=lookup[lower], confidence="high", matched_text=raw)

    best_ratio = 0.0
    best_key = ""
    for lower in candidates:
        for key in lookup:
            r = SequenceMatcher(None, lower, key).ratio()
            if r > best_ratio:
                best_ratio = r
                best_key = key

    if best_ratio >= threshold:
        return FieldResult(
            value=lookup[best_key],
            confidence=_confidence_for_ratio(best_ratio),
            matched_text=raw,
        )

    return None


# ---------------------------------------------------------------------------
# Extraction steps
# ---------------------------------------------------------------------------


def _find_scenario(text: str) -> tuple[FieldResult | None, str]:
    for pattern, scenario in _SCENARIO_PATTERNS:
        m = pattern.search(text)
        if m:
            matched = m.group(0)
            confidence: Confidence = "high" if len(matched) > 5 else "medium"
            remaining = _remove_span(text, m.start(), m.end())
            return (
                FieldResult(value=scenario, confidence=confidence, matched_text=matched),
                _cleanup(remaining),
            )
    return None, text


def _find_cargo(text: str) -> tuple[float | None, str]:
    m = _CARGO_RE.search(text)
    if m:
        val = float(m.group(1).replace(",", ""))
        return val, _cleanup(_remove_span(text, m.start(), m.end()))
    return None, text


def _find_hs6(text: str) -> tuple[FieldResult | None, str]:
    m = _HS6_RE.search(text)
    if m:
        return (
            FieldResult(value=m.group(1), confidence="high", matched_text=m.group(1)),
            _cleanup(_remove_span(text, m.start(), m.end())),
        )
    return None, text


def _find_inland_mode(text: str) -> tuple[FieldResult | None, str]:
    for pattern, mode in _INLAND_PATTERNS:
        m = pattern.search(text)
        if m:
            remaining = _cleanup(_remove_span(text, m.start(), m.end()))
            return (
                FieldResult(value=mode, confidence="high", matched_text=m.group(0)),
                remaining,
            )
    return None, text


def _find_modes(text: str) -> tuple[list[str] | None, str]:
    found: list[str] = []
    remaining = text
    for pattern, mode in _MODE_PATTERNS:
        if mode in found:
            continue
        m = pattern.search(remaining)
        if m:
            found.append(mode)
            remaining = _cleanup(_remove_span(remaining, m.start(), m.end()))
    return found if found else None, remaining


def _find_direction(text: str) -> tuple[str | None, str | None]:
    for pattern in (_FROM_TO_RE, _ARROW_RE, _BARE_TO_RE):
        m = pattern.search(text)
        if m:
            return m.group(1).strip(), m.group(2).strip()
    return None, None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def init_parse_query(data: CachedData, country_names: dict[str, str]) -> None:
    """Build lookup tables from cached node data and country names."""
    global _origin_lookup, _dest_lookup

    origins: dict[str, str] = {}
    dests: dict[str, str] = {}

    origin_isos: set[str] = set()
    for _node_id, node in data.nodes.items():
        if node.kind in ("departure_port", "departure_airport", "mexico_plant"):
            origin_isos.add(node.iso3)

    for node_id, node in data.nodes.items():
        if node.kind in ("departure_port", "departure_airport") and node.name:
            origins[node.name.lower()] = node_id

    for iso3 in origin_isos:
        origins[iso3.lower()] = iso3
        name = country_names.get(iso3)
        if name:
            origins[name.lower()] = iso3

    from shockt_api.db import _US_STATE_NAMES

    for name, code in _US_STATE_NAMES.items():
        dests[name] = code
        dests[code.lower()] = code

    for node_id, node in data.nodes.items():
        if node.kind == "eu_seaport":
            if node.name:
                dests[node.name.lower()] = node_id
            dests[node.source_key.lower()] = node_id

    _origin_lookup = origins
    _dest_lookup = dests


def parse_query(text: str) -> ParseQueryResponse:
    """Parse free-form text into route calculator parameters."""
    working = text.strip()
    if not working:
        return ParseQueryResponse(complete=False)

    scenario, working = _find_scenario(working)
    cargo_t, working = _find_cargo(working)
    hs6, working = _find_hs6(working)
    inland_mode, working = _find_inland_mode(working)
    modes, working = _find_modes(working)

    origin_text, dest_text = _find_direction(working)

    origin: FieldResult | None = None
    destination: FieldResult | None = None

    if origin_text and dest_text:
        origin = _best_geo_match(origin_text, _origin_lookup)
        destination = _best_geo_match(dest_text, _dest_lookup)
    else:
        segments = [s.strip() for s in re.split(r"[,;]\s*", working) if s.strip()]
        for seg in segments:
            if len(seg) < 2:
                continue
            o = _best_geo_match(seg, _origin_lookup)
            d = _best_geo_match(seg, _dest_lookup)
            if o and not d and not origin:
                origin = o
            elif d and not o and not destination:
                destination = d
            elif o and d:
                if not origin:
                    origin = o
                elif not destination:
                    destination = d

    complete = (
        origin is not None
        and origin.confidence in ("high", "medium")
        and destination is not None
        and destination.confidence in ("high", "medium")
    )

    return ParseQueryResponse(
        origin=origin,
        destination=destination,
        scenario=scenario,
        cargo_t=cargo_t,
        modes=modes,
        inland_mode=inland_mode,
        hs6=hs6,
        complete=complete,
    )


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------


@router.post("/parse-query")
def post_parse_query(request: ParseQueryRequest) -> ParseQueryResponse:
    return parse_query(request.text)
