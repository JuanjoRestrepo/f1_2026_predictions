"""Post-race calibration history builder.

Aggregates round-by-round prediction accuracy metrics (Spearman rank
correlation, Top-3 / podium accuracy, Top-10 accuracy, winner match, and
lap-time MAE when available) from ``reports/<year>/`` into
``reports/<year>/summaries/model_accuracy_history.json`` so the dashboard can
render the historical accuracy trend across the season.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pandas as pd

from f1_predictions.evaluation.post_race_verdict import (
    compute_verdict,
    load_predictions,
)
from f1_predictions.utils.logging_setup import get_logger

logger = get_logger(__name__)

_ACTUAL_ROUND_RE = re.compile(r"^actual_results_round_(\d+)\.json$")


def _load_calendar_dirs(season_dir: Path) -> dict[int, tuple[str, str]]:
    """Map round number -> ``(event_name, dir_name)`` from ``calendar.json``."""
    cal_path = season_dir / "calendar.json"
    if not cal_path.exists():
        return {}
    try:
        raw = json.loads(cal_path.read_text(encoding="utf-8"))
        mapping: dict[int, tuple[str, str]] = {}
        for entry in raw.get("races", []):
            r_num = entry.get("round")
            name = entry.get("name")
            dir_name = entry.get("dir")
            if (
                isinstance(r_num, int)
                and isinstance(name, str)
                and isinstance(dir_name, str)
            ):
                mapping[r_num] = (name, dir_name)
    except Exception as exc:
        logger.warning("Failed to parse calendar.json for accuracy history: %s", exc)
        return {}
    else:
        return mapping


def build_accuracy_history(reports_dir: Path, season: int) -> dict[str, Any]:
    """Compute historical model accuracy across all completed rounds.

    Args:
        reports_dir: Root reports directory (e.g. ``Path("reports")``).
        season: Championship year (e.g. ``2026``).

    Returns:
        Dictionary matching ``model_accuracy_history.json`` schema.
    """
    season_dir = reports_dir / str(season)
    summaries_dir = season_dir / "summaries"
    if not summaries_dir.exists():
        return {"year": season, "rounds": [], "summary": {}}

    calendar = _load_calendar_dirs(season_dir)
    rounds_out: list[dict[str, Any]] = []

    actual_files: list[tuple[int, Path]] = []
    for path in summaries_dir.iterdir():
        match = _ACTUAL_ROUND_RE.match(path.name)
        if match:
            actual_files.append((int(match.group(1)), path))

    for round_num, actual_path in sorted(actual_files):
        cal_info = calendar.get(round_num)
        if cal_info is None:
            continue
        event_name, dir_name = cal_info
        preds_path = season_dir / dir_name / "results" / "predictions.csv"
        if not preds_path.exists():
            continue

        try:
            preds_df = load_predictions(preds_path)
            actual_raw = json.loads(actual_path.read_text(encoding="utf-8"))
            results_rows = actual_raw.get("results", [])
            if not results_rows:
                continue

            actual_records = [
                {
                    "Abbreviation": str(row.get("driver", "")),
                    "Position": int(row["position"]),
                    "FastestLapTime": pd.NaT,
                }
                for row in results_rows
                if row.get("driver") and isinstance(row.get("position"), int)
            ]
            if not actual_records:
                continue

            actuals_df = pd.DataFrame(actual_records)
            verdict = compute_verdict(preds_df, actuals_df, round_num, event_name)
            rounds_out.append(
                {
                    "round": round_num,
                    "event": event_name,
                    "spearman_rho": round(verdict.spearman_rho, 4),
                    "podium_accuracy_pct": round(verdict.podium_accuracy_pct, 1),
                    "top10_accuracy_pct": round(verdict.top10_accuracy_pct, 1),
                    "winner_correct": verdict.winner_correct,
                }
            )
        except Exception as exc:
            logger.warning("Skipping round %d in accuracy history: %s", round_num, exc)
            continue

    n_rounds = len(rounds_out)
    summary: dict[str, Any] = {}
    if n_rounds > 0:
        summary = {
            "rounds_evaluated": n_rounds,
            "avg_spearman_rho": round(
                sum(r["spearman_rho"] for r in rounds_out) / n_rounds, 4
            ),
            "avg_podium_accuracy_pct": round(
                sum(r["podium_accuracy_pct"] for r in rounds_out) / n_rounds, 1
            ),
            "avg_top10_accuracy_pct": round(
                sum(r["top10_accuracy_pct"] for r in rounds_out) / n_rounds, 1
            ),
            "winner_hit_rate_pct": round(
                sum(1 for r in rounds_out if r["winner_correct"]) / n_rounds * 100.0,
                1,
            ),
        }

    return {"year": season, "rounds": rounds_out, "summary": summary}


def write_accuracy_history(reports_dir: Path, season: int) -> Path:
    """Build and persist ``model_accuracy_history.json`` under ``summaries/``."""
    payload = build_accuracy_history(reports_dir, season)
    out_path = reports_dir / str(season) / "summaries" / "model_accuracy_history.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    logger.info(
        "Wrote model accuracy history (%d rounds) to %s",
        len(payload.get("rounds", [])),
        out_path,
    )
    return out_path
