"""OpenF1 API client for post-race interval and pit-stop data.

OpenF1 (https://openf1.org) exposes free historical endpoints for every
completed session.  Live-session access requires a paid subscription, so this
module is strictly called in post-race mode (``is_post_race=True`` in
``master_pipeline.py``).

Rate-limiting is handled via ``tenacity`` exponential-backoff retries (3
attempts, 2-30 s).  All network errors are non-fatal: callers should wrap
invocations in ``try/except`` and log a warning on failure rather than
aborting the pipeline.

Endpoints consumed:
    - ``GET /sessions``        — resolve session_key for a given year/round
    - ``GET /intervals``       — per-driver gap-to-leader at every interval
    - ``GET /pit``             — per-driver pit-stop durations per lap
    - ``GET /race_control``    — safety-car / red-flag / VSC messages

Output JSON schemas:

``gap_to_leader_round_N.json``::

    {
      "event": str,
      "year": int,
      "total_laps": int,
      "safety_car_laps": [{"start_lap": int, "end_lap": int, "type": "SC"|"VSC"|"RED"}],
      "drivers": [
        {"driver": str, "team": str, "color": str, "gaps_s": {"1": float, ...}}
      ]
    }

``pit_stops_round_N.json``::

    {
      "event": str,
      "year": int,
      "teams": [
        {
          "team": str,
          "color": str,
          "stops": [
            {"driver": str, "lap": int, "pit_duration_s": float, "stationary_s": float}
          ]
        }
      ]
    }
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any, Final

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from f1_predictions.utils.logging_setup import get_logger

logger: logging.Logger = get_logger(__name__)

_BASE_URL: Final[str] = "https://api.openf1.org/v1"
_TIMEOUT: Final[float] = 20.0  # seconds — conservative for multi-MB payloads
# OpenF1 enforces max 3 requests/second; 0.40s spacing caps throughput at 2.5 req/s.
_MIN_REQUEST_INTERVAL_S: Final[float] = 0.40
_RATE_LIMIT_LOCK = threading.Lock()
_LAST_REQUEST_TS: float = 0.0

# Strict allowlist for official Formula 1 team radio MP3 recordings.
TEAM_RADIO_URL_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"^https://livetiming\.formula1\.com/.+\.mp3$"
)

# Canonical tyre compound colors matching the dashboard TyreStrategy chart.
_COMPOUND_COLORS: Final[dict[str, str]] = {
    "SOFT": "#ef4444",
    "MEDIUM": "#facc15",
    "HARD": "#f8fafc",
    "INTERMEDIATE": "#22c55e",
    "WET": "#3b82f6",
}

# Canonical SC/VSC message prefixes in the OpenF1 race_control stream.
_SC_DEPLOYED = "SAFETY CAR DEPLOYED"
_VSC_DEPLOYED = "VIRTUAL SAFETY CAR DEPLOYED"
_SC_WITHDRAWN = "SAFETY CAR IN THIS LAP"
_VSC_WITHDRAWN = "VIRTUAL SAFETY CAR ENDING"


def _pace_request() -> None:
    """Enforce minimum inter-request spacing to stay under OpenF1's 3 req/s cap."""
    global _LAST_REQUEST_TS
    with _RATE_LIMIT_LOCK:
        now = time.monotonic()
        wait_s = _MIN_REQUEST_INTERVAL_S - (now - _LAST_REQUEST_TS)
        if wait_s > 0:
            time.sleep(wait_s)
        _LAST_REQUEST_TS = time.monotonic()


# ---------------------------------------------------------------------------
# Low-level HTTP helpers
# ---------------------------------------------------------------------------


@retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential(multiplier=1, min=2, max=30),
    reraise=True,
)
def _get(endpoint: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    """Execute a paced GET request against the OpenF1 API.

    Args:
        endpoint: Path component, e.g. ``"/sessions"``.
        params: Query-string parameters dict.

    Returns:
        Parsed JSON response as a list of dicts.

    Raises:
        httpx.HTTPStatusError: On non-2xx responses (after retries).
        httpx.RequestError: On network-level errors (after retries).
    """
    _pace_request()
    url = f"{_BASE_URL}{endpoint}"
    logger.debug("OpenF1 GET %s params=%s", url, params)
    with httpx.Client(timeout=_TIMEOUT) as client:
        resp = client.get(url, params=params)
        if resp.status_code == 429:
            retry_after = resp.headers.get("Retry-After")
            if retry_after and retry_after.isdigit():
                time.sleep(min(float(retry_after), 10.0))
        resp.raise_for_status()
        data = resp.json()
    if not isinstance(data, list):
        logger.warning("OpenF1 %s returned non-list payload: %s", endpoint, type(data))
        return []
    return data


# ---------------------------------------------------------------------------
# Session-key resolution
# ---------------------------------------------------------------------------


def get_session_key(
    year: int,
    round_number: int,
    event_name: str | None = None,
) -> int | None:
    """Resolve the OpenF1 session_key for a race session.

    OpenF1's ``/sessions`` endpoint does not support ``round_number`` as a
    query parameter.  Instead, we fetch all Race sessions for ``year``, filter
    out cancelled meetings (``is_cancelled=True``), sort chronologically by
    ``date_start``, and match either by ``event_name`` keywords (matching
    ``country_name``, ``location``, or ``circuit_short_name``) or by 1-based
    ``round_number`` index.

    Args:
        year: Championship season, e.g. ``2026``.
        round_number: Round number within the season (1-indexed).
        event_name: Optional GP name (e.g. ``"Qatar Grand Prix"``) for exact
            location/country matching when cancelled rounds shift indices.

    Returns:
        Integer ``session_key`` if the session is found, otherwise ``None``.
    """
    logger.info(
        "OpenF1: resolving session_key for %d R%02d (%s)",
        year,
        round_number,
        event_name or "by index",
    )
    try:
        rows = _get(
            "/sessions",
            {"year": year, "session_name": "Race"},
        )
    except Exception as exc:
        logger.warning("OpenF1 session_key lookup failed: %s", exc)
        return None

    active_rows = sorted(
        [r for r in rows if not r.get("is_cancelled", False)],
        key=lambda r: str(r.get("date_start", "")),
    )
    if not active_rows:
        logger.warning("OpenF1: no active Race sessions found for %d", year)
        return None

    matched: dict[str, Any] | None = None
    if event_name:
        ev_lower = event_name.lower()
        for row in active_rows:
            candidates = (
                str(row.get("country_name", "")).lower(),
                str(row.get("location", "")).lower(),
                str(row.get("circuit_short_name", "")).lower(),
            )
            if any(c and c in ev_lower for c in candidates):
                matched = row
                break

    if matched is None and 1 <= round_number <= len(active_rows):
        matched = active_rows[round_number - 1]

    if matched is None:
        logger.warning(
            "OpenF1: no Race session matched for %d R%02d", year, round_number
        )
        return None

    session_key = int(matched["session_key"])
    resolved_loc = str(matched.get("location", matched.get("country_name", "Unknown")))
    logger.info("OpenF1: session_key=%d (%s)", session_key, resolved_loc)
    return session_key


# ---------------------------------------------------------------------------
# Raw data fetchers
# ---------------------------------------------------------------------------


def fetch_intervals(session_key: int) -> list[dict[str, Any]]:
    """Fetch gap-to-leader intervals for a completed race session.

    Args:
        session_key: OpenF1 session identifier (from :func:`get_session_key`).

    Returns:
        List of interval records, each containing at minimum
        ``driver_number``, ``lap_number``, ``gap_to_leader``, and
        ``date`` fields.  Returns an empty list on failure.
    """
    logger.info("OpenF1: fetching intervals for session_key=%d", session_key)
    try:
        rows: list[dict[str, Any]] = _get("/intervals", {"session_key": session_key})
        logger.info("OpenF1: got %d interval records", len(rows))
    except Exception as exc:
        logger.warning("OpenF1 intervals fetch failed: %s", exc)
        return []
    else:
        return rows


def fetch_pit_stops(session_key: int) -> list[dict[str, Any]]:
    """Fetch pit-stop records for a completed race session.

    Args:
        session_key: OpenF1 session identifier.

    Returns:
        List of pit records with ``driver_number``, ``lap_number``,
        ``pit_duration``, and ``date`` fields.  Returns an empty list on
        failure.
    """
    logger.info("OpenF1: fetching pit stops for session_key=%d", session_key)
    try:
        rows: list[dict[str, Any]] = _get("/pit", {"session_key": session_key})
        logger.info("OpenF1: got %d pit records", len(rows))
    except Exception as exc:
        logger.warning("OpenF1 pit fetch failed: %s", exc)
        return []
    else:
        return rows


def fetch_race_control(session_key: int) -> list[dict[str, Any]]:
    """Fetch race-control messages (SC, VSC, red flags) for a session.

    Args:
        session_key: OpenF1 session identifier.

    Returns:
        List of race-control message dicts.  Returns an empty list on failure.
    """
    logger.info("OpenF1: fetching race_control for session_key=%d", session_key)
    try:
        rows: list[dict[str, Any]] = _get("/race_control", {"session_key": session_key})
        logger.info("OpenF1: got %d race_control records", len(rows))
    except Exception as exc:
        logger.warning("OpenF1 race_control fetch failed: %s", exc)
        return []
    else:
        return rows


def fetch_stints(session_key: int) -> list[dict[str, Any]]:
    """Fetch tyre stint records for a completed session."""
    logger.info("OpenF1: fetching stints for session_key=%d", session_key)
    try:
        rows: list[dict[str, Any]] = _get("/stints", {"session_key": session_key})
        logger.info("OpenF1: got %d stint records", len(rows))
    except Exception as exc:
        logger.warning("OpenF1 stints fetch failed: %s", exc)
        return []
    else:
        return rows


def fetch_weather(session_key: int) -> list[dict[str, Any]]:
    """Fetch meteorological telemetry samples for a completed session."""
    logger.info("OpenF1: fetching weather for session_key=%d", session_key)
    try:
        rows: list[dict[str, Any]] = _get("/weather", {"session_key": session_key})
        logger.info("OpenF1: got %d weather records", len(rows))
    except Exception as exc:
        logger.warning("OpenF1 weather fetch failed: %s", exc)
        return []
    else:
        return rows


def fetch_overtakes(session_key: int) -> list[dict[str, Any]]:
    """Fetch on-track overtaking events for a completed race session."""
    logger.info("OpenF1: fetching overtakes for session_key=%d", session_key)
    try:
        rows: list[dict[str, Any]] = _get("/overtakes", {"session_key": session_key})
        logger.info("OpenF1: got %d overtake records", len(rows))
    except Exception as exc:
        logger.warning("OpenF1 overtakes fetch failed: %s", exc)
        return []
    else:
        return rows


def fetch_team_radio(session_key: int) -> list[dict[str, Any]]:
    """Fetch pit-wall team radio audio clip metadata for a completed session."""
    logger.info("OpenF1: fetching team_radio for session_key=%d", session_key)
    try:
        rows: list[dict[str, Any]] = _get("/team_radio", {"session_key": session_key})
        logger.info("OpenF1: got %d team_radio records", len(rows))
    except Exception as exc:
        logger.warning("OpenF1 team_radio fetch failed: %s", exc)
        return []
    else:
        return rows


def fetch_laps(
    session_key: int, driver_number: int | None = None
) -> list[dict[str, Any]]:
    """Fetch lap timing rows for a session (optionally filtered by driver)."""
    params: dict[str, Any] = {"session_key": session_key}
    if driver_number is not None:
        params["driver_number"] = driver_number
    try:
        rows: list[dict[str, Any]] = _get("/laps", params)
    except Exception as exc:
        logger.warning("OpenF1 laps fetch failed: %s", exc)
        return []
    else:
        return rows


def fetch_car_data(
    session_key: int,
    driver_number: int,
    date_start: str,
    date_end: str,
) -> list[dict[str, Any]]:
    """Fetch high-frequency car telemetry bounded to a single lap time window."""
    params: dict[str, Any] = {
        "session_key": session_key,
        "driver_number": driver_number,
        "date>": date_start,
        "date<": date_end,
    }
    try:
        rows: list[dict[str, Any]] = _get("/car_data", params)
    except Exception as exc:
        logger.warning("OpenF1 car_data fetch failed (drv=%d): %s", driver_number, exc)
        return []
    else:
        return rows


def fetch_location(
    session_key: int,
    driver_number: int,
    date_start: str,
    date_end: str,
) -> list[dict[str, Any]]:
    """Fetch X/Y/Z car GPS coordinates bounded to a single lap time window."""
    params: dict[str, Any] = {
        "session_key": session_key,
        "driver_number": driver_number,
        "date>": date_start,
        "date<": date_end,
    }
    try:
        rows: list[dict[str, Any]] = _get("/location", params)
    except Exception as exc:
        logger.warning("OpenF1 location fetch failed (drv=%d): %s", driver_number, exc)
        return []
    else:
        return rows


# ---------------------------------------------------------------------------


def _driver_abbr_from_number(
    driver_number: int | str, drivers_meta: list[dict[str, Any]]
) -> str:
    """Return the 3-letter driver abbreviation for a given driver number.

    Falls back to the stringified driver number when no metadata is available.

    Args:
        driver_number: Numeric car number.
        drivers_meta: OpenF1 ``/drivers`` rows for the same session.

    Returns:
        Three-letter abbreviation string or stringified number as fallback.
    """
    num_str = str(driver_number)
    for d in drivers_meta:
        if str(d.get("driver_number")) == num_str:
            return str(d.get("name_acronym", num_str))
    return num_str


# ---------------------------------------------------------------------------
# Artifact builders
# ---------------------------------------------------------------------------

# Team colors mirror TEAM_COLORS in master_pipeline.py.
_TEAM_COLORS: dict[str, str] = {
    "Mercedes": "#27F4D2",
    "Red Bull Racing": "#3671C6",
    "Ferrari": "#E8002D",
    "McLaren": "#FF8000",
    "Aston Martin": "#229971",
    "Alpine": "#0093CC",
    "Williams": "#64C4FF",
    "Racing Bulls": "#6692FF",
    "Sauber": "#52E252",
    "Kick Sauber": "#52E252",
    "Haas": "#B6BABD",
    "Haas F1 Team": "#B6BABD",
    "Audi": "#f50531",
    "Cadillac": "#FFD700",
}

_DRIVER_TEAMS: dict[str, str] = {
    "NOR": "McLaren",
    "PIA": "McLaren",
    "LEC": "Ferrari",
    "HAM": "Ferrari",
    "VER": "Red Bull Racing",
    "HAD": "Red Bull Racing",
    "RUS": "Mercedes",
    "ANT": "Mercedes",
    "ALO": "Aston Martin",
    "STR": "Aston Martin",
    "GAS": "Alpine",
    "COL": "Alpine",
    "SAI": "Williams",
    "ALB": "Williams",
    "LAW": "Racing Bulls",
    "LIN": "Racing Bulls",
    "HUL": "Sauber",
    "BOR": "Sauber",
    "OCO": "Haas",
    "BEA": "Haas",
}

_DEFAULT_COLOR = "#888888"


def _team_color(team: str) -> str:
    return _TEAM_COLORS.get(team, _DEFAULT_COLOR)


def build_gap_to_leader(
    intervals: list[dict[str, Any]],
    race_control: list[dict[str, Any]],
    drivers_meta: list[dict[str, Any]],
    event_name: str,
    year: int,
) -> dict[str, Any]:
    """Transform raw OpenF1 intervals into the gap-to-leader artifact schema.

    Groups intervals by driver and lap number, extracts the last recorded
    gap per driver per lap (accounting for the fact that OpenF1 emits
    multiple interval readings within a single lap), and parses
    race-control messages to annotate Safety Car and VSC deployment windows.

    Args:
        intervals: Raw rows from :func:`fetch_intervals`.
        race_control: Raw rows from :func:`fetch_race_control`.
        drivers_meta: Raw rows from the OpenF1 ``/drivers`` endpoint (can be
            an empty list; abbreviations fall back to driver numbers).
        event_name: Human-readable event name, e.g. ``"Qatar Grand Prix"``.
        year: Championship season.

    Returns:
        Dictionary matching the ``gap_to_leader_round_N.json`` schema.
    """
    # ── 1. Build per-driver, per-lap gap map ─────────────────────────────────
    # OpenF1 uses driver_number (int).  We key by abbreviation for the UI.
    # {abbr: {lap: last_gap_s}}
    driver_gaps: dict[str, dict[int, float]] = defaultdict(dict)

    for row in intervals:
        lap = row.get("lap_number")
        gap_raw = row.get("gap_to_leader")
        drv_num = row.get("driver_number")
        if lap is None or gap_raw is None or drv_num is None:
            continue

        # gap_to_leader is a string like "+1.234" or "LAP" (lapped) or None.
        try:
            gap_s = float(str(gap_raw).lstrip("+"))
        except ValueError:
            gap_s = 999.0  # lapped drivers shown as large gap

        abbr = _driver_abbr_from_number(drv_num, drivers_meta)
        driver_gaps[abbr][int(lap)] = gap_s

    # ── 2. Parse SC / VSC windows from race_control ───────────────────────────
    safety_car_laps: list[dict[str, Any]] = []
    current_sc: dict[str, Any] | None = None

    for msg in sorted(race_control, key=lambda m: m.get("date", "")):
        message: str = str(msg.get("message", "")).upper()
        rc_lap: int | None = msg.get("lap_number")

        # Check VSC before SC because "SAFETY CAR DEPLOYED" is a substring of
        # "VIRTUAL SAFETY CAR DEPLOYED".
        if _VSC_DEPLOYED in message and rc_lap is not None:
            current_sc = {"start_lap": rc_lap, "end_lap": rc_lap, "type": "VSC"}
        elif _SC_DEPLOYED in message and rc_lap is not None:
            current_sc = {"start_lap": rc_lap, "end_lap": rc_lap, "type": "SC"}
        elif "RED FLAG" in message and rc_lap is not None:
            safety_car_laps.append(
                {"start_lap": rc_lap, "end_lap": rc_lap, "type": "RED"}
            )
        elif (
            (_SC_WITHDRAWN in message or _VSC_WITHDRAWN in message)
            and rc_lap is not None
            and current_sc is not None
        ):
            current_sc["end_lap"] = rc_lap
            safety_car_laps.append(current_sc)
            current_sc = None

    # Close any SC/VSC that was never formally withdrawn (edge case)
    if current_sc is not None:
        safety_car_laps.append(current_sc)

    # ── 3. Determine total laps ───────────────────────────────────────────────
    all_laps: list[int] = []
    for laps in driver_gaps.values():
        all_laps.extend(laps.keys())
    total_laps: int = max(all_laps, default=0)

    # ── 4. Assemble driver entries ────────────────────────────────────────────
    drivers_out: list[dict[str, Any]] = []
    for abbr, laps_dict in sorted(driver_gaps.items()):
        team = _DRIVER_TEAMS.get(abbr, "Unknown")
        drivers_out.append(
            {
                "driver": abbr,
                "team": team,
                "color": _team_color(team),
                # Stringify lap keys for JSON compatibility
                "gaps_s": {str(k): v for k, v in sorted(laps_dict.items())},
            }
        )

    logger.info(
        "build_gap_to_leader: %d drivers, %d laps, %d SC windows",
        len(drivers_out),
        total_laps,
        len(safety_car_laps),
    )

    return {
        "event": event_name,
        "year": year,
        "total_laps": total_laps,
        "safety_car_laps": safety_car_laps,
        "drivers": drivers_out,
    }


def build_pit_stop_efficiency(
    pit_stops: list[dict[str, Any]],
    drivers_meta: list[dict[str, Any]],
    event_name: str,
    year: int,
) -> dict[str, Any]:
    """Transform raw OpenF1 pit records into the pit-stop efficiency artifact.

    OpenF1's ``pit_duration`` represents the full pit-lane transit time (entry
    to exit).  OpenF1 does not separately expose stationary time in the free
    tier, so ``stationary_s`` is approximated as ``pit_duration - 18.0``.
    18 s is the empirical F1 pit-lane entry/exit transit median across
    permanent circuits; teams use this same approximation for broadcast
    "stationary time" graphics.  Values clamped to [0, pit_duration].

    Args:
        pit_stops: Raw rows from :func:`fetch_pit_stops`.
        drivers_meta: Raw rows from the OpenF1 ``/drivers`` endpoint.
        event_name: Human-readable event name.
        year: Championship season.

    Returns:
        Dictionary matching the ``pit_stops_round_N.json`` schema.
    """
    transit_estimate_s = 18.0  # see docstring rationale

    # {team: [stop, ...]}
    team_stops: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for row in pit_stops:
        drv_num = row.get("driver_number")
        lap = row.get("lap_number")
        duration_raw = row.get("pit_duration")
        if drv_num is None or lap is None or duration_raw is None:
            continue

        try:
            pit_duration_s = float(duration_raw)
        except (TypeError, ValueError):
            continue

        abbr = _driver_abbr_from_number(drv_num, drivers_meta)
        team = _DRIVER_TEAMS.get(abbr, "Unknown")
        stationary_s = max(0.0, pit_duration_s - transit_estimate_s)

        team_stops[team].append(
            {
                "driver": abbr,
                "lap": int(lap),
                "pit_duration_s": round(pit_duration_s, 3),
                "stationary_s": round(stationary_s, 3),
            }
        )

    teams_out: list[dict[str, Any]] = [
        {
            "team": team,
            "color": _team_color(team),
            "stops": sorted(stops, key=lambda s: (s["driver"], s["lap"])),
        }
        for team, stops in sorted(team_stops.items())
    ]

    logger.info(
        "build_pit_stop_efficiency: %d teams, %d total stops",
        len(teams_out),
        sum(len(t["stops"]) for t in teams_out),
    )

    return {"event": event_name, "year": year, "teams": teams_out}


def _driver_info_from_meta(
    driver_number: int | str, drivers_meta: list[dict[str, Any]]
) -> tuple[str, str, str, str]:
    """Resolve ``(abbr, full_name, team, hex_color)`` from OpenF1 ``/drivers``."""
    num_str = str(driver_number)
    for row in drivers_meta:
        if str(row.get("driver_number")) == num_str:
            abbr = str(row.get("name_acronym") or num_str).strip()
            full_name = str(row.get("full_name") or abbr).strip().title()
            team = str(
                row.get("team_name") or _DRIVER_TEAMS.get(abbr, "Unknown")
            ).strip()
            raw_hex = str(row.get("team_colour") or "").strip().lstrip("#")
            color = f"#{raw_hex}" if len(raw_hex) == 6 else _team_color(team)
            return abbr, full_name, team, color
    abbr = num_str
    team = _DRIVER_TEAMS.get(abbr, "Unknown")
    return abbr, abbr, team, _team_color(team)


def build_stints_tyre_fallback(
    stints: list[dict[str, Any]],
    drivers_meta: list[dict[str, Any]],
    event_name: str,
    year: int,
) -> dict[str, Any]:
    """Build a ``tyre_intelligence_round_N.json`` payload from OpenF1 ``/stints``.

    Used as a resilience fallback when FastF1 lap/compound data is unavailable.
    """
    per_driver: dict[str, dict[str, Any]] = {}
    max_lap = 0

    for row in sorted(
        stints,
        key=lambda r: (str(r.get("driver_number")), int(r.get("stint_number") or 0)),
    ):
        drv_num = row.get("driver_number")
        lap_start = row.get("lap_start")
        lap_end = row.get("lap_end")
        if drv_num is None or lap_start is None or lap_end is None:
            continue
        start_i = int(lap_start)
        end_i = int(lap_end)
        laps_count = max(1, end_i - start_i + 1)
        max_lap = max(max_lap, end_i)

        abbr, full_name, team, _ = _driver_info_from_meta(drv_num, drivers_meta)
        compound = str(row.get("compound") or "UNKNOWN").upper()
        entry = per_driver.setdefault(
            abbr,
            {"driver": abbr, "fullName": full_name, "team": team, "stints": []},
        )
        entry["stints"].append(
            {
                "stint": int(row.get("stint_number") or len(entry["stints"]) + 1),
                "compound": compound,
                "laps": laps_count,
                "color": _COMPOUND_COLORS.get(compound, _DEFAULT_COLOR),
            }
        )

    drivers_out = sorted(per_driver.values(), key=lambda d: str(d["driver"]))
    return {
        "gp": event_name,
        "year": year,
        "total_laps": max_lap,
        "winning_strategy": "OpenF1 Stint Fallback",
        "avg_pit_stop": "N/A",
        "weather_intelligence": None,
        "proven_strategy_insight": (
            f"Tyre stint allocation reconstructed from OpenF1 /v1/stints "
            f"({len(drivers_out)} drivers, {max_lap} laps)."
        ),
        "source": "openf1_stints_fallback",
        "drivers": drivers_out,
    }


def build_weather_fallback(
    weather_rows: list[dict[str, Any]],
    event_name: str,
    year: int,
    target_date: str | None = None,
) -> dict[str, Any]:
    """Aggregate OpenF1 ``/weather`` into ``weather_intelligence_round_N.json``."""
    air_temps: list[float] = []
    track_temps: list[float] = []
    humidities: list[float] = []
    wind_speeds: list[float] = []
    rain_flags: list[int] = []

    for row in weather_rows:
        if isinstance(row.get("air_temperature"), (int, float)):
            air_temps.append(float(row["air_temperature"]))
        if isinstance(row.get("track_temperature"), (int, float)):
            track_temps.append(float(row["track_temperature"]))
        if isinstance(row.get("humidity"), (int, float)):
            humidities.append(float(row["humidity"]))
        if isinstance(row.get("wind_speed"), (int, float)):
            wind_speeds.append(float(row["wind_speed"]))
        if row.get("rainfall") is not None:
            rain_flags.append(1 if int(row["rainfall"]) > 0 else 0)

    avg_air = round(sum(air_temps) / len(air_temps), 1) if air_temps else None
    avg_track = round(sum(track_temps) / len(track_temps), 1) if track_temps else None
    avg_hum = round(sum(humidities) / len(humidities), 1) if humidities else None
    avg_wind = round(sum(wind_speeds) / len(wind_speeds), 1) if wind_speeds else None
    rain_pct = (
        round((sum(rain_flags) / len(rain_flags)) * 100.0, 1) if rain_flags else 0.0
    )
    risk = "high" if rain_pct >= 25.0 else ("medium" if rain_pct > 0.0 else "low")

    return {
        "provider": "openf1_weather",
        "event_name": event_name,
        "year": year,
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "target_date": target_date,
        "race_day": {
            "air_temp_c": avg_air,
            "track_temp_c": avg_track,
            "humidity_pct": avg_hum,
            "wind_speed_ms": avg_wind,
            "samples": len(weather_rows),
        },
        "forecast_days": [],
        "rain_probability": rain_pct,
        "risk_level": risk,
        "confidence": "measured_post_race",
        "summary": (
            f"Measured OpenF1 race conditions for {event_name}: "
            f"Air {avg_air}°C, Track {avg_track}°C, Humidity {avg_hum}%, "
            f"Wind {avg_wind} m/s, Rain samples {rain_pct}%."
        ),
        "warnings": [],
    }


def build_overtakes_racecraft(
    overtakes: list[dict[str, Any]],
    drivers_meta: list[dict[str, Any]],
    event_name: str,
    year: int,
    round_number: int,
) -> dict[str, Any]:
    """Transform OpenF1 ``/overtakes`` into ``overtakes_round_N.json``."""
    made: dict[str, int] = defaultdict(int)
    lost: dict[str, int] = defaultdict(int)
    duels: dict[tuple[str, str], int] = defaultdict(int)
    meta_by_abbr: dict[str, tuple[str, str]] = {}

    valid_total = 0
    for row in overtakes:
        atk_num = row.get("overtaking_driver_number")
        def_num = row.get("overtaken_driver_number")
        if atk_num is None or def_num is None:
            continue
        atk_abbr, _, atk_team, atk_color = _driver_info_from_meta(atk_num, drivers_meta)
        def_abbr, _, def_team, def_color = _driver_info_from_meta(def_num, drivers_meta)
        meta_by_abbr[atk_abbr] = (atk_team, atk_color)
        meta_by_abbr[def_abbr] = (def_team, def_color)

        made[atk_abbr] += 1
        lost[def_abbr] += 1
        duels[(atk_abbr, def_abbr)] += 1
        valid_total += 1

    all_abbrs = sorted(
        set(made.keys()) | set(lost.keys()),
        key=lambda a: (-(made[a] - lost[a]), -made[a], a),
    )
    drivers_out = [
        {
            "driver": abbr,
            "team": meta_by_abbr[abbr][0],
            "color": meta_by_abbr[abbr][1],
            "overtakes_made": made[abbr],
            "times_overtaken": lost[abbr],
            "net_overtakes": made[abbr] - lost[abbr],
        }
        for abbr in all_abbrs
    ]

    top_duels = [
        {"attacker": atk, "defender": dfn, "passes": count}
        for (atk, dfn), count in sorted(
            duels.items(), key=lambda kv: (-kv[1], kv[0][0], kv[0][1])
        )[:10]
    ]

    return {
        "event": event_name,
        "year": year,
        "round": round_number,
        "total_overtakes": valid_total,
        "drivers": drivers_out,
        "top_duels": top_duels,
    }


def _match_lap_for_timestamp(
    iso_ts: str, driver_laps: list[tuple[str, int]]
) -> int | None:
    """Return the latest lap number whose ``date_start <= iso_ts``."""
    matched: int | None = None
    for lap_start, lap_num in driver_laps:
        if lap_start <= iso_ts:
            matched = lap_num
        else:
            break
    return matched


def build_team_radio(
    radio_rows: list[dict[str, Any]],
    drivers_meta: list[dict[str, Any]],
    laps_rows: list[dict[str, Any]],
    event_name: str,
    year: int,
    round_number: int,
) -> dict[str, Any]:
    """Transform OpenF1 ``/team_radio`` into ``team_radio_round_N.json``.

    Enforces a strict allowlist on ``recording_url`` so only official
    ``https://livetiming.formula1.com/.../*.mp3`` audio clips are published.
    """
    laps_by_drv: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for lap in laps_rows:
        drv = lap.get("driver_number")
        ts = lap.get("date_start")
        lap_num = lap.get("lap_number")
        if drv is not None and isinstance(ts, str) and lap_num is not None:
            laps_by_drv[str(drv)].append((ts, int(lap_num)))
    for drv_key in laps_by_drv:
        laps_by_drv[drv_key].sort(key=lambda pair: pair[0])

    clips: list[dict[str, Any]] = []
    for row in sorted(radio_rows, key=lambda r: str(r.get("date") or "")):
        drv_num = row.get("driver_number")
        ts = str(row.get("date") or "").strip()
        url = str(row.get("recording_url") or "").strip()
        if drv_num is None or not ts or not TEAM_RADIO_URL_PATTERN.match(url):
            continue
        abbr, full_name, team, color = _driver_info_from_meta(drv_num, drivers_meta)
        lap_num = _match_lap_for_timestamp(ts, laps_by_drv.get(str(drv_num), []))
        clips.append(
            {
                "driver": abbr,
                "full_name": full_name,
                "team": team,
                "color": color,
                "date": ts,
                "lap": lap_num,
                "recording_url": url,
            }
        )

    return {
        "event": event_name,
        "year": year,
        "round": round_number,
        "clip_count": len(clips),
        "clips": clips,
    }
