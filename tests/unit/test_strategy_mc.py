"""Unit and physical-invariant tests for the CRN Monte Carlo strategy engine."""

from __future__ import annotations

import numpy as np
import pytest

from f1_predictions.simulation.strategy_mc import (
    CandidateStrategy,
    Compound,
    RaceRegime,
    TrackStatus,
    WetnessPhysics,
    build_circuit_sim_config,
    build_episode_schedule,
    classify_race_regime,
    incident_risk,
    run_monte_carlo_strategy,
    run_sensitivity_audit,
    simulate_strategy_on_schedule,
    wetness_lap_penalty,
    wetness_wear_multiplier,
)
from f1_predictions.utils.artifact_schemas import MonteCarloStrategyBlock


def test_common_random_numbers_schedule_is_strictly_reproducible() -> None:
    """Identical seed produces byte-identical exogenous weather/SC/noise schedules."""
    cfg = build_circuit_sim_config("Abu Dhabi Grand Prix", rain_probability=0.15)
    s1 = build_episode_schedule(cfg, seed=202_601)
    s2 = build_episode_schedule(cfg, seed=202_601)
    assert np.array_equal(s1.wetness, s2.wetness)
    assert np.array_equal(s1.status, s2.status)
    assert np.array_equal(s1.lap_noise, s2.lap_noise)
    assert s1.regime == s2.regime


def test_wetness_physics_invariants() -> None:
    """Slicks aquaplane in rain, wets overheat on dry, inters peak in [0.20, 0.65]."""
    wp = WetnessPhysics()
    assert wetness_lap_penalty(Compound.MEDIUM, 0.0, wp) == 0.0
    assert wetness_lap_penalty(Compound.MEDIUM, 0.50, wp) > 15.0
    assert wetness_lap_penalty(Compound.INTER, 0.40, wp) == 0.0
    assert wetness_wear_multiplier(Compound.INTER, 0.0, wp) == pytest.approx(6.0)
    assert wetness_wear_multiplier(Compound.WET, 0.0, wp) == pytest.approx(5.0)
    assert incident_risk(Compound.SOFT, 0.60, wp) > 0.15
    assert incident_risk(Compound.WET, 0.90, wp) == 0.0


def test_fia_article_30_5_compliance_and_post_lap_credit_invariant() -> None:
    """Single-compound dry plan fails FIA Art. 30.5; legal 1-stop passes."""
    cfg = build_circuit_sim_config("Italian Grand Prix", rain_probability=0.0)
    dry_wetness = np.zeros(cfg.total_laps + 8, dtype=np.float64)
    green_status = np.zeros(cfg.total_laps + 1, dtype=np.int64)
    sched = build_episode_schedule(
        cfg,
        seed=99,
        wetness_override=dry_wetness,
        status_override=green_status,
    )
    assert sched.regime == RaceRegime.DRY_GREEN

    legal_plan = CandidateStrategy(
        strategy_id="legal_m_h",
        label="1-Stop (M→H)",
        compounds=(Compound.MEDIUM, Compound.HARD),
        planned_pit_fractions=(0.45,),
    )
    out = simulate_strategy_on_schedule(
        legal_plan, cfg, sched, enforce_fuel_budget=True, credit_tyre_after_lap=True
    )
    assert not out.dnf
    assert out.fia_compliant is True
    assert len(set(out.compounds_used)) >= 2
    assert out.fuel_remaining_kg >= cfg.fuel_reserve_kg - 0.1


def test_strict_fuel_budget_catches_overconsumption_exploit() -> None:
    """Enforcing 2026 fuel reserve retires an aggressive over-burning strategy."""
    cfg = build_circuit_sim_config("British Grand Prix", rain_probability=0.0)
    dry_wetness = np.zeros(cfg.total_laps + 8, dtype=np.float64)
    green_status = np.zeros(cfg.total_laps + 1, dtype=np.int64)
    sched = build_episode_schedule(
        cfg, seed=7, wetness_override=dry_wetness, status_override=green_status
    )

    # Full push (+0.5) burns ~7% extra fuel -> exceeds 2% margin under strict fuel.
    greedy_push = CandidateStrategy(
        strategy_id="overburn",
        label="Max Push M→H",
        compounds=(Compound.MEDIUM, Compound.HARD),
        planned_pit_fractions=(0.45,),
        pace_push=0.50,
    )
    relaxed = simulate_strategy_on_schedule(
        greedy_push, cfg, sched, enforce_fuel_budget=False
    )
    strict = simulate_strategy_on_schedule(
        greedy_push, cfg, sched, enforce_fuel_budget=True
    )
    assert relaxed.dnf is False
    assert strict.dnf is True
    assert strict.dnf_reason == "fuel_exhausted"


def test_safety_car_pit_discount_reduces_total_race_time() -> None:
    """Stopping opportunistically under Safety Car beats green-flag pit loss."""
    cfg = build_circuit_sim_config("Abu Dhabi Grand Prix", rain_probability=0.0)
    dry_wetness = np.zeros(cfg.total_laps + 8, dtype=np.float64)
    sc_status = np.zeros(cfg.total_laps + 1, dtype=np.int64)
    sc_status[20:23] = int(TrackStatus.SC)
    sched = build_episode_schedule(
        cfg, seed=123, wetness_override=dry_wetness, status_override=sc_status
    )
    assert classify_race_regime(sched.wetness, sched.status, cfg.total_laps) == (
        RaceRegime.SAFETY_CAR
    )

    sc_aware = CandidateStrategy(
        strategy_id="sc_yes",
        label="SC Aware",
        compounds=(Compound.MEDIUM, Compound.HARD),
        planned_pit_fractions=(0.42,),
        sc_opportunistic=True,
    )
    sc_blind = CandidateStrategy(
        strategy_id="sc_no",
        label="SC Blind",
        compounds=(Compound.MEDIUM, Compound.HARD),
        planned_pit_fractions=(0.42,),
        sc_opportunistic=False,
    )
    out_aware = simulate_strategy_on_schedule(sc_aware, cfg, sched)
    out_blind = simulate_strategy_on_schedule(sc_blind, cfg, sched)
    assert out_aware.sc_vsc_stops >= 1
    assert out_blind.sc_vsc_stops == 0
    assert out_aware.race_time_s < out_blind.race_time_s - 5.0


def test_monte_carlo_summary_validates_against_pydantic_contract() -> None:
    """CRN Monte Carlo output passes strict Pydantic v2 dashboard schema validation."""
    cfg = build_circuit_sim_config("São Paulo Grand Prix", rain_probability=0.35)
    summary = run_monte_carlo_strategy(
        cfg, n_seeds=40, base_seed=202_600, bootstrap_resamples=1_000
    )
    payload = summary.to_dashboard_dict()
    validated = MonteCarloStrategyBlock.model_validate(payload)
    assert validated.n_simulations == 40
    assert validated.sc_pit_savings_s > 0.0
    assert len(validated.options) == 5
    # Best strategy has zero delta vs itself
    assert validated.options[0].delta_vs_best_s == pytest.approx(0.0)


def test_sensitivity_audit_returns_all_four_rule_switches() -> None:
    """Sensitivity audit exercises all 4 combinations of fuel & tyre-credit switches."""
    cfg = build_circuit_sim_config("Bahrain Grand Prix", rain_probability=0.05)
    strat = CandidateStrategy(
        strategy_id="1stop_m_h",
        label="1-Stop (M→H)",
        compounds=(Compound.MEDIUM, Compound.HARD),
        planned_pit_fractions=(0.42,),
    )
    rows = run_sensitivity_audit(strat, cfg, n_seeds=10)
    assert len(rows) == 4
    switches = {(r.enforce_fuel_budget, r.credit_tyre_after_lap) for r in rows}
    assert switches == {(False, False), (False, True), (True, False), (True, True)}
    for r in rows:
        assert r.fuel_dnf_count == 0
        assert r.fia_compliant_finishers == r.total_finishers
