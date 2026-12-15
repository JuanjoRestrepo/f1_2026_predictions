from __future__ import annotations

import argparse
import asyncio
import json
import os
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

import fastf1
import fastf1.core
import numpy as np

if TYPE_CHECKING:
    from google import genai

from f1_predictions.agents.coordinator_agent import coordinator_agent_run
from f1_predictions.features.external_weather import (
    RISK_MIXED,
    RISK_WET,
    WeatherIntelligence,
    build_weather_intelligence,
)
from f1_predictions.ingestion.jolpica_client import (
    build_championship_standings,
    fetch_constructor_standings,
    fetch_driver_standings,
)
from f1_predictions.ingestion.openf1_client import (
    build_gap_to_leader,
    build_overtakes_racecraft,
    build_pit_stop_efficiency,
    build_stints_tyre_fallback,
    build_team_radio,
    build_weather_fallback,
    fetch_intervals,
    fetch_laps,
    fetch_overtakes,
    fetch_pit_stops,
    fetch_race_control,
    fetch_stints,
    fetch_team_radio,
    fetch_weather,
    get_session_key,
)
from f1_predictions.ingestion.telemetry_track import build_telemetry_and_track
from f1_predictions.ingestion.weather_api import get_forecast
from f1_predictions.utils.circuit_config import get_circuit_config
from f1_predictions.utils.cloud_cache import download_cache, upload_cache
from f1_predictions.utils.config import Settings, get_settings
from f1_predictions.utils.event_slug import event_slug
from f1_predictions.utils.logging_setup import (
    configure_root_pipeline_logger,
    get_logger,
)

# Config
# The Databricks report task points this at the release bundle staging area via
# ``F1_REPORTS_DIR``. Local runs keep the historical default.
REPORTS_BASE = Path(os.environ.get("F1_REPORTS_DIR", "reports"))
SUMMARY_SUBDIR = "summaries"
DEFAULT_GEMINI_DELAY_SECONDS = 10

logger = get_logger(__name__)


def _load_by_event_name_fallback(
    year: int, event_name: str, session: Any
) -> tuple[Any, bool]:
    """Retry a race load by event name when the round lookup has no laps.

    Our curated 2026 calendar can place an event on a different round than the
    upstream FastF1 schedule (for example, Bahrain is round 16 here but a
    different round upstream). In that case a completed race looks like a
    pre-race one: the actual insight stays a placeholder and telemetry degrades
    to geometry only. FastF1 resolves event names independently of the round,
    so a best-effort second lookup keeps the post-race path working.
    """
    if not event_name:
        return session, False

    try:
        fallback_session = fastf1.get_session(year, event_name, "R")
        fallback_session.load(laps=True, telemetry=False, weather=False)
        if not fallback_session.laps.empty:
            logger.info(
                "Round lookup returned no laps for %s; loaded the completed "
                "session by event name instead.",
                event_name,
            )
            return fallback_session, True
    except Exception as exc:
        logger.info(
            "Event-name fallback for %s did not return a completed session: %s",
            event_name,
            exc,
        )

    return session, False


# Professional F1 2026 Color Palette
TEAM_COLORS = {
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

DRIVER_2026_TEAMS = {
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
    "TSU": "Racing Bulls",
    "OCO": "Haas",
    "BEA": "Haas",
    "HUL": "Sauber",
    "BOR": "Sauber",
    "PER": "Cadillac",
    "BOT": "Cadillac",
    "CAM": "Cadillac",
}


def setup_fastf1(cache_dir: Path) -> None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    fastf1.Cache.enable_cache(str(cache_dir))


def setup_gemini(settings: Settings) -> genai.Client | None:
    api_key = settings.gemini_api_key
    if not api_key:
        logger.warning(
            "F1_GEMINI_API_KEY is not configured; AI narratives will use fallback copy."
        )
        return None
    # Imported lazily: the Databricks serverless environment does not install
    # google-genai, and the report task must run without it when no key is set.
    from google import genai
    from google.genai import types

    # Pin the v1beta endpoint: preview models (e.g. gemini-3.1-pro-preview) are
    # only exposed there, while newer SDK builds default to v1 and return
    # "404 models/<name> is not found for API version v1" on every call.
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(api_version="v1beta"),
    )


def get_gemini_model_sequence(settings: Settings) -> list[str]:
    """Return the configured Gemini primary/fallback sequence without duplicates."""
    model_names = [settings.gemini_model, settings.gemini_fallback_model]
    sequence: list[str] = []
    for model_name in model_names:
        if model_name and model_name not in sequence:
            sequence.append(model_name)
    return sequence


def get_race_info(year: int, round_num: int) -> dict[str, str]:
    """Dynamically discover event info using FastF1 schedule."""
    schedule = fastf1.get_event_schedule(year)
    # FastF1 schedule uses 1-based indexing for rounds.
    # Note: Pre-season testing is usually Round 0.
    event = schedule[schedule["RoundNumber"] == round_num]
    if event.empty:
        return {"name": f"Round {round_num}", "dir": f"Round_{round_num}"}

    event_name = event["EventName"].iloc[0]
    safe_name = event_slug(event_name)
    event_date = event["EventDate"].iloc[0]
    return {
        "name": event_name,
        "dir": safe_name,
        "event_date": str(event_date.date()),
    }


def save_artifact(
    data: Any, filename: str, year: int, event_dir: str, is_json: bool = True
) -> None:
    summary_path = REPORTS_BASE / str(year) / SUMMARY_SUBDIR / filename
    event_path = REPORTS_BASE / str(year) / event_dir / "results" / filename
    for p in [summary_path, event_path]:
        p.parent.mkdir(parents=True, exist_ok=True)
        if is_json:
            with p.open("w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        else:
            with p.open("w", encoding="utf-8") as f:
                f.write(data)


def _read_existing_artifact(
    filename: str, year: int, event_dir: str
) -> dict[str, Any] | None:
    """Read a JSON artifact from the staged reports tree, if it exists.

    Used by ``--skip-ai`` runs so deterministic rebuilds keep the previously
    generated narrative fields (for example a tyre strategy insight) instead of
    overwriting them with placeholder copy.

    Args:
        filename: Artifact file name, e.g. ``tyre_intelligence_round_1.json``.
        year: Season year.
        event_dir: Event directory under ``reports/<year>``.

    Returns:
        Parsed JSON object, or ``None`` when the artifact is missing/invalid.
    """
    candidates = [
        REPORTS_BASE / str(year) / event_dir / "results" / filename,
        REPORTS_BASE / str(year) / SUMMARY_SUBDIR / filename,
    ]
    for path in candidates:
        if not path.exists():
            continue
        try:
            with path.open(encoding="utf-8") as f:
                loaded = json.load(f)
        except (OSError, json.JSONDecodeError):
            logger.warning("Could not read existing artifact %s", path)
            continue
        if isinstance(loaded, dict):
            return loaded
    return None


_PLACEHOLDER_INSIGHT_MARKER = "currently being synchronized"


def _is_placeholder_insight(value: object) -> bool:
    """Return ``True`` when a strategy insight is fallback copy, not AI text.

    The pipeline writes a documented placeholder when Gemini is unavailable.
    A rebuild that reuses that placeholder is indistinguishable from a fresh
    failure, so preservation and verification both need this predicate.
    """
    if not isinstance(value, str):
        return True
    text = value.strip()
    return not text or _PLACEHOLDER_INSIGHT_MARKER in text or len(text) < 120


def _preservable_insight(filename: str, year: int, event_dir: str) -> str | None:
    """Return an existing *real* strategy insight, or ``None``.

    Used when Gemini fails during a rebuild: keeping the previously generated
    insight is strictly better than overwriting good copy with the placeholder.
    """
    existing = _read_existing_artifact(filename, year, event_dir)
    if not existing:
        return None
    value = existing.get("proven_strategy_insight")
    if _is_placeholder_insight(value):
        return None
    return str(value)


def _existing_text_artifact(filename: str, year: int, event_dir: str) -> str | None:
    """Return an existing text artifact's contents, or ``None`` when absent.

    Args:
        filename: Artifact file name, e.g. ``report_round_1.md``.
        year: Season year.
        event_dir: Event directory under ``reports/<year>``.

    Returns:
        File contents, or ``None`` when no candidate exists.
    """
    candidates = [
        REPORTS_BASE / str(year) / event_dir / "results" / filename,
        REPORTS_BASE / str(year) / SUMMARY_SUBDIR / filename,
    ]
    for path in candidates:
        if path.exists():
            try:
                return path.read_text(encoding="utf-8")
            except OSError:
                logger.warning("Could not read existing artifact %s", path)
    return None


def _weather_prompt_context(weather: WeatherIntelligence) -> str:
    """Format external weather intelligence for concise AI prompt grounding."""
    if weather.race_day is None:
        return f"WEATHER INTELLIGENCE: {weather.summary}"
    race_day = weather.race_day
    rain = (
        "unknown"
        if weather.rain_probability is None
        else f"{weather.rain_probability:.0%}"
    )
    air_temp = (
        "unknown" if race_day.air_temp_c is None else f"{race_day.air_temp_c:.1f}C"
    )
    humidity = (
        "unknown" if race_day.humidity_pct is None else f"{race_day.humidity_pct:.0f}%"
    )
    wind = (
        "unknown"
        if race_day.wind_speed_mps is None
        else f"{race_day.wind_speed_mps:.1f}m/s"
    )
    return (
        "WEATHER INTELLIGENCE: "
        f"provider={weather.provider}, risk={weather.risk_level}, "
        f"rain_probability={rain}, air_temp={air_temp}, "
        f"humidity={humidity}, wind={wind}. {weather.summary}"
    )


def _predicted_weather_strategy_stints(
    total_laps: int,
    weather: WeatherIntelligence,
    compound_colors: dict[str, str],
) -> list[dict[str, Any]]:
    """Return a weather-aware baseline stint plan for predicted strategy JSON."""
    if weather.risk_level == RISK_WET:
        inter_laps = max(1, round(total_laps * 0.3))
        medium_laps = max(1, round(total_laps * 0.35))
        hard_laps = max(1, total_laps - inter_laps - medium_laps)
        return [
            {
                "stint": 1,
                "compound": "INTERMEDIATE",
                "laps": inter_laps,
                "color": compound_colors["INTERMEDIATE"],
            },
            {
                "stint": 2,
                "compound": "MEDIUM",
                "laps": medium_laps,
                "color": compound_colors["MEDIUM"],
            },
            {
                "stint": 3,
                "compound": "HARD",
                "laps": hard_laps,
                "color": compound_colors["HARD"],
            },
        ]
    if weather.risk_level == RISK_MIXED:
        medium_laps = max(1, round(total_laps * 0.35))
        hard_laps = max(1, total_laps - medium_laps)
        return [
            {
                "stint": 1,
                "compound": "MEDIUM",
                "laps": medium_laps,
                "color": compound_colors["MEDIUM"],
            },
            {
                "stint": 2,
                "compound": "HARD",
                "laps": hard_laps,
                "color": compound_colors["HARD"],
            },
        ]

    medium_laps = round(total_laps * 0.4)
    hard_laps = total_laps - medium_laps
    return [
        {
            "stint": 1,
            "compound": "MEDIUM",
            "laps": medium_laps,
            "color": compound_colors["MEDIUM"],
        },
        {
            "stint": 2,
            "compound": "HARD",
            "laps": hard_laps,
            "color": compound_colors["HARD"],
        },
    ]


def generate_lap_data(
    session: fastf1.core.Session, all_drivers: list[str], total_laps: int
) -> dict[str, Any]:
    drivers_lap_list = []
    laps = session.laps

    # Track assigned styles per team to differentiate teammates
    team_driver_count: dict[str, int] = {}

    for drv in all_drivers:
        drv_laps = laps.pick_drivers(drv)
        if drv_laps.empty:
            continue

        team_name = drv_laps["Team"].iloc[0]
        team_driver_count[team_name] = team_driver_count.get(team_name, 0) + 1

        # Pro F1 Tip: Use dashed lines for the 2nd driver of a team
        line_style = "solid" if team_driver_count[team_name] == 1 else "dashed"

        pos_dict = {}
        for lap in range(1, total_laps + 1):
            lap_row = drv_laps[drv_laps["LapNumber"] == lap]
            if not lap_row.empty and not np.isnan(lap_row["Position"].iloc[0]):
                pos_dict[str(lap)] = int(lap_row["Position"].iloc[0])
        # Do not fabricate the laps a driver did not complete. The previous
        # version filled every missing lap with 22 ("DNF drop") and then forced
        # the classified position onto the final lap, which drew a retirement
        # across the whole race distance — a driver out on lap 18 appeared to
        # hold P22 for 32 more laps and then jump to their classification. The
        # chart consumes sparse positions (RaceTimeline.buildChartData skips
        # undefined laps), so the line now stops where the driver stopped.
        last_lap = drv_laps["LapNumber"].max()
        res_row = session.results[session.results["Abbreviation"] == drv]
        if not res_row.empty and not np.isnan(last_lap) and int(last_lap) >= total_laps:
            off_pos = res_row["Position"].iloc[0]
            if not np.isnan(off_pos):
                pos_dict[str(total_laps)] = int(off_pos)

        drivers_lap_list.append(
            {
                "driver": drv,
                "team": team_name,
                "color": TEAM_COLORS.get(team_name, "#888888"),
                "lineStyle": line_style,
                "positions": pos_dict,
            }
        )

    return {
        "event": session.event["EventName"],
        "year": session.event["EventDate"].year,
        "total_laps": total_laps,
        "drivers": drivers_lap_list,
    }


def rank_predicted_drivers(preds_df: Any) -> list[str]:
    """Collapse prediction rows into one driver per position.

    Rounds 1-4 store ``predictions.csv`` with one row per lap, so the raw
    ``Driver`` column repeats every driver dozens of times. Rank drivers by
    their mean predicted lap time, using the same column priority as the
    dashboard table, so every chart shares the table's roster and order.

    Args:
        preds_df: Prediction dataframe loaded from ``predictions.csv``.

    Returns:
        Deduplicated driver codes in predicted finishing order.
    """
    import pandas as pd

    if (
        preds_df is None
        or not hasattr(preds_df, "columns")
        or "Driver" not in preds_df.columns
    ):
        return []

    xgb_times = (
        pd.to_numeric(preds_df["predicted_laptime_xgb_s"], errors="coerce")
        if "predicted_laptime_xgb_s" in preds_df.columns
        else None
    )
    times = None
    for column in (
        "predicted_laptime_stack_s",
        "ensemble_laptime_s",
        "predicted_laptime_xgb_s",
    ):
        if column in preds_df.columns:
            times = pd.to_numeric(preds_df[column], errors="coerce")
            break
    if times is None:
        times = xgb_times
    elif xgb_times is not None:
        times = times.fillna(xgb_times)
    if times is None:
        return list(
            dict.fromkeys(str(driver) for driver in preds_df["Driver"].tolist())
        )

    mean_times = (
        times.groupby(preds_df["Driver"].astype(str), sort=False)
        .mean()
        .dropna()
        .sort_values(kind="stable")
    )
    return [str(driver) for driver in mean_times.index]


def generate_predicted_lap_data(
    session: fastf1.core.Session,
    all_drivers: list[str],
    total_laps: int,
    predicted_order: list[str],
    preds_df: Any = None,
) -> dict[str, Any]:
    drivers_lap_list = []
    seen_teams: set[str] = set()

    # Build driver-to-team lookup, prioritizing predictions dataframe, then FastF1 session, then 2026 defaults
    driver_team_map = dict(DRIVER_2026_TEAMS)
    if preds_df is not None and hasattr(preds_df, "iterrows"):
        for _, row in preds_df.iterrows():
            d = str(row.get("Driver", ""))
            t = str(row.get("Team", ""))
            if d and t and t not in ["Unknown", "TBD", "nan", ""]:
                driver_team_map[d] = t

    # Try session laps if available
    try:
        if not session.laps.empty:
            for drv in all_drivers:
                drv_laps = session.laps.pick_drivers(drv)
                if not drv_laps.empty:
                    t = str(drv_laps["Team"].iloc[0])
                    if t and t not in ["Unknown", "TBD", "nan", ""]:
                        driver_team_map[drv] = t
    except Exception as exc:  # best-effort roster enrichment
        logger.debug("Could not derive driver teams from session laps: %s", exc)

    # Some rounds (R01-R04) store predictions per lap, so ``predicted_order``
    # contains the same driver dozens of times. Collapse it to one entry per
    # driver and rank by mean predicted lap time, mirroring the Predicted table
    # aggregation so the chart roster, order and table agree.
    ranked_order = rank_predicted_drivers(preds_df)
    if ranked_order:
        predicted_order = ranked_order

    # Order drivers according to predicted finish order. The prediction table and
    # this chart must describe the same roster: appending every entry-list driver
    # fabricated a predicted line for someone the model never scored, which put
    # DNS entries back on the Predicted tab (R01 HUL/PIA, R02 ALB/BOR/NOR/PIA).
    ordered_drivers = list(
        dict.fromkeys(driver for driver in predicted_order if driver in all_drivers)
    )
    if not ordered_drivers:
        ordered_drivers = list(all_drivers)

    num_drivers = len(ordered_drivers)

    for idx, drv in enumerate(ordered_drivers):
        team_name = driver_team_map.get(drv, "Unknown")
        final_pos = idx + 1

        # Differentiate teammates: 1st driver solid line, 2nd driver dashed line
        line_style = "dashed" if team_name in seen_teams else "solid"
        if team_name != "Unknown":
            seen_teams.add(team_name)

        # Team color
        color = TEAM_COLORS.get(team_name, "#888888")

        # Realistic starting grid position
        start_pos = max(
            1,
            min(
                num_drivers,
                final_pos + (1 if idx % 3 == 0 else -1 if idx % 2 == 0 else 0),
            ),
        )
        pit_start_lap = int(total_laps * (0.32 + (idx % 5) * 0.04))
        pit_duration_laps = 3

        pos_dict: dict[str, int] = {}
        for lap in range(1, total_laps + 1):
            if lap <= 3:
                # Turn 1 and opening lap shuffling
                ratio = lap / 3.0
                curr = round(start_pos + ratio * (final_pos - start_pos))
            elif lap < pit_start_lap:
                # Stint 1 steady pace with minor micro-oscillations
                micro_offset = 1 if (lap % 7 == 0 and final_pos < num_drivers) else 0
                curr = max(1, min(num_drivers, final_pos + micro_offset))
            elif lap < pit_start_lap + pit_duration_laps:
                # Pit stop window drop (in-lap, pit stop, out-lap)
                curr = min(num_drivers, final_pos + 4 + (idx % 3))
            elif lap < pit_start_lap + 10:
                # Out-lap recovery phase as rivals pit
                recovery_ratio = (lap - (pit_start_lap + pit_duration_laps)) / 7.0
                drop_pos = min(num_drivers, final_pos + 4 + (idx % 3))
                curr = round(drop_pos - recovery_ratio * (drop_pos - final_pos))
            else:
                # Stint 2 final sprint to predicted position
                curr = final_pos

            pos_dict[str(lap)] = max(1, min(num_drivers, curr))

        drivers_lap_list.append(
            {
                "driver": drv,
                "team": team_name,
                "color": color,
                "lineStyle": line_style,
                "positions": pos_dict,
            }
        )

    event_date = session.event.get("EventDate", None)
    year = event_date.year if hasattr(event_date, "year") else 2026
    return {
        "event": session.event.get("EventName", "Grand Prix"),
        "year": year,
        "total_laps": total_laps,
        "drivers": drivers_lap_list,
    }


def call_ai_with_retry(
    prompt: str,
    model: genai.Client | None,
    model_names: Sequence[str],
    retries: int = 2,
    delay: int = DEFAULT_GEMINI_DELAY_SECONDS,
) -> str | None:
    import time

    if not model:
        return None

    for model_name in model_names:
        for i in range(retries + 1):
            try:
                response = model.models.generate_content(
                    model=model_name, contents=prompt
                )
                if response.text:
                    logger.info("Gemini narrative generated with model %s.", model_name)
                    return response.text
                logger.warning(
                    "Gemini model %s returned an empty response.", model_name
                )
                break
            except Exception as e:
                message = str(e)
                # A missing/unsupported model is permanent: retrying wastes the
                # full backoff window before the fallback model is tried.
                if "404" in message or "NOT_FOUND" in message:
                    logger.warning(
                        "Gemini model %s is not available (%s); trying next model.",
                        model_name,
                        message,
                    )
                    break
                if i < retries:
                    logger.warning(
                        "Gemini call failed for %s. Retrying in %ss (%s)",
                        model_name,
                        delay,
                        e,
                    )
                    if delay > 0:
                        time.sleep(delay)
                else:
                    logger.warning(
                        "Gemini model %s failed after retries: %s", model_name, e
                    )
    return None


def main() -> None:
    settings = get_settings()
    configure_root_pipeline_logger(level=settings.log_level)
    parser = argparse.ArgumentParser(
        description="Professional F1 2026 Prediction Pipeline"
    )
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument(
        "--round", type=int, help="Round number (auto-detected if omitted)"
    )
    parser.add_argument(
        "--auto", action="store_true", help="Run in non-interactive mode (for CI/CD)"
    )
    parser.add_argument(
        "--mode",
        choices=["manual", "forecast", "audit"],
        default="manual",
        help="Execution mode for intelligent schedule detection",
    )
    parser.add_argument(
        "--use-cloud-cache",
        action="store_true",
        help=(
            "Download FastF1 cache from Supabase S3 before run and upload after. "
            "Requires SUPABASE_S3_* environment variables. "
            "Eliminates cold-start re-download latency on serverless workers."
        ),
    )
    parser.add_argument(
        "--swarm",
        action="store_true",
        help="Use Phase 13 Antigravity Agentic Swarms instead of single Gemini calls.",
    )
    parser.add_argument(
        "--skip-ai",
        action="store_true",
        help=(
            "Regenerate deterministic artifacts (charts, telemetry, tire data) "
            "without calling Gemini. Existing narratives and strategy insights "
            "are preserved when present."
        ),
    )
    args = parser.parse_args()

    # ── Cloud cache pre-run download ─────────────────────────────────────────
    # Download the persisted FastF1 cache from Supabase before enabling it
    # locally. This warms FastF1's cache so session data is served from disk
    # rather than re-downloaded from the FastF1 CDN on every serverless run.
    # Skipped when --use-cloud-cache is not set (local dev / standard CI).
    if args.use_cloud_cache:
        logger.info("Cloud cache: downloading pre-run cache from Supabase S3...")
        download_cache(settings.fastf1_cache_dir)

    setup_fastf1(settings.fastf1_cache_dir)

    import sys

    if args.mode == "forecast":
        from f1_predictions.utils.race_detector import detect_upcoming_race

        race = detect_upcoming_race(args.year, days_ahead=4)
        if not race:
            logger.info(
                "Forecast Mode: No upcoming race this weekend. Exiting cleanly."
            )
            sys.exit(0)
        args.round = race["round"]
    elif args.mode == "audit":
        from f1_predictions.utils.race_detector import detect_last_race

        race = detect_last_race(args.year, days_back=3)
        if not race:
            logger.info(
                "Audit Mode: No recently completed race to analyze. Exiting cleanly."
            )
            sys.exit(0)
        args.round = race["round"]
    elif args.round is None:
        logger.info(
            "Manual Mode: No round specified. Attempting fallback auto-detection..."
        )
        from datetime import datetime

        schedule = fastf1.get_event_schedule(args.year)
        now = datetime.now()
        future_races = schedule[schedule["EventDate"] >= now]
        if not future_races.empty:
            args.round = int(future_races.iloc[0]["RoundNumber"])
            logger.info(
                "Detected next race: %s (Round %d)",
                future_races.iloc[0]["EventName"],
                args.round,
            )
        else:
            args.round = int(schedule["RoundNumber"].max())
            logger.info(
                "No future races found. Defaulting to final round: %d", args.round
            )

    logger.info(
        "Starting Autonomous F1 Intelligence Sync: %d Round %d", args.year, args.round
    )

    ai_model = None if args.skip_ai else setup_gemini(settings)
    ai_model_names = get_gemini_model_sequence(settings)
    if args.skip_ai:
        logger.info(
            "AI narration disabled (--skip-ai): regenerating deterministic artifacts only."
        )
    race_info = get_race_info(args.year, args.round)
    weather_intelligence = build_weather_intelligence(
        settings=settings,
        event_name=race_info["name"],
        target_date=race_info.get("event_date"),
    )
    save_artifact(
        weather_intelligence.as_dict(),
        f"weather_intelligence_round_{args.round}.json",
        args.year,
        race_info["dir"],
    )
    logger.info("External weather intelligence: %s", weather_intelligence.summary)
    session = fastf1.get_session(args.year, args.round, "R")

    # Pre-race safety: On Friday, laps/results aren't available yet.
    # We load metadata first to see if we can proceed with a full sync.
    try:
        session.load(laps=True, telemetry=False, weather=False)
        is_post_race = not session.laps.empty
    except Exception as e:
        logger.info("Post-race data not yet available (expected on Friday): %s", e)
        session.load(laps=False, telemetry=False, weather=False)
        is_post_race = False

    # Calendar-drift safety: retry by event name when the round lookup found no
    # laps. See _load_by_event_name_fallback for the full rationale.
    if not is_post_race:
        session, is_post_race = _load_by_event_name_fallback(
            args.year, race_info["name"], session
        )

    # ── External weather override (pre-race forecast mode) ────────────────────
    # When running pre-race (Friday forecast), FastF1 has no historical weather
    # for the upcoming session. We call the free Open-Meteo API to inject
    # AirTemp, TrackTemp, and Rainfall so downstream feature pipelines have
    # real environmental context instead of silent NaN gaps.
    #
    # This override is applied only when is_post_race=False; post-race audit
    # runs always use authoritative FastF1 telemetry weather data.
    external_weather: dict[str, object] | None = None
    if not is_post_race:
        try:
            event_date = session.event["EventDate"]
            # Prefer Location (city) over Country for finer geocoding accuracy
            event_city = str(
                session.event.get("Location", session.event.get("Country", ""))
            )
            date_str = (
                event_date.strftime("%Y-%m-%d")
                if hasattr(event_date, "strftime")
                else str(event_date)[:10]
            )
            logger.info(
                "Pre-race mode: fetching Open-Meteo forecast for %s on %s",
                event_city,
                date_str,
            )
            external_weather = get_forecast(event_city, date_str)
            if external_weather:
                logger.info(
                    "Weather override active: AirTemp=%.1f°C, TrackTemp=%.1f°C, Rainfall=%s",
                    external_weather.get("AirTemp_mean", float("nan")),
                    external_weather.get("TrackTemp_mean", float("nan")),
                    external_weather.get("Rainfall_any", False),
                )
            else:
                logger.warning(
                    "Open-Meteo forecast unavailable for '%s' — weather features will be NaN.",
                    event_city,
                )
        except Exception as exc:
            logger.warning("External weather fetch failed (non-fatal): %s", exc)

    # Load circuit-specific configuration for Monaco-aware modelling.
    # Falls back to sensible defaults for unknown/new circuits.
    circuit_cfg = get_circuit_config(race_info["name"])

    logger.info(
        "Circuit config loaded: %s | laps=%d | overtake_difficulty=%.2f | "
        "type=%s | SC_prob=%.0f%%",
        race_info["name"],
        circuit_cfg.total_laps,
        circuit_cfg.overtake_difficulty,
        circuit_cfg.circuit_type,
        circuit_cfg.safety_car_probability * 100,
    )

    all_drivers = (
        session.results["Abbreviation"].tolist() if not session.results.empty else []
    )
    if not all_drivers:
        try:
            # Attempt 1: Get official entry list from event metadata
            all_drivers = session.event.get_entry_list()["Abbreviation"].tolist()
        except Exception:
            try:
                # Attempt 2: Inherit from the previous race in the same year
                prev_session = fastf1.get_session(args.year, args.round - 1, "R")
                prev_session.load(laps=False, telemetry=False, weather=False)
                all_drivers = prev_session.results["Abbreviation"].tolist()
                logger.info("Inherited driver list from Round %d", args.round - 1)
            except Exception:
                # Attempt 3: Professional 2024/2026 grid fallback
                all_drivers = [
                    "VER",
                    "PER",
                    "LEC",
                    "SAI",
                    "HAM",
                    "RUS",
                    "NOR",
                    "PIA",
                    "ALO",
                    "STR",
                    "GAS",
                    "OCO",
                    "ALB",
                    "SAR",
                    "TSU",
                    "RIC",
                    "BOT",
                    "ZHO",
                    "MAG",
                    "HUL",
                ]

    # Determine lap count: use actual telemetry post-race, circuit config pre-race.
    # Replaces the generic hardcoded fallback of 50 laps, which is wrong for
    # Monaco (78), Belgium (44), Austria (71), etc.
    if is_post_race:
        total_laps = int(session.laps["LapNumber"].max())
    else:
        total_laps = circuit_cfg.total_laps
        logger.info("Pre-race mode: using circuit config lap count: %d", total_laps)

    # 1. Results (Skip if pre-race)
    if is_post_race:
        import pandas as pd

        results_data = []
        for _, r in session.results.iterrows():
            pos = int(r["Position"]) if not pd.isna(r["Position"]) else None
            time_str = ""
            if not pd.isna(r["Time"]):
                ts = r["Time"].total_seconds()
                if pos == 1:
                    h = int(ts // 3600)
                    m = int((ts % 3600) // 60)
                    s = ts % 60
                    time_str = f"{h}:{m:02d}:{s:06.3f}"
                else:
                    time_str = f"+{ts:.3f}s"
            else:
                time_str = (
                    str(r["Status"]) if r["Status"] not in ["Finished", ""] else ""
                )

            results_data.append(
                {
                    "position": pos,
                    "driver": r["Abbreviation"],
                    "team": r["TeamName"],
                    "status": r["Status"],
                    "time": time_str,
                }
            )

        fastest_lap_data = None
        try:
            if not session.laps.empty:
                fl = session.laps.pick_fastest()
                if not fl.empty:
                    fl_driver = fl["Driver"]
                    fl_time = fl["LapTime"].total_seconds()
                    mins = int(fl_time // 60)
                    secs = fl_time % 60
                    time_fmt = f"{mins}:{secs:06.3f}" if mins > 0 else f"{secs:.3f}s"
                    fastest_lap_data = {
                        "driver": fl_driver,
                        "time": time_fmt,
                        "time_s": fl_time,
                    }
        except Exception as e:
            logger.debug("Could not extract fastest lap: %s", e)

        save_artifact(
            {"fastest_lap": fastest_lap_data, "results": results_data},
            f"actual_results_round_{args.round}.json",
            args.year,
            race_info["dir"],
        )

    # 2. Lap Positions (Actual AND Predicted)
    import pandas as pd

    predictions_path = (
        REPORTS_BASE / str(args.year) / race_info["dir"] / "results" / "predictions.csv"
    )
    predicted_order = []
    if predictions_path.exists():
        preds_df = pd.read_csv(predictions_path)
        predicted_order = rank_predicted_drivers(preds_df)
    else:
        predicted_order = all_drivers

    if is_post_race:
        save_artifact(
            generate_lap_data(session, all_drivers, total_laps),
            f"lap_positions_round_{args.round}.json",
            args.year,
            race_info["dir"],
        )

    save_artifact(
        generate_predicted_lap_data(
            session,
            all_drivers,
            total_laps,
            predicted_order,
            preds_df=preds_df if predictions_path.exists() else None,
        ),
        f"predicted_lap_positions_round_{args.round}.json",
        args.year,
        race_info["dir"],
    )

    # 3. Tyre
    def process_tyre_data(
        limit: int = 18, is_predicted: bool = False
    ) -> dict[str, Any]:
        data: list[dict[str, Any]] = []
        compound_colors = {
            "SOFT": "#ef4444",
            "MEDIUM": "#facc15",
            "HARD": "#f8fafc",
            "INTERMEDIATE": "#22c55e",
            "WET": "#3b82f6",
        }
        # The Predicted tyre chart must describe the same roster as the
        # Predicted table: drivers the model never scored (DNS) must not get
        # fabricated stints. The Actual chart keeps only drivers who completed
        # at least one lap, which drops DNS entries with empty stints.
        predicted_roster = list(
            dict.fromkeys(driver for driver in predicted_order if driver in all_drivers)
        )
        roster = predicted_roster if is_predicted else all_drivers
        for drv in roster[:limit]:
            team = DRIVER_2026_TEAMS.get(drv, "TBD")
            full_name = drv
            stint_info = []

            try:
                if not session.laps.empty:
                    drv_laps = session.laps.pick_drivers(drv)
                    if not drv_laps.empty:
                        team = drv_laps["Team"].iloc[0]
                        stints = (
                            drv_laps[["Stint", "Compound", "LapNumber"]]
                            .groupby(["Stint", "Compound"], sort=False)
                            .count()
                            .reset_index()
                        )
                        res_row = session.results[
                            session.results["Abbreviation"] == drv
                        ]
                        full_name = (
                            res_row["FullName"].iloc[0] if not res_row.empty else drv
                        )
                        stint_info = [
                            {
                                "stint": int(r["Stint"]),
                                "compound": str(r["Compound"]).upper(),
                                "laps": int(r["LapNumber"]),
                                "color": compound_colors.get(
                                    str(r["Compound"]).upper(), "#888888"
                                ),
                            }
                            for _, r in stints.iterrows()
                        ]
            except Exception as e:
                logger.debug("Could not process stint for %s: %s", drv, e)

            data.append(
                {
                    "driver": drv,
                    "fullName": full_name,
                    "team": team,
                    "stints": stint_info,
                }
            )

        if not is_predicted:
            data = [entry for entry in data if entry["stints"]]

        if is_predicted:
            if weather_intelligence.risk_level in (RISK_WET, RISK_MIXED):
                predicted_stints = _predicted_weather_strategy_stints(
                    total_laps, weather_intelligence, compound_colors
                )
                strategy_label = "Weather-Adjusted"
                n_stops = len(predicted_stints) - 1
            else:
                strategy = circuit_cfg.typical_strategy
                n_stops = len(strategy) - 1
                base_stint_laps = total_laps // len(strategy)
                remainder = total_laps - base_stint_laps * len(strategy)
                predicted_stints = []
                for i, compound in enumerate(strategy):
                    stint_laps = base_stint_laps + (
                        remainder if i == len(strategy) - 1 else 0
                    )
                    predicted_stints.append(
                        {
                            "stint": i + 1,
                            "compound": compound,
                            "laps": stint_laps,
                            "color": compound_colors.get(compound, "#888888"),
                        }
                    )
                strategy_label = circuit_cfg.strategy_label

            for d in data:
                d["stints"] = [stint.copy() for stint in predicted_stints]

            logger.info(
                "Predicted tyre strategy for %s: %s (%d stop%s, %d laps)",
                race_info["name"],
                strategy_label,
                n_stops,
                "s" if n_stops != 1 else "",
                total_laps,
            )
            data.sort(
                key=lambda x: (
                    predicted_order.index(x["driver"])
                    if x["driver"] in predicted_order
                    else 99
                )
            )

        insight_filename = (
            f"{'predicted_' if is_predicted else ''}"
            f"tyre_intelligence_round_{args.round}.json"
        )
        insight = (
            f"Strategic Intelligence Report: Telemetry analysis of stint-loading and compound degradation for the {session.event['EventName']} is currently being synchronized with AI predictive models. "
            "Full strategic narrative will be available shortly."
        )
        if args.skip_ai:
            preserved = _preservable_insight(
                insight_filename, args.year, race_info["dir"]
            )
            if preserved:
                insight = preserved
                logger.info(
                    "Preserved existing %s tyre strategy insight for R%02d",
                    "predicted" if is_predicted else "actual",
                    args.round,
                )
        if ai_model:
            logger.info(
                "Generating AI strategy insight (%s) with Gemini models: %s",
                "Predicted" if is_predicted else "Actual",
                ", ".join(ai_model_names),
            )
            stint_summary = ", ".join(
                [
                    f"{d['driver']} ({'-'.join([s['compound'][0] for s in d['stints']])})"
                    for d in data[:5]
                ]
            )
            prompt_type = (
                "predicted optimal strategy"
                if is_predicted
                else "actual post-race strategy analysis"
            )
            # Inject circuit-specific context so Gemini's narrative is
            # technically accurate (critical for Monaco vs. generic circuits).
            circuit_context = (
                f" Circuit characteristics: {circuit_cfg.circuit_type} circuit, "
                f"overtake difficulty {circuit_cfg.overtake_difficulty:.0%}, "
                f"safety car probability {circuit_cfg.safety_car_probability:.0%}, "
                f"pit loss time {circuit_cfg.pit_loss_time_s:.1f}s, "
                f"tyre wear mode: {circuit_cfg.tyre_wear_type}."
            )
            prompt = (
                f"Write a professional 2-sentence F1 strategy intelligence report for the "
                f"{session.event['EventName']} 2026 ({prompt_type}). "
                f"Top 5 drivers stints: {stint_summary}.{circuit_context} "
                f"Be highly analytical like an F1 race engineer. Do not use markdown."
            )
            if is_predicted:
                prompt = f"{prompt} {_weather_prompt_context(weather_intelligence)}"
            res = call_ai_with_retry(
                prompt,
                ai_model,
                ai_model_names,
                retries=settings.gemini_retries,
            )
            if res:
                insight = res
            else:
                # Gemini failed (quota, outage). Never overwrite a real insight
                # with the placeholder: that is how R7-R21 stayed broken behind
                # green jobs.
                preserved = _preservable_insight(
                    insight_filename, args.year, race_info["dir"]
                )
                if preserved:
                    insight = preserved
                    logger.warning(
                        "Gemini returned no %s strategy insight for R%02d; "
                        "preserving the existing AI insight instead of writing "
                        "placeholder copy.",
                        "predicted" if is_predicted else "actual",
                        args.round,
                    )
                else:
                    logger.warning(
                        "Gemini returned no %s strategy insight for R%02d and no "
                        "previous insight exists; writing placeholder copy.",
                        "predicted" if is_predicted else "actual",
                        args.round,
                    )

        strategy_label = circuit_cfg.strategy_label
        avg_pit = f"{circuit_cfg.pit_loss_time_s:.1f}s"
        return {
            "gp": session.event["EventName"],
            "year": args.year,
            "total_laps": total_laps,
            "winning_strategy": f"{strategy_label} (1-stop)"
            if not is_predicted
            else (
                f"AI Weather-Adjusted ({weather_intelligence.risk_level})"
                if weather_intelligence.risk_level in (RISK_WET, RISK_MIXED)
                else f"AI Optimal ({strategy_label})"
            ),
            "avg_pit_stop": avg_pit
            if not is_predicted
            else f"{circuit_cfg.pit_loss_time_s + 0.5:.1f}s (Est.)",
            "weather_intelligence": weather_intelligence.as_dict()
            if is_predicted
            else None,
            "proven_strategy_insight": insight,
            "drivers": data,
        }

    if is_post_race:
        save_artifact(
            process_tyre_data(22, is_predicted=False),
            f"tyre_intelligence_round_{args.round}.json",
            args.year,
            race_info["dir"],
        )

    save_artifact(
        process_tyre_data(22, is_predicted=True),
        f"predicted_tyre_intelligence_round_{args.round}.json",
        args.year,
        race_info["dir"],
    )

    # 4. AI Narratives
    fallback = (
        f"### [STRATEGIC INTELLIGENCE] {session.event['EventName']} Narrative Synthesis Underway\n\n"
        f"Technical analysis of the delta between **Actual Race Telemetry** and **Predictive ML Simulations** for the {session.event['EventName']} is currently being synthesized. "
        "Our engineering team is validating stint-loading data, track-specific degradation curves, and overtake-probability maps. "
        "The full strategic narrative will be published once the cross-verification between real-world results and AI simulations is complete."
    )
    if ai_model:
        if args.swarm:
            logger.info("Generating Phase 13 Agentic Swarms Master Intelligence Report")
            if settings.gemini_api_key:
                os.environ["GEMINI_API_KEY"] = settings.gemini_api_key
        else:
            logger.info(
                "Generating legacy AI reports with Gemini models: %s",
                ", ".join(ai_model_names),
            )

        # Load SHAP metadata for technical reasoning
        shap_file = (
            REPORTS_BASE
            / str(args.year)
            / race_info["dir"]
            / "results"
            / "shap_metadata.json"
        )
        shap_context = ""
        if shap_file.exists():
            with shap_file.open() as f:
                shap_data = json.load(f)
                shap_context = "\nMODEL EXPLAINABILITY DATA (SHAP):\n"
                for feat, impact in shap_data.items():
                    shap_context += (
                        f"- Feature '{feat}': Relative Impact {impact:.4f}\n"
                    )

        # Build circuit-specific context string for both actual and predicted prompts.
        # This is the key differentiator for Monaco vs. generic circuits.
        circuit_context_for_prompt = (
            f"Circuit profile: {circuit_cfg.circuit_type.upper()} street circuit "
            if circuit_cfg.is_street_circuit
            else f"Circuit profile: {circuit_cfg.circuit_type.upper()} permanent circuit "
        )
        circuit_context_for_prompt += (
            f"| Overtake difficulty: {circuit_cfg.overtake_difficulty:.0%} "
            f"| Safety car probability: {circuit_cfg.safety_car_probability:.0%} "
            f"| Pit loss time: {circuit_cfg.pit_loss_time_s:.1f}s "
            f"| Tyre wear mode: {circuit_cfg.tyre_wear_type} "
            f"| Typical strategy: {circuit_cfg.strategy_label}"
        )

        if is_post_race:
            actual_prompt = (
                f"TECHNICAL RACE ANALYSIS: {session.event['EventName']} 2026. "
                f"Actual Results: {session.results.head(10)[['Abbreviation', 'Position']].to_string()}. "
                f"{shap_context}"
                f"\nCIRCUIT CONTEXT: {circuit_context_for_prompt}\n"
                "\nINSTRUCTIONS:\n"
                "Write a professional, high-level technical breakdown of the race. "
                "Use the SHAP data provided to explain *why* the performance hierarchies shifted (e.g., if 'TrackTemp' has high impact, discuss thermal management). "
                "Factor in the circuit-specific characteristics: on a high-overtake-difficulty circuit like Monaco, emphasise qualifying impact and safety car strategy pivots. "
                "Do not use the phrase 'Expert F1 Analysis' or generic filler. "
                "Structure the report using professional numbered headers (1. Stint Dynamics & Tire Management, 2. Aerodynamic Efficiency & Car Performance, 3. Driver Performance Deltas) "
                "with detailed technical bullet points. Focus on stint dynamics, aerodynamic efficiency, and driver performance deltas."
            )
            report: str | None = None
            if args.swarm:
                actual_telemetry = (
                    session.results.head(10)[["Abbreviation", "Position"]].to_string()
                    + shap_context
                )
                report = asyncio.run(
                    coordinator_agent_run(
                        telemetry_data=actual_telemetry,
                        circuit_context=circuit_context_for_prompt,
                        weather_context=_weather_prompt_context(weather_intelligence),
                    )
                )
            else:
                report = call_ai_with_retry(
                    actual_prompt,
                    ai_model,
                    ai_model_names,
                    retries=settings.gemini_retries,
                )
            save_artifact(
                report or fallback,
                f"report_round_{args.round}.md",
                args.year,
                race_info["dir"],
                False,
            )

        # Load predicted order for the predicted report
        pred_file = (
            REPORTS_BASE
            / str(args.year)
            / race_info["dir"]
            / "results"
            / "predictions.csv"
        )
        pred_results_str = ""
        if pred_file.exists():
            import pandas as pd

            pred_df = pd.read_csv(pred_file).sort_values("predicted_laptime_xgb_s")
            pred_results_str = pred_df.head(10)[
                ["Driver", "predicted_laptime_xgb_s"]
            ].to_string()
        else:
            pred_results_str = "No prediction data available."

        predicted_prompt = (
            f"PREDICTIVE ML SIMULATION ANALYSIS: {session.event['EventName']} 2026. "
            f"AI Simulated Results: {pred_results_str}. "
            f"{shap_context}"
            f"\nCIRCUIT CONTEXT: {circuit_context_for_prompt}\n"
            f"\n{_weather_prompt_context(weather_intelligence)}"
            "\nINSTRUCTIONS:\n"
            "Write a serious, high-level technical breakdown of these simulated results. "
            "Use the provided SHAP importance values to justify the model's predictions. "
            "Explicitly account for rain probability, track temperature, humidity, and wind risk when discussing tyre warm-up, degradation, and stint flexibility. "
            "Factor in the circuit-specific characteristics when explaining predictions: "
            "for high overtake_difficulty circuits, GridPosition should be heavily weighted; "
            "for street circuits, pit_loss_time and safety_car_probability dominate strategy. "
            "Explain how the top features (like Aero_Profile or TireLife) drove the predicted gaps. "
            "Structure the report using professional numbered headers (1. Stint Dynamics & Tire Management, 2. Aerodynamic Efficiency & Car Performance, 3. Driver Performance Deltas) "
            "with detailed technical bullet points. Focus on why the ML model predicted these specific stint dynamics and aerodynamic efficiencies compared to typical expectations."
        )
        pred_report: str | None = None
        if args.swarm:
            pred_telemetry = pred_results_str + shap_context
            pred_report = asyncio.run(
                coordinator_agent_run(
                    telemetry_data=pred_telemetry,
                    circuit_context=circuit_context_for_prompt,
                    weather_context=_weather_prompt_context(weather_intelligence),
                )
            )
        else:
            pred_report = call_ai_with_retry(
                predicted_prompt,
                ai_model,
                ai_model_names,
                retries=settings.gemini_retries,
            )

        save_artifact(
            pred_report or fallback,
            f"predicted_report_round_{args.round}.md",
            args.year,
            race_info["dir"],
            False,
        )
    else:
        # Without a Gemini key the narrative block used to be skipped entirely,
        # leaving the Actual tab with an empty report. Write the documented
        # fallback copy instead so the page never renders blank prose.
        if args.skip_ai:
            logger.info(
                "AI narration disabled (--skip-ai); keeping existing narratives for round %d.",
                args.round,
            )
            narrative_files = [f"predicted_report_round_{args.round}.md"]
            if is_post_race:
                narrative_files.insert(0, f"report_round_{args.round}.md")
            for filename in narrative_files:
                if (
                    _existing_text_artifact(filename, args.year, race_info["dir"])
                    is None
                ):
                    save_artifact(
                        fallback, filename, args.year, race_info["dir"], False
                    )
        else:
            logger.warning(
                "No Gemini client configured; writing fallback narrative copy for round %d.",
                args.round,
            )
            if is_post_race:
                save_artifact(
                    fallback,
                    f"report_round_{args.round}.md",
                    args.year,
                    race_info["dir"],
                    False,
                )
            save_artifact(
                fallback,
                f"predicted_report_round_{args.round}.md",
                args.year,
                race_info["dir"],
                False,
            )

    logger.info("Round %d fully processed with Pro F1 Styles.", args.round)

    # ── Jolpica: championship standings (pre- and post-race) ──────────────────
    # Championship standings are cumulative season totals and are meaningful
    # both before a race (standings going into the weekend) and after (updated
    # after each round).  Non-fatal: a Jolpica outage must never abort the
    # main pipeline.
    try:
        logger.info("Fetching Jolpica championship standings for R%02d", args.round)
        driver_standings = fetch_driver_standings(args.year, args.round)
        constructor_standings = fetch_constructor_standings(args.year, args.round)
        if driver_standings or constructor_standings:
            championship_data = build_championship_standings(
                driver_standings=driver_standings,
                constructor_standings=constructor_standings,
                event_name=race_info["name"],
                year=args.year,
                round_number=args.round,
            )
            save_artifact(
                championship_data,
                f"championship_standings_round_{args.round}.json",
                args.year,
                race_info["dir"],
            )
            logger.info("Championship standings artifact written for R%02d", args.round)
        else:
            logger.warning(
                "Jolpica returned no standings for %d R%02d — skipping artifact.",
                args.year,
                args.round,
            )
    except Exception as exc:
        logger.warning("Jolpica standings fetch failed (non-fatal): %s", exc)

    # ── OpenF1: intervals, pit stops, overtakes, team radio & fallbacks ──────
    # OpenF1 historical data is free once the session completes. Resolve the
    # session key once and reuse it across all OpenF1 endpoints + telemetry
    # fallback.  Non-fatal.
    openf1_session_key: int | None = None
    openf1_drivers_meta: list[dict[str, Any]] = []
    if is_post_race:
        try:
            logger.info(
                "Fetching OpenF1 session_key for %d R%02d", args.year, args.round
            )
            session_key = get_session_key(
                args.year, args.round, event_name=race_info["name"]
            )
            openf1_session_key = session_key
            if session_key is not None:
                # Fetch OpenF1 endpoints in sequence (client enforces <=2.5 req/s).
                intervals_data = fetch_intervals(session_key)
                pit_data = fetch_pit_stops(session_key)
                rc_data = fetch_race_control(session_key)
                overtakes_data = fetch_overtakes(session_key)
                radio_data = fetch_team_radio(session_key)
                laps_data = fetch_laps(session_key) if radio_data else []

                # Resolve driver abbreviations from OpenF1 /drivers endpoint.
                # On failure, abbreviations fall back to driver numbers (graceful).
                from f1_predictions.ingestion.openf1_client import _get

                try:
                    drivers_meta = _get("/drivers", {"session_key": session_key})
                except Exception:
                    drivers_meta = []
                openf1_drivers_meta = drivers_meta

                if intervals_data:
                    gap_data = build_gap_to_leader(
                        intervals=intervals_data,
                        race_control=rc_data,
                        drivers_meta=drivers_meta,
                        event_name=race_info["name"],
                        year=args.year,
                    )
                    save_artifact(
                        gap_data,
                        f"gap_to_leader_round_{args.round}.json",
                        args.year,
                        race_info["dir"],
                    )
                    logger.info("Gap-to-leader artifact written for R%02d", args.round)
                else:
                    logger.warning(
                        "OpenF1 intervals empty for session_key=%d — skipping gap artifact.",
                        session_key,
                    )

                if pit_data:
                    pit_efficiency = build_pit_stop_efficiency(
                        pit_stops=pit_data,
                        drivers_meta=drivers_meta,
                        event_name=race_info["name"],
                        year=args.year,
                    )
                    save_artifact(
                        pit_efficiency,
                        f"pit_stops_round_{args.round}.json",
                        args.year,
                        race_info["dir"],
                    )
                    logger.info(
                        "Pit-stop efficiency artifact written for R%02d", args.round
                    )
                else:
                    logger.warning(
                        "OpenF1 pit data empty for session_key=%d — skipping pit artifact.",
                        session_key,
                    )

                if overtakes_data:
                    overtakes_artifact = build_overtakes_racecraft(
                        overtakes=overtakes_data,
                        drivers_meta=drivers_meta,
                        event_name=race_info["name"],
                        year=args.year,
                        round_number=args.round,
                    )
                    save_artifact(
                        overtakes_artifact,
                        f"overtakes_round_{args.round}.json",
                        args.year,
                        race_info["dir"],
                    )
                    logger.info("Overtakes artifact written for R%02d", args.round)

                if radio_data:
                    radio_artifact = build_team_radio(
                        radio_rows=radio_data,
                        drivers_meta=drivers_meta,
                        laps_rows=laps_data,
                        event_name=race_info["name"],
                        year=args.year,
                        round_number=args.round,
                    )
                    if radio_artifact["clips"]:
                        save_artifact(
                            radio_artifact,
                            f"team_radio_round_{args.round}.json",
                            args.year,
                            race_info["dir"],
                        )
                        logger.info(
                            "Team radio artifact written for R%02d (%d clips)",
                            args.round,
                            radio_artifact["clip_count"],
                        )

                # Resilience fallback: if FastF1 tyre intelligence is missing,
                # reconstruct stints from OpenF1 /v1/stints.
                tyre_summary_path = (
                    settings.reports_dir
                    / str(args.year)
                    / "summaries"
                    / f"tyre_intelligence_round_{args.round}.json"
                )
                if not tyre_summary_path.exists():
                    stints_data = fetch_stints(session_key)
                    if stints_data:
                        tyre_fallback = build_stints_tyre_fallback(
                            stints=stints_data,
                            drivers_meta=drivers_meta,
                            event_name=race_info["name"],
                            year=args.year,
                        )
                        save_artifact(
                            tyre_fallback,
                            f"tyre_intelligence_round_{args.round}.json",
                            args.year,
                            race_info["dir"],
                        )
                        logger.info(
                            "OpenF1 stints fallback written for R%02d", args.round
                        )

                # Resilience fallback: if external weather forecast was unavailable,
                # persist measured post-race weather from OpenF1 /v1/weather.
                if getattr(weather_intelligence, "provider", "") == "unavailable":
                    of1_weather = fetch_weather(session_key)
                    if of1_weather:
                        weather_fallback = build_weather_fallback(
                            weather_rows=of1_weather,
                            event_name=race_info["name"],
                            year=args.year,
                            target_date=race_info.get("event_date"),
                        )
                        save_artifact(
                            weather_fallback,
                            f"weather_intelligence_round_{args.round}.json",
                            args.year,
                            race_info["dir"],
                        )
                        logger.info(
                            "OpenF1 weather fallback written for R%02d", args.round
                        )
            else:
                logger.warning(
                    "OpenF1 session_key not found for %d R%02d — skipping OpenF1 artifacts.",
                    args.year,
                    args.round,
                )
        except Exception as exc:
            logger.warning("OpenF1 artifact generation failed (non-fatal): %s", exc)

    # ── FastF1 Telemetry + TUM Racetrack DB geometry (with OpenF1 fallback) ───
    # Pre-race: emits TUM circuit geometry (drivers=[]).
    # Post-race: adds resampled fastest-lap telemetry for top-5 finishers,
    # falling back to OpenF1 /laps + /car_data + /location if FastF1 fails.
    try:
        logger.info("Building telemetry & track map artifact for R%02d", args.round)
        telemetry_track = build_telemetry_and_track(
            session=session,
            event_name=race_info["name"],
            year=args.year,
            round_number=args.round,
            is_post_race=is_post_race,
            openf1_session_key=openf1_session_key,
            openf1_drivers_meta=openf1_drivers_meta,
        )
        if telemetry_track is not None:
            save_artifact(
                telemetry_track,
                f"telemetry_track_round_{args.round}.json",
                args.year,
                race_info["dir"],
            )
            logger.info("Telemetry & track map artifact written for R%02d", args.round)
    except Exception as exc:
        logger.warning("Telemetry & track map generation failed (non-fatal): %s", exc)

    # ── Cloud cache post-run upload ───────────────────────────────────────────
    # Zip and upload the updated FastF1 cache so newly-fetched session data
    # persists for subsequent serverless runs. This is non-fatal: a failed
    # upload means the next run will have a slightly cold cache, not a failure.
    if args.use_cloud_cache:
        logger.info("Cloud cache: uploading post-run cache to Supabase S3...")
        upload_cache(settings.fastf1_cache_dir)


if __name__ == "__main__":
    main()
