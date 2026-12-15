"""FastF1 telemetry & TUM Racetrack Database geometry client.

Combines two complementary data sources to power the ``TelemetryAndTrackMap``
dashboard component:

1. **TUM Racetrack Database** (https://github.com/TUMFTM/racetrack-database):
   Provides surveyed circuit centerlines and track widths (``x_m, y_m,
   w_tr_right_m, w_tr_left_m``) in meters.  Fetched over HTTP on demand with
   ``tenacity`` retries.  When a 2026 calendar circuit is absent from the TUM
   repository (e.g. brand-new street circuits), the module falls back cleanly
   to FastF1 GPS coordinates from the fastest race lap.

2. **FastF1 Car Telemetry** (post-race only):
   Extracts the fastest lap telemetry (Speed, Throttle, Brake, nGear, X, Y)
   for up to the top-N classified drivers, resampled onto a uniform
   distance grid (``_RESAMPLE_POINTS = 120``) so the resulting JSON artifact
   stays compact (< 30 KB per round) for Next.js static site generation.

All network and FastF1 telemetry calls are non-fatal; failures are logged as
warnings and degrade gracefully so the core race pipeline never aborts.
"""

from __future__ import annotations

import csv
import io
import logging
import math
import unicodedata
from datetime import datetime, timedelta
from typing import Any, Protocol

import httpx
import numpy as np
import pandas as pd
from tenacity import retry, stop_after_attempt, wait_exponential

from f1_predictions.utils.logging_setup import get_logger

logger: logging.Logger = get_logger(__name__)

_TUM_BASE_URL = (
    "https://raw.githubusercontent.com/TUMFTM/racetrack-database/master/tracks"
)
_TIMEOUT = 15.0

# Number of uniform distance samples per driver lap (~25 KB JSON for 5 drivers).
_RESAMPLE_POINTS = 120

# Number of top classified drivers to include in the telemetry comparison.
_MAX_TELEMETRY_DRIVERS = 5

# Number of centerline points to emit for the SVG track map.
_MAX_TRACK_POINTS = 180

# Map F1 event names / keywords to TUM Racetrack DB CSV filenames (without .csv).
_EVENT_TO_TUM_TRACK: dict[str, str] = {
    "australia": "Melbourne",
    "melbourne": "Melbourne",
    "china": "Shanghai",
    "chinese": "Shanghai",
    "shanghai": "Shanghai",
    "japan": "Suzuka",
    "suzuka": "Suzuka",
    "bahrain": "Sakhir",
    "sakhir": "Sakhir",
    "saudi": "Jeddah",
    "jeddah": "Jeddah",
    "miami": "Miami",
    "emilia": "Imola",
    "imola": "Imola",
    "monaco": "MonteCarlo",
    "spain": "Catalunya",
    "spanish": "Madrid",
    "barcelona": "Catalunya",
    "catalunya": "Catalunya",
    "canada": "Montreal",
    "canadian": "Montreal",
    "montreal": "Montreal",
    "austria": "Spielberg",
    "spielberg": "Spielberg",
    "britain": "Silverstone",
    "british": "Silverstone",
    "silverstone": "Silverstone",
    "hungary": "Budapest",
    "hungarian": "Budapest",
    "hungaroring": "Budapest",
    "belgium": "Spa",
    "belgian": "Spa",
    "netherlands": "Zandvoort",
    "dutch": "Zandvoort",
    "zandvoort": "Zandvoort",
    "italy": "Monza",
    "italian": "Monza",
    "monza": "Monza",
    "azerbaijan": "Baku",
    "baku": "Baku",
    "singapore": "MarinaBay",
    "united states": "Austin",
    "austin": "Austin",
    "mexico": "MexicoCity",
    "sao paulo": "SaoPaulo",
    "brazil": "SaoPaulo",
    "interlagos": "SaoPaulo",
    "las vegas": "LasVegas",
    "qatar": "Losail",
    "abu dhabi": "YasMarina",
    "yas marina": "YasMarina",
}

_TEAM_COLORS: dict[str, str] = {
    "Mercedes": "#27F4D2",
    "Red Bull Racing": "#3671C6",
    "Red Bull": "#3671C6",
    "Ferrari": "#E8002D",
    "McLaren": "#FF8000",
    "Aston Martin": "#229971",
    "Alpine": "#0093CC",
    "Williams": "#64C4FF",
    "Racing Bulls": "#6692FF",
    "RB": "#6692FF",
    "Sauber": "#52E252",
    "Kick Sauber": "#52E252",
    "Haas": "#B6BABD",
    "Haas F1 Team": "#B6BABD",
    "Audi": "#f50531",
    "Cadillac": "#FFD700",
}

_DEFAULT_COLOR = "#888888"


def resolve_tum_track_name(event_name: str) -> str | None:
    """Resolve an F1 Grand Prix event name to a TUM Racetrack DB track filename.

    Args:
        event_name: Official event name, e.g. ``"Italian Grand Prix"``.

    Returns:
        Track filename stem (e.g. ``"Monza"``) or ``None`` if no match exists.
    """
    # Strip accents so "São Paulo" matches the ASCII "sao paulo" keyword.
    normalized = (
        unicodedata.normalize("NFKD", event_name)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )
    for keyword, tum_name in _EVENT_TO_TUM_TRACK.items():
        if keyword in normalized:
            return tum_name
    return None


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=20),
    reraise=True,
)
def _fetch_text(url: str) -> str:
    """Execute a GET request and return the UTF-8 response text."""
    with httpx.Client(timeout=_TIMEOUT) as client:
        resp = client.get(url)
        resp.raise_for_status()
        return resp.text


def _normalize_xy(
    xs: list[float], ys: list[float]
) -> tuple[list[float], list[float], float, float, float, float]:
    """Normalize raw (x, y) coordinates into a [0.05, 0.95] aspect-preserving box.

    Preserving aspect ratio ensures circuits do not appear stretched in SVG
    containers.  Returns normalized x/y lists plus bounding parameters so
    driver telemetry (X, Y) can be projected onto the exact same frame.
    """
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    span = max(max_x - min_x, max_y - min_y, 1e-6)
    pad_x = (span - (max_x - min_x)) / 2.0
    pad_y = (span - (max_y - min_y)) / 2.0

    norm_x = [round(0.05 + 0.90 * ((x - min_x + pad_x) / span), 4) for x in xs]
    # Flip Y so north/top in track coordinates matches SVG top-down Y axis.
    norm_y = [round(0.95 - 0.90 * ((y - min_y + pad_y) / span), 4) for y in ys]
    return norm_x, norm_y, min_x, min_y, pad_x, pad_y


def _downsample_indices(n_total: int, n_target: int) -> list[int]:
    """Return evenly spaced integer indices from ``[0, n_total - 1]``."""
    if n_total <= n_target:
        return list(range(n_total))
    return [round(float(i)) for i in np.linspace(0, n_total - 1, n_target)]


def parse_tum_track_csv(csv_text: str) -> dict[str, Any] | None:
    """Parse TUM Racetrack Database CSV text into normalized centerline points.

    Args:
        csv_text: Raw CSV content from TUMFTM/racetrack-database.

    Returns:
        Dictionary with ``track_points`` and ``track_length_m``, or ``None``
        if the CSV cannot be parsed or has fewer than 10 points.
    """
    xs: list[float] = []
    ys: list[float] = []
    w_right: list[float] = []
    w_left: list[float] = []

    reader = csv.reader(io.StringIO(csv_text))
    for row in reader:
        if not row or row[0].strip().startswith("#"):
            continue
        if len(row) < 2:
            continue
        try:
            x = float(row[0].strip())
            y = float(row[1].strip())
            wr = float(row[2].strip()) if len(row) > 2 else 6.0
            wl = float(row[3].strip()) if len(row) > 3 else 6.0
        except ValueError:
            continue
        xs.append(x)
        ys.append(y)
        w_right.append(wr)
        w_left.append(wl)

    if len(xs) < 10:
        return None

    # Compute closed-loop track length in meters.
    length_m = 0.0
    for i in range(len(xs)):
        j = (i + 1) % len(xs)
        length_m += math.hypot(xs[j] - xs[i], ys[j] - ys[i])

    norm_x, norm_y, *_ = _normalize_xy(xs, ys)
    indices = _downsample_indices(len(xs), _MAX_TRACK_POINTS)

    track_points = [
        {
            "x": norm_x[idx],
            "y": norm_y[idx],
            "w_left": round(w_left[idx], 2),
            "w_right": round(w_right[idx], 2),
        }
        for idx in indices
    ]

    return {
        "track_points": track_points,
        "track_length_m": round(length_m, 1),
    }


def fetch_tum_track_geometry(event_name: str) -> dict[str, Any] | None:
    """Fetch and parse circuit geometry from TUM Racetrack Database.

    Args:
        event_name: Official GP name, e.g. ``"Italian Grand Prix"``.

    Returns:
        Parsed geometry dict with ``track_name``, ``track_points``, and
        ``track_length_m``, or ``None`` if unavailable.
    """
    track_name = resolve_tum_track_name(event_name)
    if track_name is None:
        logger.info("TUM Racetrack DB: no mapping for event '%s'", event_name)
        return None

    url = f"{_TUM_BASE_URL}/{track_name}.csv"
    logger.info("TUM Racetrack DB: fetching %s", url)
    try:
        csv_text = _fetch_text(url)
        parsed = parse_tum_track_csv(csv_text)
        if parsed is None:
            logger.warning("TUM Racetrack DB: invalid CSV for '%s'", track_name)
            return None
        parsed["track_name"] = track_name
    except Exception as exc:
        logger.warning("TUM Racetrack DB fetch failed for '%s': %s", track_name, exc)
        return None
    else:
        return parsed


class _LapProtocol(Protocol):
    """Minimal structural protocol for a FastF1 Lap Series."""

    @property
    def empty(self) -> bool: ...

    def get(self, key: str, default: object = None) -> object: ...

    def get_telemetry(self) -> _TelemetryProtocol: ...

    def get_car_data(self) -> _TelemetryProtocol: ...


class _TelemetryProtocol(Protocol):
    """Minimal structural protocol for a FastF1 Telemetry DataFrame."""

    def add_distance(self) -> pd.DataFrame: ...


class _LapsProtocol(Protocol):
    """Minimal structural protocol for a FastF1 Laps DataFrame."""

    @property
    def empty(self) -> bool: ...

    def pick_drivers(self, identifiers: str) -> _LapsProtocol: ...

    def pick_fastest(self) -> _LapProtocol | None: ...


class _SessionProtocol(Protocol):
    """Minimal structural protocol for a FastF1 Session object."""

    @property
    def results(self) -> pd.DataFrame: ...

    @property
    def laps(self) -> _LapsProtocol: ...

    @property
    def car_data(self) -> dict[str, Any]: ...

    def load(
        self,
        *,
        laps: bool = ...,
        telemetry: bool = ...,
        weather: bool = ...,
        messages: bool = ...,
    ) -> None: ...


def _resample_lap_telemetry(
    tel_df: pd.DataFrame,
    n_points: int = _RESAMPLE_POINTS,
    reference: tuple[list[float], list[float], list[float]] | None = None,
) -> tuple[list[dict[str, Any]], float, float, float, list[float], list[float]]:
    """Resample a FastF1 telemetry DataFrame onto a uniform distance grid.

    Args:
        tel_df: Telemetry frame with ``Distance``, ``Speed``, ``Throttle``,
            ``Brake`` and ``nGear`` columns. ``X``/``Y`` are optional.
        n_points: Number of uniform distance samples to emit.
        reference: Optional ``(distance, x, y)`` track path used to fill
            ``x``/``y`` when the lap frame has no GPS columns. This happens
            when FastF1 position data is incomplete (Monaco 2026), so the
            circuit outline is borrowed from a session with full GPS.

    Returns:
        Tuple of ``(samples, max_speed_kmh, full_throttle_pct,
        heavy_braking_pct, raw_xs, raw_ys)``.
    """
    dist = tel_df["Distance"].to_numpy(dtype=float)
    speed = tel_df["Speed"].to_numpy(dtype=float)
    throttle = tel_df["Throttle"].to_numpy(dtype=float)
    brake = tel_df["Brake"].to_numpy(dtype=float)
    gear = tel_df["nGear"].to_numpy(dtype=float)

    has_xy = "X" in tel_df.columns and "Y" in tel_df.columns
    raw_xs: list[float] = tel_df["X"].to_numpy(dtype=float).tolist() if has_xy else []
    raw_ys: list[float] = tel_df["Y"].to_numpy(dtype=float).tolist() if has_xy else []

    max_dist = float(np.nanmax(dist)) if len(dist) > 0 else 0.0
    if max_dist <= 0.0 or len(dist) < 5:
        return [], 0.0, 0.0, 0.0, [], []

    grid = np.linspace(0.0, max_dist, n_points)
    s_grid = np.interp(grid, dist, speed)
    t_grid = np.interp(grid, dist, throttle)
    b_grid = np.interp(grid, dist, brake)
    g_grid = np.rint(np.interp(grid, dist, gear)).astype(int)

    if has_xy and len(raw_xs) == len(dist):
        x_arr = np.interp(grid, dist, np.asarray(raw_xs, dtype=float))
        y_arr = np.interp(grid, dist, np.asarray(raw_ys, dtype=float))
        norm_x, norm_y, *_ = _normalize_xy(x_arr.tolist(), y_arr.tolist())
    elif reference is not None:
        ref_dist, ref_x, ref_y = reference
        ref_dist_arr = np.asarray(ref_dist, dtype=float)
        x_arr = np.interp(grid, ref_dist_arr, np.asarray(ref_x, dtype=float))
        y_arr = np.interp(grid, ref_dist_arr, np.asarray(ref_y, dtype=float))
        norm_x, norm_y, *_ = _normalize_xy(x_arr.tolist(), y_arr.tolist())
    else:
        norm_x = [0.0] * n_points
        norm_y = [0.0] * n_points

    samples: list[dict[str, Any]] = []
    for i in range(n_points):
        samples.append(
            {
                "d": round(float(grid[i]), 1),
                "s": round(float(s_grid[i]), 1),
                "t": round(float(np.clip(t_grid[i], 0.0, 100.0))),
                "b": 1 if b_grid[i] >= 0.5 else 0,
                "g": int(np.clip(g_grid[i], 0, 8)),
                "x": norm_x[i],
                "y": norm_y[i],
            }
        )

    max_speed = round(float(np.nanmax(speed)), 1)
    full_throttle_pct = round(float(np.mean(throttle >= 98.0) * 100.0), 1)
    heavy_braking_pct = round(float(np.mean(brake >= 0.5) * 100.0), 1)
    return samples, max_speed, full_throttle_pct, heavy_braking_pct, raw_xs, raw_ys


def _load_reference_track_path(
    year: int, round_number: int
) -> tuple[list[float], list[float], list[float]] | None:
    """Load a complete GPS track path from a session with full position data.

    Race position data can be truncated (Monaco 2026 stops before the race),
    which breaks ``Lap.get_telemetry()`` and leaves the track map empty.
    Qualifying usually has complete GPS, so its fastest lap provides a static
    circuit outline and a distance→(x, y) mapping for the race telemetry.

    Args:
        year: Championship season.
        round_number: Round number within the season.

    Returns:
        ``(distance, x, y)`` arrays sorted by distance, or ``None`` when no
        session yields usable GPS.
    """
    try:
        import fastf1

        ref_session = fastf1.get_session(year, round_number, "Q")
        ref_session.load(laps=True, telemetry=True, weather=False, messages=False)
    except Exception as exc:
        logger.warning(
            "Reference session (qualifying) load failed for %d R%02d: %s",
            year,
            round_number,
            exc,
        )
        return None

    for _, row in ref_session.results.head(_MAX_TELEMETRY_DRIVERS).iterrows():
        abbr = str(row.get("Abbreviation", "")).strip()
        if not abbr:
            continue
        try:
            fastest = ref_session.laps.pick_drivers(abbr).pick_fastest()
            if fastest is None or getattr(fastest, "empty", False):
                continue
            tel = fastest.get_telemetry().add_distance()
        except Exception as exc:
            logger.debug(
                "Reference telemetry unavailable for %s R%02d: %s",
                abbr,
                round_number,
                exc,
            )
            continue
        if tel is None or tel.empty or "X" not in tel.columns or "Y" not in tel.columns:
            continue
        dist = tel["Distance"].to_numpy(dtype=float)
        xs = tel["X"].to_numpy(dtype=float)
        ys = tel["Y"].to_numpy(dtype=float)
        if len(dist) < 5 or float(np.nanmax(dist)) <= 0.0:
            continue
        order = np.argsort(dist)
        return dist[order].tolist(), xs[order].tolist(), ys[order].tolist()

    logger.warning(
        "No reference GPS path available for %d R%02d; track map may be omitted.",
        year,
        round_number,
    )
    return None


def _build_openf1_lap_telemetry_df(
    car_rows: list[dict[str, Any]],
    loc_rows: list[dict[str, Any]],
) -> pd.DataFrame:
    """Merge time-windowed OpenF1 ``car_data`` and ``location`` into a lap DataFrame."""
    if not car_rows:
        return pd.DataFrame()
    car_df = pd.DataFrame(car_rows)
    if "date" not in car_df.columns or "speed" not in car_df.columns:
        return pd.DataFrame()

    car_df["_ts"] = pd.to_datetime(car_df["date"], utc=True, errors="coerce")
    car_df = car_df.dropna(subset=["_ts"]).sort_values("_ts").reset_index(drop=True)
    if len(car_df) < 5:
        return pd.DataFrame()

    # Integrate distance from speed (km/h -> m/s) over elapsed time deltas.
    dt_s = (
        car_df["_ts"].diff().dt.total_seconds().fillna(0.0).clip(lower=0.0, upper=2.0)
    )
    speed_ms = pd.to_numeric(car_df["speed"], errors="coerce").fillna(0.0) / 3.6
    dist_m = (speed_ms * dt_s).cumsum()

    zeros = pd.Series(0.0, index=car_df.index, dtype=float)
    throttle_col = car_df["throttle"] if "throttle" in car_df.columns else zeros
    brake_col = car_df["brake"] if "brake" in car_df.columns else zeros
    gear_col = car_df["n_gear"] if "n_gear" in car_df.columns else zeros

    out = pd.DataFrame(
        {
            "_ts": car_df["_ts"],
            "Distance": dist_m.astype(float),
            "Speed": pd.to_numeric(car_df["speed"], errors="coerce").fillna(0.0),
            "Throttle": pd.to_numeric(throttle_col, errors="coerce").fillna(0.0),
            "Brake": pd.to_numeric(brake_col, errors="coerce").fillna(0.0) > 0,
            "nGear": pd.to_numeric(gear_col, errors="coerce").fillna(0),
        }
    )

    if loc_rows:
        loc_df = pd.DataFrame(loc_rows)
        if {"date", "x", "y"}.issubset(loc_df.columns):
            loc_df["_ts"] = pd.to_datetime(loc_df["date"], utc=True, errors="coerce")
            loc_df = (
                loc_df.dropna(subset=["_ts"])
                .sort_values("_ts")[["_ts", "x", "y"]]
                .rename(columns={"x": "X", "y": "Y"})
            )
            if not loc_df.empty:
                out = pd.merge_asof(
                    out,
                    loc_df,
                    on="_ts",
                    direction="nearest",
                    tolerance=pd.Timedelta(seconds=1),
                )

    return out.drop(columns=["_ts"])


def _extract_openf1_fallback_drivers(
    session_key: int,
    drivers_meta: list[dict[str, Any]],
    max_drivers: int,
) -> tuple[list[dict[str, Any]], list[float], list[float]]:
    """Extract fallback telemetry from OpenF1 laps, car_data, and location."""
    from f1_predictions.ingestion.openf1_client import (
        _driver_info_from_meta,
        fetch_car_data,
        fetch_laps,
        fetch_location,
    )

    laps = fetch_laps(session_key)
    if not laps:
        return [], [], []

    best_by_drv: dict[int, dict[str, Any]] = {}
    for row in laps:
        drv = row.get("driver_number")
        dur = row.get("lap_duration")
        ts = row.get("date_start")
        if (
            drv is None
            or not isinstance(dur, (int, float))
            or dur <= 0
            or not isinstance(ts, str)
            or row.get("is_pit_out_lap")
        ):
            continue
        drv_i = int(drv)
        prev = best_by_drv.get(drv_i)
        if prev is None or float(dur) < float(prev["lap_duration"]):
            best_by_drv[drv_i] = row

    ranked = sorted(best_by_drv.items(), key=lambda kv: float(kv[1]["lap_duration"]))[
        :max_drivers
    ]

    drivers_out: list[dict[str, Any]] = []
    fallback_xs: list[float] = []
    fallback_ys: list[float] = []

    for drv_num, lap_row in ranked:
        try:
            start_dt = datetime.fromisoformat(str(lap_row["date_start"]))
            dur_s = float(lap_row["lap_duration"])
            end_dt = start_dt + timedelta(seconds=dur_s)
        except (TypeError, ValueError):
            continue

        car_rows = fetch_car_data(
            session_key, drv_num, start_dt.isoformat(), end_dt.isoformat()
        )
        loc_rows = fetch_location(
            session_key, drv_num, start_dt.isoformat(), end_dt.isoformat()
        )
        tel_df = _build_openf1_lap_telemetry_df(car_rows, loc_rows)
        if tel_df.empty:
            continue

        samples, max_spd, full_thr, heavy_brk, raw_xs, raw_ys = _resample_lap_telemetry(
            tel_df
        )
        if not samples:
            continue
        if not fallback_xs and raw_xs and raw_ys:
            fallback_xs = raw_xs
            fallback_ys = raw_ys

        abbr, _, team, color = _driver_info_from_meta(drv_num, drivers_meta)
        drivers_out.append(
            {
                "driver": abbr,
                "team": team,
                "color": color,
                "lap_number": int(lap_row.get("lap_number") or 0),
                "lap_time_s": round(dur_s, 3),
                "max_speed_kmh": max_spd,
                "full_throttle_pct": full_thr,
                "heavy_braking_pct": heavy_brk,
                "samples": samples,
            }
        )

    return drivers_out, fallback_xs, fallback_ys


def build_telemetry_and_track(
    session: _SessionProtocol | None,
    event_name: str,
    year: int,
    round_number: int,
    is_post_race: bool,
    max_drivers: int = _MAX_TELEMETRY_DRIVERS,
    openf1_session_key: int | None = None,
    openf1_drivers_meta: list[dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    """Build the ``telemetry_track_round_N.json`` artifact.

    Fetches circuit geometry from TUM Racetrack DB (or falls back to FastF1
    fastest-lap GPS positions post-race) and extracts resampled fastest-lap
    telemetry for up to ``max_drivers`` classified finishers.

    Args:
        session: Loaded FastF1 race session (or ``None`` in unit tests).
        event_name: Human-readable GP name.
        year: Championship season.
        round_number: Round number within the season.
        is_post_race: Whether completed race laps/telemetry are available.
        max_drivers: Maximum number of top finishers to include.
        openf1_session_key: Optional OpenF1 session key for fallback telemetry.
        openf1_drivers_meta: Optional OpenF1 ``/drivers`` metadata rows.

    Returns:
        Dictionary matching ``telemetry_track_round_N.json`` or ``None`` if
        neither TUM track geometry nor FastF1 telemetry could be obtained.
    """
    tum_geom = fetch_tum_track_geometry(event_name)
    track_source = "tum_racetrack_db" if tum_geom is not None else "fastf1_pos_data"
    track_name = (
        str(tum_geom["track_name"])
        if tum_geom is not None
        else event_name.replace(" Grand Prix", "")
    )
    track_points: list[dict[str, Any]] = (
        list(tum_geom["track_points"]) if tum_geom is not None else []
    )
    track_length_m: float = (
        float(tum_geom["track_length_m"]) if tum_geom is not None else 0.0
    )

    drivers_out: list[dict[str, Any]] = []
    fallback_xs: list[float] = []
    fallback_ys: list[float] = []
    reference_path: tuple[list[float], list[float], list[float]] | None = None
    reference_loaded = False

    if is_post_race and session is not None and not session.results.empty:
        # The report pipeline loads sessions with ``telemetry=False`` for speed,
        # which leaves ``session.car_data``/``pos_data`` empty and makes every
        # ``Lap.get_telemetry()`` call fail. Load telemetry on demand here so
        # this artifact is only paid for when it is actually generated.
        try:
            telemetry_loaded = bool(session.car_data)
        except Exception:  # FastF1 raises DataNotLoadedError when unloaded
            telemetry_loaded = False
        if not telemetry_loaded:
            try:
                session.load(laps=True, telemetry=True, weather=False, messages=False)
            except Exception as exc:
                logger.warning(
                    "FastF1 telemetry load failed for %d R%02d: %s",
                    year,
                    round_number,
                    exc,
                )

        top_results = session.results.head(max_drivers)
        for _, row in top_results.iterrows():
            abbr = str(row.get("Abbreviation", "")).strip()
            if not abbr:
                continue
            team = str(row.get("TeamName", "Unknown")).strip()
            color = _TEAM_COLORS.get(team, _DEFAULT_COLOR)

            try:
                drv_laps = session.laps.pick_drivers(abbr)
                if drv_laps.empty:
                    continue
                fastest = drv_laps.pick_fastest()
                if fastest is None or getattr(fastest, "empty", False):
                    continue
                try:
                    tel = fastest.get_telemetry().add_distance()
                except Exception as exc:
                    # Incomplete position data (e.g. Monaco 2026) breaks the
                    # car+position merge. Car data still carries speed,
                    # throttle, brake and gear; fill x/y from a reference path.
                    logger.warning(
                        "FastF1 position merge failed for %s R%02d (%s); "
                        "using car data only.",
                        abbr,
                        round_number,
                        exc,
                    )
                    tel = fastest.get_car_data().add_distance()
                if tel is None or tel.empty:
                    continue
            except Exception as exc:
                logger.warning(
                    "FastF1 telemetry extraction skipped for %s R%02d: %s",
                    abbr,
                    round_number,
                    exc,
                )
                continue

            needs_reference = "X" not in tel.columns or "Y" not in tel.columns
            if needs_reference and reference_path is None and not reference_loaded:
                reference_loaded = True
                reference_path = _load_reference_track_path(year, round_number)
            lap_reference = reference_path if needs_reference else None

            samples, max_spd, full_thr, heavy_brk, raw_xs, raw_ys = (
                _resample_lap_telemetry(tel, reference=lap_reference)
            )
            if not samples:
                continue

            if not fallback_xs and raw_xs and raw_ys:
                fallback_xs = raw_xs
                fallback_ys = raw_ys

            if track_length_m <= 0.0 and samples:
                track_length_m = samples[-1]["d"]

            lap_num_raw = fastest.get("LapNumber", 0)
            lap_num = (
                int(lap_num_raw)
                if isinstance(lap_num_raw, (int, float)) and not math.isnan(lap_num_raw)
                else 0
            )
            lap_time_td = fastest.get("LapTime")
            lap_time_s = (
                round(float(lap_time_td.total_seconds()), 3)
                if hasattr(lap_time_td, "total_seconds")
                else 0.0
            )

            drivers_out.append(
                {
                    "driver": abbr,
                    "team": team,
                    "color": color,
                    "lap_number": lap_num,
                    "lap_time_s": lap_time_s,
                    "max_speed_kmh": max_spd,
                    "full_throttle_pct": full_thr,
                    "heavy_braking_pct": heavy_brk,
                    "samples": samples,
                }
            )

    # OpenF1 fallback: if FastF1 post-race telemetry failed or was empty, use
    # time-windowed OpenF1 /laps + /car_data + /location.
    used_openf1_fallback = False
    if is_post_race and not drivers_out and openf1_session_key is not None:
        logger.info(
            "FastF1 telemetry empty for %d R%02d; falling back to OpenF1 "
            "car_data/location (session_key=%d).",
            year,
            round_number,
            openf1_session_key,
        )
        of1_drivers, of1_xs, of1_ys = _extract_openf1_fallback_drivers(
            openf1_session_key,
            openf1_drivers_meta or [],
            max_drivers,
        )
        if of1_drivers:
            drivers_out = of1_drivers
            used_openf1_fallback = True
            if not fallback_xs and of1_xs and of1_ys:
                fallback_xs = of1_xs
                fallback_ys = of1_ys
            if track_length_m <= 0.0 and drivers_out[0]["samples"]:
                track_length_m = float(drivers_out[0]["samples"][-1]["d"])

    # Fallback: build track_points from FastF1 or OpenF1 GPS if TUM DB missed it.
    if not track_points and fallback_xs and fallback_ys:
        norm_x, norm_y, *_ = _normalize_xy(fallback_xs, fallback_ys)
        indices = _downsample_indices(len(norm_x), _MAX_TRACK_POINTS)
        track_points = [
            {"x": norm_x[idx], "y": norm_y[idx], "w_left": 6.0, "w_right": 6.0}
            for idx in indices
        ]
        if used_openf1_fallback:
            track_source = "openf1_location"

    # Last resort: race GPS was incomplete, so borrow the qualifying outline.
    if not track_points and reference_path is not None:
        ref_dist, ref_x, ref_y = reference_path
        norm_x, norm_y, *_ = _normalize_xy(ref_x, ref_y)
        indices = _downsample_indices(len(norm_x), _MAX_TRACK_POINTS)
        track_points = [
            {"x": norm_x[idx], "y": norm_y[idx], "w_left": 6.0, "w_right": 6.0}
            for idx in indices
        ]
        if track_length_m <= 0.0 and ref_dist:
            track_length_m = round(float(ref_dist[-1]), 1)
        track_source = "fastf1_qualifying_pos_data"
        track_name = event_name.replace(" Grand Prix", "")

    if not track_points and not drivers_out:
        logger.warning(
            "No track geometry or telemetry available for %d R%02d (%s)",
            year,
            round_number,
            event_name,
        )
        return None

    logger.info(
        "build_telemetry_and_track: R%02d source=%s track_pts=%d drivers=%d",
        round_number,
        track_source,
        len(track_points),
        len(drivers_out),
    )

    return {
        "event": event_name,
        "year": year,
        "round": round_number,
        "track_source": track_source,
        "track_name": track_name,
        "track_length_m": track_length_m,
        "track_points": track_points,
        "drivers": drivers_out,
    }
