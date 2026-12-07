"""Unit tests for seasonal model accuracy history aggregation."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from f1_predictions.evaluation.accuracy_history import (
    build_accuracy_history,
    write_accuracy_history,
)


def test_build_accuracy_history_computes_summary_and_spearman(tmp_path: Path) -> None:
    """Completed rounds with predictions + actuals should emit summary metrics."""
    season_dir = tmp_path / "2026"
    summaries = season_dir / "summaries"
    race_results = season_dir / "Australian_Grand_Prix" / "results"
    summaries.mkdir(parents=True)
    race_results.mkdir(parents=True)

    (season_dir / "calendar.json").write_text(
        json.dumps(
            {
                "races": [
                    {
                        "round": 1,
                        "name": "Australian Grand Prix",
                        "dir": "Australian_Grand_Prix",
                        "date": "2026-03-15",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    pd.DataFrame(
        {
            "Driver": ["VER", "NOR", "LEC", "HAM"],
            "Team": ["Red Bull Racing", "McLaren", "Ferrari", "Ferrari"],
            "predicted_laptime_xgb_s": [80.1, 80.3, 80.6, 81.0],
        }
    ).to_csv(race_results / "predictions.csv", index=False)

    (summaries / "actual_results_round_1.json").write_text(
        json.dumps(
            {
                "results": [
                    {"driver": "VER", "position": 1},
                    {"driver": "NOR", "position": 2},
                    {"driver": "LEC", "position": 3},
                    {"driver": "HAM", "position": 4},
                ]
            }
        ),
        encoding="utf-8",
    )

    out_path = write_accuracy_history(tmp_path, 2026)
    assert out_path.exists()

    history = build_accuracy_history(tmp_path, 2026)
    assert history["summary"]["rounds_evaluated"] == 1
    assert history["summary"]["avg_spearman_rho"] == 1.0
    assert history["summary"]["avg_podium_accuracy_pct"] == 100.0
    assert history["summary"]["winner_hit_rate_pct"] == 100.0
