"""Post-race calibration history builder with regime breakdown and bootstrap CIs.

Aggregates round-by-round prediction accuracy metrics (Spearman rank
correlation, Top-3 / podium accuracy, Top-10 accuracy, winner match, and
race regime classification) from ``reports/<year>/`` into
``reports/<year>/summaries/model_accuracy_history.json`` along with 95%
percentile bootstrap confidence intervals overall and per race regime
(``dry_green``, ``safety_car``, ``wet_mixed``).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pandas as pd

from f1_predictions.evaluation.bootstrap_metrics import bootstrap_mean_ci
from f1_predictions.evaluation.post_race_verdict import (
    compute_verdict,
    load_predictions,
)
from f1_predictions.simulation.strategy_mc import RaceRegime
from f1_predictions.utils.logging_setup import get_logger

logger = get_logger(__name__)

_ACTUAL_ROUND_RE = re.compile(r"^actual_results_round_(\d+)\.json$")
_SC_MENTION_RE = re.compile(r"\b(safety car|virtual safety car|vsc)\b", re.IGNORECASE)
_WET_COMPOUNDS: frozenset[str] = frozenset({"INTERMEDIATE", "INTER", "WET"})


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


def _classify_completed_round_regime(summaries_dir: Path, round_num: int) -> str:
    """Infer realized race regime (``wet_mixed`` > ``safety_car`` > ``dry_green``).

    Inspects actual tyre stints (INTERMEDIATE/WET usage), measured weather rain
    probability, and Safety Car / VSC flags in gap or race report artifacts.
    """
    # 1. Wet/Mixed check via actual tyre compounds or measured rain probability
    tyre_path = summaries_dir / f"tyre_intelligence_round_{round_num}.json"
    if tyre_path.exists():
        try:
            tyre_raw = json.loads(tyre_path.read_text(encoding="utf-8"))
            for drv in tyre_raw.get("drivers", []):
                for stint in drv.get("stints", []):
                    comp = str(stint.get("compound", "")).upper()
                    if comp in _WET_COMPOUNDS:
                        return RaceRegime.WET_MIXED.value
        except Exception as exc:
            logger.debug(
                "Could not inspect tyre regime for round %d: %s", round_num, exc
            )

    weather_path = summaries_dir / f"weather_intelligence_round_{round_num}.json"
    if weather_path.exists():
        try:
            w_raw = json.loads(weather_path.read_text(encoding="utf-8"))
            raw_prob = float(w_raw.get("rain_probability", 0.0) or 0.0)
            prob = raw_prob / 100.0 if raw_prob > 1.0 else raw_prob
            if prob >= 0.15:
                return RaceRegime.WET_MIXED.value
        except Exception as exc:
            logger.debug(
                "Could not inspect weather regime for round %d: %s", round_num, exc
            )

    # 2. Safety Car / VSC check via gap_to_leader neutralization bands or actual report
    gap_path = summaries_dir / f"gap_to_leader_round_{round_num}.json"
    if gap_path.exists():
        try:
            gap_raw = json.loads(gap_path.read_text(encoding="utf-8"))
            sc_laps = gap_raw.get("safety_car_laps") or gap_raw.get("vsc_laps") or []
            if isinstance(sc_laps, list) and len(sc_laps) > 0:
                return RaceRegime.SAFETY_CAR.value
        except Exception as exc:
            logger.debug(
                "Could not inspect gap SC laps for round %d: %s", round_num, exc
            )

    report_path = summaries_dir / f"report_round_{round_num}.md"
    if report_path.exists():
        try:
            text = report_path.read_text(encoding="utf-8")
            if _SC_MENTION_RE.search(text):
                return RaceRegime.SAFETY_CAR.value
        except Exception as exc:
            logger.debug(
                "Could not inspect report SC mentions for round %d: %s", round_num, exc
            )

    return RaceRegime.DRY_GREEN.value


def _summarize_regime_slice(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute point estimates and 95% bootstrap CIs for a subset of rounds."""
    n = len(rows)
    if n == 0:
        return {"rounds": 0}
    rhos = [float(r["spearman_rho"]) for r in rows]
    podiums = [float(r["podium_accuracy_pct"]) for r in rows]
    top10s = [float(r["top10_accuracy_pct"]) for r in rows]
    rho_bs = bootstrap_mean_ci(rhos)
    pod_bs = bootstrap_mean_ci(podiums)
    top10_bs = bootstrap_mean_ci(top10s)
    return {
        "rounds": n,
        "avg_spearman_rho": round(rho_bs.mean, 4),
        "spearman_rho_ci95": [round(rho_bs.ci95_low, 3), round(rho_bs.ci95_high, 3)],
        "avg_podium_accuracy_pct": round(pod_bs.mean, 1),
        "podium_accuracy_ci95": [round(pod_bs.ci95_low, 1), round(pod_bs.ci95_high, 1)],
        "avg_top10_accuracy_pct": round(top10_bs.mean, 1),
        "winner_hit_rate_pct": round(
            sum(1 for r in rows if r["winner_correct"]) / n * 100.0, 1
        ),
    }


def build_accuracy_history(reports_dir: Path, season: int) -> dict[str, Any]:
    """Compute historical model accuracy across all completed rounds.

    Includes 95% percentile bootstrap confidence intervals and a breakdown by
    realized race regime (``dry_green``, ``safety_car``, ``wet_mixed``).

    Args:
        reports_dir: Root reports directory (e.g. ``Path("reports")``).
        season: Championship year (e.g. ``2026``).

    Returns:
        Dictionary matching ``model_accuracy_history.json`` schema.
    """
    season_dir = reports_dir / str(season)
    summaries_dir = season_dir / "summaries"
    if not summaries_dir.exists():
        return {"year": season, "rounds": [], "summary": {}, "by_regime": {}}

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
            regime = _classify_completed_round_regime(summaries_dir, round_num)
            rounds_out.append(
                {
                    "round": round_num,
                    "event": event_name,
                    "regime": regime,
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
    by_regime: dict[str, dict[str, Any]] = {}
    if n_rounds > 0:
        overall = _summarize_regime_slice(rounds_out)
        summary = {
            "rounds_evaluated": n_rounds,
            "avg_spearman_rho": overall["avg_spearman_rho"],
            "spearman_rho_ci95": overall["spearman_rho_ci95"],
            "avg_podium_accuracy_pct": overall["avg_podium_accuracy_pct"],
            "podium_accuracy_ci95": overall["podium_accuracy_ci95"],
            "avg_top10_accuracy_pct": overall["avg_top10_accuracy_pct"],
            "winner_hit_rate_pct": overall["winner_hit_rate_pct"],
        }
        for regime_enum in (
            RaceRegime.DRY_GREEN,
            RaceRegime.SAFETY_CAR,
            RaceRegime.WET_MIXED,
        ):
            subset = [r for r in rounds_out if r.get("regime") == regime_enum.value]
            if subset:
                by_regime[regime_enum.value] = _summarize_regime_slice(subset)

    return {
        "year": season,
        "rounds": rounds_out,
        "summary": summary,
        "by_regime": by_regime,
    }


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
