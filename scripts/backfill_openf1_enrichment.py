"""Backfill OpenF1 overtakes, team radio, and weather fallbacks for a season.

Usage:
    uv run python scripts/backfill_openf1_enrichment.py --year 2026
    uv run python scripts/backfill_openf1_enrichment.py --year 2026 --rounds 22 23 --publish
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from f1_predictions.ingestion.openf1_client import (
    _get,
    build_overtakes_racecraft,
    build_team_radio,
    build_weather_fallback,
    fetch_laps,
    fetch_overtakes,
    fetch_team_radio,
    fetch_weather,
    get_session_key,
)
from f1_predictions.utils.artifact_schemas import validate_artifact_file
from f1_predictions.utils.dashboard_publish import publish_dashboard_data
from f1_predictions.utils.logging_setup import (
    configure_root_pipeline_logger,
    get_logger,
)

logger = get_logger(__name__)


def _write_validated(path: Path, payload: dict[str, object]) -> None:
    """Persist JSON artifact and validate against Pydantic v2 contracts."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    validate_artifact_file(path)


def backfill_season(
    reports_dir: Path,
    year: int,
    rounds_filter: list[int] | None = None,
) -> dict[str, int]:
    """Backfill overtakes, team radio, and unavailable weather JSONs for a season."""
    season_dir = reports_dir / str(year)
    cal_path = season_dir / "calendar.json"
    if not cal_path.exists():
        msg = f"Calendar file not found: {cal_path}"
        raise FileNotFoundError(msg)

    calendar = json.loads(cal_path.read_text(encoding="utf-8"))
    races = calendar.get("races", [])
    summaries_dir = season_dir / "summaries"
    summaries_dir.mkdir(parents=True, exist_ok=True)

    stats = {"overtakes": 0, "team_radio": 0, "weather_fallback": 0, "skipped": 0}

    for race in races:
        round_num = int(race["round"])
        if rounds_filter and round_num not in rounds_filter:
            continue
        event_name = str(race["name"])
        event_date = race.get("date")
        session_key = get_session_key(year, round_num, event_name=event_name)
        if session_key is None:
            logger.warning(
                "R%02d (%s): OpenF1 session_key not found", round_num, event_name
            )
            stats["skipped"] += 1
            continue

        try:
            drivers_meta = _get("/drivers", {"session_key": session_key})
        except Exception:
            drivers_meta = []

        overtakes_raw = fetch_overtakes(session_key)
        if overtakes_raw:
            overtakes_payload = build_overtakes_racecraft(
                overtakes=overtakes_raw,
                drivers_meta=drivers_meta,
                event_name=event_name,
                year=year,
                round_number=round_num,
            )
            _write_validated(
                summaries_dir / f"overtakes_round_{round_num}.json",
                overtakes_payload,
            )
            stats["overtakes"] += 1

        radio_raw = fetch_team_radio(session_key)
        if radio_raw:
            laps_raw = fetch_laps(session_key)
            radio_payload = build_team_radio(
                radio_rows=radio_raw,
                drivers_meta=drivers_meta,
                laps_rows=laps_raw,
                event_name=event_name,
                year=year,
                round_number=round_num,
            )
            if radio_payload["clips"]:
                _write_validated(
                    summaries_dir / f"team_radio_round_{round_num}.json",
                    radio_payload,
                )
                stats["team_radio"] += 1

        weather_path = summaries_dir / f"weather_intelligence_round_{round_num}.json"
        needs_weather = not weather_path.exists()
        if not needs_weather:
            try:
                existing = json.loads(weather_path.read_text(encoding="utf-8"))
                needs_weather = existing.get("provider") == "unavailable"
            except Exception:
                needs_weather = True
        if needs_weather:
            weather_raw = fetch_weather(session_key)
            if weather_raw:
                weather_payload = build_weather_fallback(
                    weather_rows=weather_raw,
                    event_name=event_name,
                    year=year,
                    target_date=str(event_date) if event_date else None,
                )
                _write_validated(weather_path, weather_payload)
                stats["weather_fallback"] += 1

        logger.info(
            "Backfilled R%02d (%s): overtakes=%d radio=%d",
            round_num,
            event_name,
            len(overtakes_raw),
            len(radio_raw),
        )

    return stats


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    configure_root_pipeline_logger()
    parser = argparse.ArgumentParser(
        description="Backfill OpenF1 overtakes, team radio, and weather fallbacks."
    )
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--reports-dir", type=Path, default=Path("reports"))
    parser.add_argument("--rounds", type=int, nargs="*", default=None)
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--bucket", type=str, default=None)
    args = parser.parse_args(argv)

    stats = backfill_season(args.reports_dir, args.year, args.rounds)
    logger.info("Backfill summary: %s", stats)

    if args.publish:
        result = publish_dashboard_data(
            args.reports_dir, args.year, bucket_name=args.bucket
        )
        logger.info("Published dashboard bundle: %d files", result["published"])

    return 0


if __name__ == "__main__":
    sys.exit(main())
