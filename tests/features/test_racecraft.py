"""Unit tests for causal 2027 racecraft features (``features/racecraft.py``)."""

from __future__ import annotations

import pandas as pd
import pytest

from f1_predictions.features.racecraft import (
    DEFAULT_CIRCUIT_OVERTAKING_INDEX,
    PRIOR_HOLD_RATE,
    compute_causal_racecraft_features,
)


@pytest.mark.unit
def test_compute_causal_racecraft_excludes_future_and_same_day_races() -> None:
    """Rows on or after target_race_date must never leak into features."""
    history = pd.DataFrame(
        [
            {
                "race_date": "2026-03-08",
                "circuit_id": "albert_park",
                "driver": "VER",
                "overtakes_made": 10,
                "times_overtaken": 2,
                "race_total_overtakes": 100,
            },
            {
                "race_date": "2026-03-22",
                "circuit_id": "shanghai",
                "driver": "VER",
                "overtakes_made": 99,  # Same day -> MUST be excluded
                "times_overtaken": 0,
                "race_total_overtakes": 500,
            },
            {
                "race_date": "2026-04-05",
                "circuit_id": "suzuka",
                "driver": "VER",
                "overtakes_made": 50,  # Future -> MUST be excluded
                "times_overtaken": 0,
                "race_total_overtakes": 400,
            },
        ]
    )

    out = compute_causal_racecraft_features(
        history,
        target_drivers=["VER", "ROOKIE"],
        target_circuit_id="albert_park",
        target_race_date="2026-03-22",
    )

    ver = out.loc[out["driver"] == "VER"].iloc[0]
    rookie = out.loc[out["driver"] == "ROOKIE"].iloc[0]

    assert ver["driver_overtake_rate_5r"] == 10.0
    # (10 + 0.5*10) / (10 + 2 + 10) = 15 / 22 = 0.6818
    assert ver["driver_defensive_hold_rate_5r"] == pytest.approx(0.6818, abs=1e-4)
    assert ver["circuit_overtaking_index"] == 1.0
    assert rookie["driver_overtake_rate_5r"] == 0.0
    assert rookie["driver_defensive_hold_rate_5r"] == PRIOR_HOLD_RATE


@pytest.mark.unit
def test_compute_causal_racecraft_handles_empty_history() -> None:
    """Empty historical frame degrades cleanly to neutral priors."""
    out = compute_causal_racecraft_features(
        pd.DataFrame(),
        target_drivers=["ANT"],
        target_circuit_id="yas_marina",
        target_race_date="2027-03-07",
    )
    assert len(out) == 1
    assert out.iloc[0]["driver_overtake_rate_5r"] == 0.0
    assert out.iloc[0]["driver_defensive_hold_rate_5r"] == PRIOR_HOLD_RATE
    assert out.iloc[0]["circuit_overtaking_index"] == DEFAULT_CIRCUIT_OVERTAKING_INDEX
