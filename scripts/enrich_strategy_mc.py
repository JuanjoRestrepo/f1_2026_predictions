"""Enrich predicted tyre summaries with CRN Monte Carlo strategy & regime calibration.

Idempotent CLI that:
1. Runs the Common Random Numbers (CRN) Monte Carlo strategy engine
   (``f1_predictions.simulation.strategy_mc``) for every round in
   ``reports/<year>/summaries/predicted_tyre_intelligence_round_N.json``,
   parameterized by ``configs/config.yaml`` and measured/forecast rain
   probability from ``weather_intelligence_round_N.json``.
2. Rebuilds ``reports/<year>/summaries/model_accuracy_history.json`` with
   95% percentile bootstrap confidence intervals and realized race-regime
   breakdowns (``dry_green``, ``safety_car``, ``wet_mixed``).
3. Validates every written JSON artifact against Pydantic v2 contracts via
   ``validate_artifact_file()`` and optionally publishes the updated bundle
   to object storage (``f1-dashboard``).
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from f1_predictions.evaluation.accuracy_history import write_accuracy_history
from f1_predictions.simulation.strategy_mc import (
    DEFAULT_MC_BASE_SEED,
    DEFAULT_MC_SEEDS,
    build_circuit_sim_config,
    run_monte_carlo_strategy,
)
from f1_predictions.utils.artifact_schemas import validate_artifact_file
from f1_predictions.utils.dashboard_publish import publish_dashboard_data
from f1_predictions.utils.logging_setup import (
    configure_root_pipeline_logger,
    get_logger,
)

logger = get_logger(__name__)

_PRED_TYRE_RE = re.compile(r"^predicted_tyre_intelligence_round_(\d+)\.json$")


def _read_rain_probability(summaries_dir: Path, round_num: int) -> float:
    """Read rain probability in [0, 1] from weather_intelligence_round_N.json."""
    weather_path = summaries_dir / f"weather_intelligence_round_{round_num}.json"
    if not weather_path.exists():
        return 0.12
    try:
        raw = json.loads(weather_path.read_text(encoding="utf-8"))
        val = float(raw.get("rain_probability", 0.12) or 0.0)
        prob = val / 100.0 if val > 1.0 else val
        # Keep a small climate prior floor (0.05) for dry forecasts so MC
        # retains realistic low-probability weather sensitivity.
        return float(max(0.05, min(0.95, prob)))
    except Exception as exc:
        logger.debug("Fallback rain probability for round %d: %s", round_num, exc)
        return 0.12


def enrich_season_strategy_mc(
    reports_dir: Path,
    season: int,
    *,
    n_seeds: int = DEFAULT_MC_SEEDS,
) -> int:
    """Enrich all predicted tyre summaries and rebuild regime accuracy history."""
    summaries_dir = reports_dir / str(season) / "summaries"
    if not summaries_dir.exists():
        logger.warning("Summaries directory not found: %s", summaries_dir)
        return 0

    enriched = 0
    for path in sorted(summaries_dir.iterdir()):
        match = _PRED_TYRE_RE.match(path.name)
        if not match:
            continue
        round_num = int(match.group(1))
        payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        event_name = str(payload.get("gp", f"Round {round_num}"))
        total_laps = int(payload.get("total_laps") or 0) or None
        rain_prob = _read_rain_probability(summaries_dir, round_num)

        sim_cfg = build_circuit_sim_config(
            event_name,
            rain_probability=rain_prob,
            total_laps_override=total_laps,
        )
        mc_summary = run_monte_carlo_strategy(
            sim_cfg,
            n_seeds=n_seeds,
            base_seed=DEFAULT_MC_BASE_SEED + round_num * 1_000,
        )
        mc_dict = mc_summary.to_dashboard_dict()
        payload["monte_carlo"] = mc_dict
        payload["winning_strategy"] = f"MC Optimal {mc_summary.optimal_strategy_label}"

        path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        validate_artifact_file(path)
        enriched += 1
        logger.info(
            "R%02d %-26s -> optimal=%s (n=%d, SC save=%.1fs)",
            round_num,
            event_name,
            mc_summary.optimal_strategy_label,
            n_seeds,
            mc_summary.sc_pit_savings_s,
        )

    history_path = write_accuracy_history(reports_dir, season)
    validate_artifact_file(history_path)
    return enriched


def main() -> int:
    """CLI entrypoint for strategy MC enrichment and optional cloud publish."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--reports-dir", type=Path, default=Path("reports"))
    parser.add_argument("--n-seeds", type=int, default=DEFAULT_MC_SEEDS)
    parser.add_argument(
        "--publish",
        action="store_true",
        help="Publish validated dashboard artifacts to object storage after enrichment.",
    )
    parser.add_argument("--bucket", type=str, default=None)
    args = parser.parse_args()

    load_dotenv()
    configure_root_pipeline_logger()
    count = enrich_season_strategy_mc(args.reports_dir, args.year, n_seeds=args.n_seeds)
    logger.info("Enriched %d predicted tyre summaries for season %d.", count, args.year)

    if args.publish:
        result = publish_dashboard_data(
            args.reports_dir, args.year, bucket_name=args.bucket
        )
        logger.info(
            "Published %d validated artifacts to cloud storage.", result["published"]
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
