"""Unit tests and temporal-leakage proofs for 2027 historical affinity features."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest

from f1_predictions.features.historical_affinity import (
    CHAMPIONSHIP_MOMENTUM_FEATURES,
    HISTORICAL_AFFINITY_FEATURES,
    RaceContext,
    add_championship_momentum_features,
    add_historical_affinity_features,
    build_gemini_affinity_context,
)


def _sample_drivers_dim() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "driver_id": "max_verstappen",
                "date_of_birth": "1997-09-30",
                "home_country": "Netherlands",
                "region": "Europe",
            },
            {
                "driver_id": "hamilton",
                "date_of_birth": "1985-01-07",
                "home_country": "United Kingdom",
                "region": "Europe",
            },
            {
                "driver_id": "antonelli",
                "date_of_birth": "2006-08-25",
                "home_country": "Italy",
                "region": "Europe",
            },
        ]
    )


def _sample_fact_history() -> pd.DataFrame:
    return pd.DataFrame(
        [
            # Past RACE at silverstone (2024)
            {
                "season": 2024,
                "round": 12,
                "session_type": "RACE",
                "race_date": "2024-07-07",
                "circuit_id": "silverstone",
                "driver_id": "hamilton",
                "constructor_id": "mercedes",
                "finish_position": 1,
                "points": 25.0,
                "is_classified": True,
                "is_dnf": False,
                "is_podium": True,
                "positions_gained": 1.0,
            },
            {
                "season": 2024,
                "round": 12,
                "session_type": "RACE",
                "race_date": "2024-07-07",
                "circuit_id": "silverstone",
                "driver_id": "max_verstappen",
                "constructor_id": "red_bull",
                "finish_position": 2,
                "points": 18.0,
                "is_classified": True,
                "is_dnf": False,
                "is_podium": True,
                "positions_gained": 2.0,
            },
            # Past RACE at silverstone (2025) — red_bull DNF
            {
                "season": 2025,
                "round": 12,
                "session_type": "RACE",
                "race_date": "2025-07-06",
                "circuit_id": "silverstone",
                "driver_id": "max_verstappen",
                "constructor_id": "red_bull",
                "finish_position": 19,
                "points": 0.0,
                "is_classified": False,
                "is_dnf": True,
                "is_podium": False,
                "positions_gained": np.nan,
            },
            # Past SPRINT (2025)
            {
                "season": 2025,
                "round": 6,
                "session_type": "SPRINT",
                "race_date": "2025-05-03",
                "circuit_id": "miami",
                "driver_id": "max_verstappen",
                "constructor_id": "red_bull",
                "finish_position": 1,
                "points": 8.0,
                "is_classified": True,
                "is_dnf": False,
                "is_podium": True,
                "positions_gained": 3.0,
            },
        ]
    )


@pytest.mark.unit
def test_strict_temporal_leakage_immunity() -> None:
    """Rows on or after target_race_date must have literally zero effect."""
    ctx = RaceContext(
        target_race_date=date(2026, 7, 5),
        circuit_id="silverstone",
        circuit_country="United Kingdom",
        circuit_region="Europe",
    )
    grid = pd.DataFrame(
        [
            {"driver_id": "hamilton", "constructor_id": "ferrari"},
            {"driver_id": "max_verstappen", "constructor_id": "red_bull"},
            {"driver_id": "antonelli", "constructor_id": "mercedes"},
        ]
    )
    prior_only = _sample_fact_history()
    future_poison = pd.concat(
        [
            prior_only,
            pd.DataFrame(
                [
                    # Same-day race result (must be excluded)
                    {
                        "season": 2026,
                        "round": 9,
                        "session_type": "RACE",
                        "race_date": "2026-07-05",
                        "circuit_id": "silverstone",
                        "driver_id": "antonelli",
                        "constructor_id": "mercedes",
                        "finish_position": 1,
                        "points": 25.0,
                        "is_classified": True,
                        "is_dnf": False,
                        "is_podium": True,
                        "positions_gained": 10.0,
                    },
                    # Future sprint result (must be excluded)
                    {
                        "season": 2026,
                        "round": 10,
                        "session_type": "SPRINT",
                        "race_date": "2026-07-18",
                        "circuit_id": "spa",
                        "driver_id": "antonelli",
                        "constructor_id": "mercedes",
                        "finish_position": 1,
                        "points": 8.0,
                        "is_classified": True,
                        "is_dnf": False,
                        "is_podium": True,
                        "positions_gained": 15.0,
                    },
                ]
            ),
        ],
        ignore_index=True,
    )

    clean_out = add_historical_affinity_features(
        grid, ctx, prior_only, _sample_drivers_dim()
    )
    poisoned_out = add_historical_affinity_features(
        grid, ctx, future_poison, _sample_drivers_dim()
    )

    pd.testing.assert_frame_equal(clean_out, poisoned_out)


@pytest.mark.unit
def test_bayesian_rookie_shrinkage_and_home_race_context() -> None:
    """Rookies smoothly shrink toward priors; veterans reflect real history."""
    ctx = RaceContext(
        target_race_date=date(2026, 7, 5),
        circuit_id="silverstone",
        circuit_country="United Kingdom",
        circuit_region="Europe",
    )
    grid = pd.DataFrame(
        [
            {"driver_id": "hamilton", "constructor_id": "ferrari"},
            {"driver_id": "max_verstappen", "constructor_id": "red_bull"},
            {"driver_id": "antonelli", "constructor_id": "mercedes"},
        ]
    )
    out = add_historical_affinity_features(
        grid, ctx, _sample_fact_history(), _sample_drivers_dim()
    ).set_index("driver_id")

    for col in HISTORICAL_AFFINITY_FEATURES:
        assert col in out.columns
        assert out[col].dtype == np.float32

    # Hamilton home race at Silverstone, UK
    assert out.loc["hamilton", "is_home_race"] == 1.0
    assert out.loc["hamilton", "is_home_region"] == 1.0
    assert out.loc["max_verstappen", "is_home_race"] == 0.0
    assert out.loc["max_verstappen", "is_home_region"] == 1.0

    # Rookie Antonelli: 0 prior starts, Bayesian podium rate stays at global prior 0.15
    assert out.loc["antonelli", "career_starts_prior"] == 0.0
    assert out.loc["antonelli", "circuit_starts_prior"] == 0.0
    assert out.loc["antonelli", "circuit_podium_rate_prior"] == pytest.approx(
        0.15, abs=1e-4
    )
    assert 19.0 < float(out.loc["antonelli", "driver_age_at_race_years"]) < 20.5

    # Verstappen: 1/2 podiums at Silverstone, sprint avg pos gained = 3.0,
    # race avg finish (classified only = 2.0) - sprint avg finish (1.0) = +1.0
    assert out.loc["max_verstappen", "career_starts_prior"] == 2.0
    assert out.loc["max_verstappen", "circuit_starts_prior"] == 2.0
    assert out.loc["max_verstappen", "driver_sprint_avg_pos_gained"] == pytest.approx(
        3.0
    )
    assert out.loc["max_verstappen", "driver_sprint_to_race_delta"] == pytest.approx(
        1.0
    )
    assert out.loc["max_verstappen", "constructor_sprint_points_rate"] == pytest.approx(
        8.0
    )
    # Red Bull had 1 DNF in 2 Silverstone races -> (1 + 4*0.10) / (2 + 4) = 1.4/6
    assert out.loc[
        "max_verstappen", "constructor_circuit_dnf_rate_3yr"
    ] == pytest.approx(1.4 / 6.0, abs=1e-4)

    md = build_gemini_affinity_context(out.reset_index(), ctx)
    assert "hamilton" in md
    assert "antonelli" in md


@pytest.mark.unit
def test_empty_history_populates_clean_defaults() -> None:
    """Cold-start invocation without history never crashes or emits NaNs."""
    ctx = RaceContext(target_race_date=date(2027, 3, 7), circuit_id="albert_park")
    grid = pd.DataFrame([{"Driver": "ANT", "Team": "Mercedes"}])

    out = add_historical_affinity_features(grid, ctx, fact_history=None)

    for col in HISTORICAL_AFFINITY_FEATURES:
        assert col in out.columns
        assert not out[col].isna().any()


@pytest.mark.unit
def test_rejects_non_dataframe_input() -> None:
    ctx = RaceContext(target_race_date=date(2027, 3, 7), circuit_id="albert_park")
    with pytest.raises(TypeError, match=r"Expected df to be pd\.DataFrame"):
        add_historical_affinity_features(  # type: ignore[arg-type]
            [{"driver_id": "ant"}], ctx
        )
    with pytest.raises(TypeError, match=r"Expected df to be pd\.DataFrame"):
        add_championship_momentum_features(  # type: ignore[arg-type]
            [{"driver_id": "ant"}], ctx
        )


@pytest.mark.unit
def test_championship_momentum_features_are_strictly_causal() -> None:
    """Future seasons and future/same-day rounds must have zero effect on features."""
    ctx = RaceContext(target_race_date=date(2027, 5, 2), circuit_id="miami")
    grid = pd.DataFrame(
        [
            {"driver_id": "max_verstappen", "constructor_id": "red_bull"},
            {"driver_id": "hamilton", "constructor_id": "ferrari"},
            {"driver_id": "antonelli", "constructor_id": "mercedes"},
        ]
    )

    driver_standings = pd.DataFrame(
        [
            # Strictly prior season (2026) — VALID
            {
                "season": 2026,
                "driver_id": "max_verstappen",
                "standing": 1,
                "is_champion": True,
                "gp_starts": 23,
                "gp_wins": 10,
                "gp_podiums": 16,
                "points_share_pct": 19.0,
            },
            {
                "season": 2026,
                "driver_id": "hamilton",
                "standing": 3,
                "is_champion": False,
                "gp_starts": 23,
                "gp_wins": 3,
                "gp_podiums": 9,
                "points_share_pct": 12.0,
            },
            # Prior title for Hamilton (2020) — VALID
            {
                "season": 2020,
                "driver_id": "hamilton",
                "standing": 1,
                "is_champion": True,
                "gp_starts": 16,
                "gp_wins": 11,
                "gp_podiums": 14,
                "points_share_pct": 21.0,
            },
            # Target-year / future rows — MUST BE EXCLUDED (leakage firewall)
            {
                "season": 2027,
                "driver_id": "antonelli",
                "standing": 1,
                "is_champion": True,
                "gp_starts": 24,
                "gp_wins": 20,
                "gp_podiums": 24,
                "points_share_pct": 40.0,
            },
        ]
    )
    constructor_standings = pd.DataFrame(
        [
            {"season": 2026, "constructor_id": "red_bull", "standing": 1},
            {"season": 2026, "constructor_id": "ferrari", "standing": 2},
            {"season": 2027, "constructor_id": "mercedes", "standing": 1},  # future!
        ]
    )
    fact_history = pd.DataFrame(
        [
            # 2027 R1 (strictly prior to 2027-05-02) — VALID
            {
                "season": 2027,
                "round": 1,
                "race_date": "2027-03-07",
                "driver_id": "max_verstappen",
                "constructor_id": "red_bull",
                "points": 25.0,
            },
            {
                "season": 2027,
                "round": 1,
                "race_date": "2027-03-07",
                "driver_id": "hamilton",
                "constructor_id": "ferrari",
                "points": 18.0,
            },
            {
                "season": 2027,
                "round": 1,
                "race_date": "2027-03-07",
                "driver_id": "leclerc",
                "constructor_id": "ferrari",
                "points": 12.0,
            },
            # Same-day & future 2027 rounds — MUST BE EXCLUDED
            {
                "season": 2027,
                "round": 5,
                "race_date": "2027-05-02",
                "driver_id": "antonelli",
                "constructor_id": "mercedes",
                "points": 100.0,
            },
        ]
    )

    out = add_championship_momentum_features(
        grid,
        ctx,
        driver_standings=driver_standings,
        constructor_standings=constructor_standings,
        fact_history=fact_history,
    ).set_index("driver_id")

    for col in CHAMPIONSHIP_MOMENTUM_FEATURES:
        assert col in out.columns
        assert not out[col].isna().any()

    # Rookie Antonelli must NOT receive leaked 2027 title or 100 pts!
    assert out.loc["antonelli", "driver_prior_wdc_rank"] == pytest.approx(12.0)
    assert out.loc["antonelli", "driver_career_titles_prior"] == pytest.approx(0.0)
    assert out.loc["antonelli", "constructor_prior_wcc_rank"] == pytest.approx(6.0)
    assert out.loc["antonelli", "in_season_points_gap_to_leader"] == pytest.approx(25.0)

    # Verstappen leads 2027 entering Miami (gap=0), prior WDC=1, 1 title in fixture
    assert out.loc["max_verstappen", "driver_prior_wdc_rank"] == pytest.approx(1.0)
    assert out.loc["max_verstappen", "constructor_prior_wcc_rank"] == pytest.approx(1.0)
    assert out.loc["max_verstappen", "driver_career_titles_prior"] == pytest.approx(1.0)
    assert out.loc["max_verstappen", "in_season_points_gap_to_leader"] == pytest.approx(
        0.0
    )
    assert out.loc["max_verstappen", "driver_era_dominance_prior"] > 0.0

    # Hamilton trails by 7 pts and has (18 + 5) / (30 + 10) = 0.575 teammate ratio
    assert out.loc["hamilton", "in_season_points_gap_to_leader"] == pytest.approx(7.0)
    assert out.loc["hamilton", "teammate_points_ratio_prior"] == pytest.approx(
        23.0 / 40.0, abs=1e-4
    )

    # Gemini prompt context includes World Champions and Championship battle
    md = build_gemini_affinity_context(out.reset_index(), ctx)
    assert "World Champions on grid" in md
    assert "Championship battle entering weekend" in md
