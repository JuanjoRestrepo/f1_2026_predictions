"""Stochastic Monte Carlo Formula 1 race strategy engine (CRN + FIA invariants).

Combines real per-circuit parameters from ``configs/config.yaml`` and 2026
sustainable-fuel / Pirelli degradation priors from ``bayesian_tyre_model.py``
with rigorous stochastic simulation patterns:

1. **Common Random Numbers (CRN):** All exogenous race uncertainty (4-state
   Markov rain chain, SC/VSC neutralizations coupled to wetness, AR(1) pace
   noise, wear/fuel noise, incident uniforms, dirty-air density) is drawn once
   per seed into an immutable ``EpisodeSchedule``. Candidate strategies race
   under identical weather and Safety Car draws, yielding low-variance paired
   comparisons.
2. **Coupled Compound <-> Wetness Physics:** Models slick aquaplaning penalties,
   intermediate/wet overheating on dry surfaces (up to 5x-6x wear), and
   compound-mismatch spin/crash risk.
3. **Strict 2026 Physical & Regulatory Invariants:** Enforces the 2026
   sustainable fuel mass budget (92.5 kg start, 3.0 kg FIA reserve) and
   FIA Sporting Regulations Art. 30.5 (two distinct dry compounds credited only
   after completing a lap, waived when INTER/WET is run on a completed lap).
4. **Sensitivity Audit:** Exposes explicit switches (``enforce_fuel_budget``,
   ``credit_tyre_after_lap``) so strategy policies can be audited against
   simulator-assumption exploits.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum, StrEnum
from typing import Any

import numpy as np
from numpy.typing import NDArray

from f1_predictions.evaluation.bootstrap_metrics import (
    BootstrapSummary,
    paired_bootstrap_delta,
)
from f1_predictions.features.bayesian_tyre_model import (
    DEFAULT_FUEL_RESERVE_KG,
    DEFAULT_FUEL_START_KG,
    DEFAULT_WEIGHT_EFFECT_S_PER_KG,
)
from f1_predictions.utils.circuit_config import get_circuit_config

# ── Constants & Enums ─────────────────────────────────────────────────────────

SC_PIT_LOSS_RATIO: float = 0.50
VSC_PIT_LOSS_RATIO: float = 0.64
SC_PACE_MULTIPLIER: float = 1.45
VSC_PACE_MULTIPLIER: float = 1.30
SC_WEAR_MULTIPLIER: float = 0.35
VSC_WEAR_MULTIPLIER: float = 0.50
SC_FUEL_MULTIPLIER: float = 0.55
VSC_FUEL_MULTIPLIER: float = 0.70
NEUTRAL_RISK_MULTIPLIER: float = 0.10
NEUTRAL_NOISE_MULTIPLIER: float = 0.30
SC_COOLDOWN_LAPS: int = 3
WET_LAP_THRESHOLD: float = 0.20
MIN_WET_LAPS_FOR_REGIME: int = 3
FIA_ILLEGAL_TIME_PENALTY_S: float = 30.0
PUNCTURE_WEAR_THRESHOLD: float = 1.0
MIN_LAP_TIME_S: float = 60.0
DEFAULT_MC_SEEDS: int = 250
DEFAULT_MC_BASE_SEED: int = 202_600
FORECAST_HORIZON_LAPS: int = 5
FORECAST_NOISE_STD: float = 0.08


class Compound(StrEnum):
    """Pirelli tyre compounds supported by the stochastic race simulator."""

    SOFT = "SOFT"
    MEDIUM = "MEDIUM"
    HARD = "HARD"
    INTER = "INTERMEDIATE"
    WET = "WET"


DRY_COMPOUNDS: frozenset[Compound] = frozenset(
    {Compound.SOFT, Compound.MEDIUM, Compound.HARD}
)
WET_COMPOUNDS: frozenset[Compound] = frozenset({Compound.INTER, Compound.WET})


class TrackStatus(IntEnum):
    """Track neutralization state on a given lap."""

    GREEN = 0
    VSC = 1
    SC = 2


class RainRegime(IntEnum):
    """Latent rain intensity states of the per-lap Markov chain."""

    CLEAR = 0
    DRIZZLE = 1
    SHOWER = 2
    HEAVY = 3


class RaceRegime(StrEnum):
    """Benchmark race regime classification (priority: wet > SC > dry)."""

    DRY_GREEN = "dry_green"
    SAFETY_CAR = "safety_car"
    WET_MIXED = "wet_mixed"


# ── Frozen Physics & Circuit Configurations ─────────────────────────────────────


@dataclass(frozen=True)
class CompoundSpec:
    """Degradation and pace parameters for a single tyre compound."""

    base_delta_s: float
    base_wear_rate: float
    linear_wear_penalty_s: float
    cliff_threshold: float
    cliff_exponent: float
    cliff_max_penalty_s: float


DEFAULT_COMPOUND_SPECS: dict[Compound, CompoundSpec] = {
    Compound.SOFT: CompoundSpec(
        base_delta_s=-0.95,
        base_wear_rate=0.036,
        linear_wear_penalty_s=1.8,
        cliff_threshold=0.65,
        cliff_exponent=3.2,
        cliff_max_penalty_s=8.0,
    ),
    Compound.MEDIUM: CompoundSpec(
        base_delta_s=0.0,
        base_wear_rate=0.023,
        linear_wear_penalty_s=1.4,
        cliff_threshold=0.72,
        cliff_exponent=3.2,
        cliff_max_penalty_s=7.2,
    ),
    Compound.HARD: CompoundSpec(
        base_delta_s=0.75,
        base_wear_rate=0.015,
        linear_wear_penalty_s=1.1,
        cliff_threshold=0.80,
        cliff_exponent=3.2,
        cliff_max_penalty_s=6.5,
    ),
    Compound.INTER: CompoundSpec(
        base_delta_s=1.80,
        base_wear_rate=0.024,
        linear_wear_penalty_s=1.3,
        cliff_threshold=0.70,
        cliff_exponent=3.2,
        cliff_max_penalty_s=7.2,
    ),
    Compound.WET: CompoundSpec(
        base_delta_s=2.90,
        base_wear_rate=0.018,
        linear_wear_penalty_s=1.2,
        cliff_threshold=0.75,
        cliff_exponent=3.2,
        cliff_max_penalty_s=6.8,
    ),
}


@dataclass(frozen=True)
class WetnessPhysics:
    """Coupled compound-to-wetness time, wear, and spin/crash risk parameters."""

    slick_ok_max: float = 0.20
    slick_limit: float = 0.25
    slick_ramp_penalty_s: float = 2.0
    slick_slope_s: float = 65.0
    max_wetness_penalty_s: float = 40.0

    inter_lo: float = 0.20
    inter_hi: float = 0.65
    inter_dry_slope_s: float = 16.0
    inter_wet_slope_s: float = 45.0
    inter_overheat_wetness: float = 0.10
    inter_overheat_max_mult: float = 6.0

    wet_lo: float = 0.65
    wet_slope_s: float = 25.0
    wet_dry_wear_max_mult: float = 5.0

    rain_slowdown_s: float = 6.0

    slick_risk_ramp: float = 0.01
    slick_risk_base: float = 0.03
    slick_risk_slope: float = 0.50
    slick_risk_max: float = 0.45
    inter_flood_risk_base: float = 0.02
    inter_flood_risk_slope: float = 0.30
    crash_fraction: float = 0.35
    spin_time_loss_s: float = 12.0
    spin_wear_add: float = 0.05


# Markov transition matrices per latent climate: 0=DRY, 1=PASSING_SHOWERS, 2=WET_DAY
_WEATHER_TRANSITIONS: dict[int, tuple[tuple[float, ...], ...]] = {
    0: (
        (1.0, 0.0, 0.0, 0.0),
        (1.0, 0.0, 0.0, 0.0),
        (1.0, 0.0, 0.0, 0.0),
        (1.0, 0.0, 0.0, 0.0),
    ),
    1: (
        (0.965, 0.014, 0.018, 0.003),
        (0.200, 0.700, 0.090, 0.010),
        (0.100, 0.040, 0.820, 0.040),
        (0.060, 0.000, 0.200, 0.740),
    ),
    2: (
        (0.150, 0.350, 0.400, 0.100),
        (0.050, 0.700, 0.230, 0.020),
        (0.030, 0.050, 0.820, 0.100),
        (0.020, 0.000, 0.150, 0.830),
    ),
}

_REGIME_INTENSITY: tuple[tuple[float, float], ...] = (
    (0.00, 0.00),
    (0.15, 0.32),
    (0.40, 0.65),
    (0.75, 1.00),
)


@dataclass(frozen=True)
class CircuitSimConfig:
    """Circuit-specific stochastic simulation parameters derived from config.yaml."""

    event_name: str
    total_laps: int
    base_lap_time_s: float
    pit_loss_green_s: float
    safety_car_race_prob: float
    tyre_stress: float = 0.50
    overtake_difficulty: float = 0.50
    rain_probability: float = 0.12
    initial_fuel_kg: float = DEFAULT_FUEL_START_KG
    fuel_reserve_kg: float = DEFAULT_FUEL_RESERVE_KG
    fuel_time_penalty_per_kg: float = DEFAULT_WEIGHT_EFFECT_S_PER_KG
    lap_noise_sigma_s: float = 0.32
    lap_noise_rho: float = 0.35
    fuel_noise_std_kg: float = 0.04
    wear_noise_std: float = 0.0025
    traffic_max_penalty_s: float = 0.80
    traffic_max_wear_extra: float = 0.16
    wetness: WetnessPhysics = field(default_factory=WetnessPhysics)
    compounds: dict[Compound, CompoundSpec] = field(
        default_factory=lambda: dict(DEFAULT_COMPOUND_SPECS)
    )

    @property
    def pit_loss_vsc_s(self) -> float:
        """Expected pit-lane time loss under Virtual Safety Car."""
        return round(self.pit_loss_green_s * VSC_PIT_LOSS_RATIO, 2)

    @property
    def pit_loss_sc_s(self) -> float:
        """Expected pit-lane time loss under full Safety Car."""
        return round(self.pit_loss_green_s * SC_PIT_LOSS_RATIO, 2)

    @property
    def nominal_fuel_burn_per_lap_kg(self) -> float:
        """Per-lap fuel burn scaled cleanly to the 2026 usable fuel mass."""
        usable = max(1.0, self.initial_fuel_kg - self.fuel_reserve_kg)
        # Keep a ~2% race-distance safety margin for balanced running.
        return (usable * 0.98) / max(1, self.total_laps)

    @property
    def wear_stress_multiplier(self) -> float:
        """Map circuit tyre_stress [0, 1] -> [0.78, 1.24] degradation multiplier."""
        return 0.78 + 0.46 * float(np.clip(self.tyre_stress, 0.0, 1.0))


def build_circuit_sim_config(
    event_name: str,
    *,
    rain_probability: float = 0.12,
    total_laps_override: int | None = None,
) -> CircuitSimConfig:
    """Build a ``CircuitSimConfig`` grounded in ``configs/config.yaml``."""
    cfg = get_circuit_config(event_name)
    return CircuitSimConfig(
        event_name=event_name,
        total_laps=int(total_laps_override or cfg.total_laps),
        base_lap_time_s=float(cfg.base_lap_time_s),
        pit_loss_green_s=float(cfg.pit_loss_time_s),
        safety_car_race_prob=float(cfg.safety_car_probability),
        tyre_stress=float(cfg.tyre_stress),
        overtake_difficulty=float(cfg.overtake_difficulty),
        rain_probability=float(np.clip(rain_probability, 0.0, 1.0)),
    )


# ── Pure Physics Functions ────────────────────────────────────────────────────


def wetness_lap_penalty(compound: Compound, wetness: float, p: WetnessPhysics) -> float:
    """Lap-time penalty (s) of running ``compound`` at surface ``wetness``."""
    if compound in DRY_COMPOUNDS:
        if wetness <= p.slick_ok_max:
            return 0.0
        if wetness <= p.slick_limit:
            frac = (wetness - p.slick_ok_max) / (p.slick_limit - p.slick_ok_max)
            return p.slick_ramp_penalty_s * frac
        return min(
            p.slick_ramp_penalty_s + p.slick_slope_s * (wetness - p.slick_limit),
            p.max_wetness_penalty_s,
        )
    if compound == Compound.INTER:
        if wetness < p.inter_lo:
            return p.inter_dry_slope_s * (p.inter_lo - wetness)
        if wetness <= p.inter_hi:
            return 0.0
        return min(
            p.inter_wet_slope_s * (wetness - p.inter_hi),
            p.max_wetness_penalty_s,
        )
    if wetness >= p.wet_lo:
        return 0.0
    return p.wet_slope_s * (p.wet_lo - wetness)


def wetness_wear_multiplier(
    compound: Compound, wetness: float, p: WetnessPhysics
) -> float:
    """Wear multiplier from running a wet compound on dry/drying asphalt."""
    if compound in DRY_COMPOUNDS:
        return 1.0
    if compound == Compound.INTER:
        if wetness < p.inter_overheat_wetness:
            frac = (p.inter_overheat_wetness - wetness) / p.inter_overheat_wetness
            return 1.0 + (p.inter_overheat_max_mult - 1.0) * frac
        if wetness < p.inter_lo:
            return 1.3
        if wetness > p.inter_hi:
            return 1.0 + 1.5 * (wetness - p.inter_hi) / max(1e-6, 1.0 - p.inter_hi)
        return 1.0
    if wetness >= p.wet_lo:
        return 1.0
    frac = (p.wet_lo - wetness) / p.wet_lo
    return 1.0 + (p.wet_dry_wear_max_mult - 1.0) * frac


def incident_risk(compound: Compound, wetness: float, p: WetnessPhysics) -> float:
    """Per-lap spin/crash probability induced by compound-wetness mismatch."""
    if compound in DRY_COMPOUNDS:
        if wetness <= p.slick_ok_max:
            return 0.0
        if wetness <= p.slick_limit:
            return p.slick_risk_ramp
        return min(
            p.slick_risk_base + p.slick_risk_slope * (wetness - p.slick_limit),
            p.slick_risk_max,
        )
    if compound == Compound.INTER and wetness > p.inter_hi:
        return p.inter_flood_risk_base + p.inter_flood_risk_slope * (
            wetness - p.inter_hi
        )
    return 0.0


def classify_race_regime(
    wetness: NDArray[np.float64],
    status: NDArray[np.int64],
    total_laps: int,
) -> RaceRegime:
    """Classify a simulated race into wet_mixed > safety_car > dry_green."""
    wet_laps = int(np.count_nonzero(wetness[:total_laps] >= WET_LAP_THRESHOLD))
    if wet_laps >= MIN_WET_LAPS_FOR_REGIME:
        return RaceRegime.WET_MIXED
    if int(np.count_nonzero(status[:total_laps] != int(TrackStatus.GREEN))) > 0:
        return RaceRegime.SAFETY_CAR
    return RaceRegime.DRY_GREEN


# ── Common Random Numbers (CRN) Exogenous Schedule ────────────────────────────


@dataclass(frozen=True)
class EpisodeSchedule:
    """Pre-drawn exogenous race randomness shared identically across strategies."""

    seed: int
    climate: int
    regime: RaceRegime
    wetness: NDArray[np.float64]
    forecast_5lap: NDArray[np.float64]
    status: NDArray[np.int64]
    neutral_left: NDArray[np.int64]
    lap_noise: NDArray[np.float64]
    fuel_noise: NDArray[np.float64]
    wear_noise: NDArray[np.float64]
    risk_u: NDArray[np.float64]
    traffic: NDArray[np.float64]


def _pick_categorical(u: float, probs: tuple[float, ...]) -> int:
    acc = 0.0
    for idx, prob in enumerate(probs):
        acc += prob
        if u < acc:
            return idx
    return len(probs) - 1


def _neutral_laps_left(status: NDArray[np.int64]) -> NDArray[np.int64]:
    left = np.zeros_like(status)
    run = 0
    for t in range(len(status) - 1, -1, -1):
        s = int(status[t])
        if s == int(TrackStatus.GREEN):
            run = 0
        elif t + 1 < len(status) and int(status[t + 1]) == s:
            run += 1
        else:
            run = 1
        left[t] = run
    return left


def build_episode_schedule(
    cfg: CircuitSimConfig,
    seed: int,
    *,
    wetness_override: NDArray[np.float64] | None = None,
    status_override: NDArray[np.int64] | None = None,
) -> EpisodeSchedule:
    """Draw all exogenous randomness of one race in a fixed, seed-reproducible order."""
    rng = np.random.default_rng(seed)
    n_laps = cfg.total_laps
    horizon = FORECAST_HORIZON_LAPS
    n_w = n_laps + horizon + 1

    # Latent climate: 0=DRY, 1=PASSING_SHOWERS, 2=WET_DAY
    p_rain = float(np.clip(cfg.rain_probability, 0.0, 1.0))
    climate_probs = (1.0 - p_rain, p_rain * 0.72, p_rain * 0.28)
    climate = _pick_categorical(float(rng.random()), climate_probs)

    u_init = rng.random(2)
    u_regime = rng.random(n_w)
    u_intensity = rng.random(n_w)
    w_noise = rng.normal(0.0, 0.04, size=n_w)

    if wetness_override is not None:
        arr = np.asarray(wetness_override, dtype=np.float64).ravel()
        wetness = np.full(n_w, float(arr[-1]), dtype=np.float64)
        wetness[: min(n_w, arr.size)] = np.clip(arr[:n_w], 0.0, 1.0)
    else:
        matrix = _WEATHER_TRANSITIONS[climate]
        if climate == 2:
            regime = _pick_categorical(float(u_init[0]), (0.0, 0.30, 0.55, 0.15))
            wet = 0.20 + 0.50 * float(u_init[1])
        else:
            regime = int(RainRegime.CLEAR)
            wet = 0.0
        lo, hi = _REGIME_INTENSITY[regime]
        target = lo + (hi - lo) * float(u_intensity[0])
        wetness = np.empty(n_w, dtype=np.float64)
        for t in range(n_w):
            wetness[t] = wet
            rain = (
                0.0
                if regime == int(RainRegime.CLEAR)
                else float(np.clip(target + float(w_noise[t]), 0.0, 1.0))
            )
            if rain > wet:
                wet = wet + 0.45 * (rain - wet)
            else:
                wet = max(rain, wet - (0.025 + 0.06 * wet))
            wet = float(np.clip(wet, 0.0, 1.0))
            new_regime = _pick_categorical(float(u_regime[t]), matrix[regime])
            if new_regime != regime:
                lo, hi = _REGIME_INTENSITY[new_regime]
                target = lo + (hi - lo) * float(u_intensity[t])
                regime = new_regime

    # Convert per-race SC/VSC probability into per-lap hazard rate: 1 - (1 - p)^(1/T)
    p_sc_race = float(np.clip(cfg.safety_car_race_prob, 0.0, 0.98))
    base_lap_hazard = 1.0 - (1.0 - p_sc_race) ** (1.0 / max(1, n_laps))

    u_inc = rng.random(n_laps + 1)
    u_kind = rng.random(n_laps + 1)
    u_dur = rng.random(n_laps + 1)
    if status_override is not None:
        arr_s = np.asarray(status_override, dtype=np.int64).ravel()
        status = np.zeros(n_laps + 1, dtype=np.int64)
        status[: min(n_laps + 1, arr_s.size)] = arr_s[: n_laps + 1]
    else:
        status = np.zeros(n_laps + 1, dtype=np.int64)
        t = 1
        cooldown = 0
        while t < n_laps:
            w = float(wetness[t])
            p_inc = min(0.25, base_lap_hazard + 0.032 * w)
            if cooldown == 0 and float(u_inc[t]) < p_inc:
                p_full_sc = 0.48 + 0.20 * w
                is_sc = float(u_kind[t]) < p_full_sc
                lo_d, hi_d = (2, 4) if is_sc else (1, 2)
                dur = min(hi_d, lo_d + int(float(u_dur[t]) * (hi_d - lo_d + 1)))
                end = min(n_laps, t + dur)
                status[t:end] = int(TrackStatus.SC if is_sc else TrackStatus.VSC)
                t = end
                cooldown = SC_COOLDOWN_LAPS
                continue
            cooldown = max(0, cooldown - 1)
            t += 1

    neutral_left = _neutral_laps_left(status)

    # 5-lap wetness forecast with Gaussian observation noise (imperfect radar)
    forecast_noise = rng.normal(0.0, FORECAST_NOISE_STD, size=n_laps + 1)
    forecast_5lap = np.empty(n_laps + 1, dtype=np.float64)
    for t in range(n_laps + 1):
        true_mean = float(np.mean(wetness[t + 1 : t + 1 + horizon]))
        forecast_5lap[t] = float(
            np.clip(true_mean + float(forecast_noise[t]), 0.0, 1.0)
        )

    # AR(1) autocorrelated lap pace deviations
    lap_noise = np.zeros(n_laps, dtype=np.float64)
    shock_std = cfg.lap_noise_sigma_s * float(
        np.sqrt(max(0.0, 1.0 - cfg.lap_noise_rho**2))
    )
    shocks = rng.normal(0.0, shock_std, size=n_laps)
    lap_noise[0] = float(rng.normal(0.0, cfg.lap_noise_sigma_s))
    for t in range(1, n_laps):
        lap_noise[t] = cfg.lap_noise_rho * lap_noise[t - 1] + float(shocks[t])

    fuel_noise = rng.normal(0.0, cfg.fuel_noise_std_kg, size=n_laps)
    wear_noise = rng.normal(0.0, cfg.wear_noise_std, size=n_laps)
    risk_u = rng.random(n_laps)

    # Dirty-air density AR(1) coupled to overtaking difficulty
    traffic = np.empty(n_laps, dtype=np.float64)
    tr_mean = 0.30 + 0.35 * float(np.clip(cfg.overtake_difficulty, 0.0, 1.0))
    tr_val = float(np.clip(tr_mean + rng.normal(0.0, 0.12), 0.05, 0.95))
    tr_shocks = rng.normal(0.0, 0.07, size=n_laps)
    for t in range(n_laps):
        if int(status[t]) != int(TrackStatus.GREEN):
            tr_val = 0.85
        else:
            tr_val = float(
                np.clip(
                    0.80 * tr_val + 0.20 * tr_mean + float(tr_shocks[t]), 0.05, 0.98
                )
            )
        traffic[t] = tr_val

    regime_enum = classify_race_regime(wetness, status, n_laps)
    return EpisodeSchedule(
        seed=seed,
        climate=climate,
        regime=regime_enum,
        wetness=wetness,
        forecast_5lap=forecast_5lap,
        status=status,
        neutral_left=neutral_left,
        lap_noise=lap_noise,
        fuel_noise=fuel_noise,
        wear_noise=wear_noise,
        risk_u=risk_u,
        traffic=traffic,
    )


# ── Candidate Strategies & Rollout Engine ─────────────────────────────────────


@dataclass(frozen=True)
class CandidateStrategy:
    """Declarative pit-strategy policy evaluated under CRN schedules."""

    strategy_id: str
    label: str
    compounds: tuple[Compound, ...]
    planned_pit_fractions: tuple[float, ...]
    sc_opportunistic: bool = True
    forecast_adaptive: bool = False
    pace_push: float = 0.0  # -0.35 (conserve) .. +0.35 (push)


def default_candidate_strategies() -> tuple[CandidateStrategy, ...]:
    """Standard dry & adaptive candidate suite evaluated per Grand Prix."""
    return (
        CandidateStrategy(
            strategy_id="1stop_m_h",
            label="1-Stop (M→H)",
            compounds=(Compound.MEDIUM, Compound.HARD),
            planned_pit_fractions=(0.42,),
            sc_opportunistic=True,
        ),
        CandidateStrategy(
            strategy_id="1stop_s_h",
            label="1-Stop (S→H)",
            compounds=(Compound.SOFT, Compound.HARD),
            planned_pit_fractions=(0.30,),
            sc_opportunistic=True,
        ),
        CandidateStrategy(
            strategy_id="2stop_s_m_h",
            label="2-Stop (S→M→H)",
            compounds=(Compound.SOFT, Compound.MEDIUM, Compound.HARD),
            planned_pit_fractions=(0.26, 0.60),
            sc_opportunistic=True,
        ),
        CandidateStrategy(
            strategy_id="2stop_m_h_m",
            label="2-Stop (M→H→M)",
            compounds=(Compound.MEDIUM, Compound.HARD, Compound.MEDIUM),
            planned_pit_fractions=(0.30, 0.68),
            sc_opportunistic=True,
        ),
        CandidateStrategy(
            strategy_id="adaptive_forecast",
            label="Adaptive Forecast (SC/Wet)",
            compounds=(Compound.MEDIUM, Compound.HARD),
            planned_pit_fractions=(0.40,),
            sc_opportunistic=True,
            forecast_adaptive=True,
        ),
    )


@dataclass(frozen=True)
class SingleRaceOutcome:
    """Detailed outcome of simulating one strategy on one ``EpisodeSchedule``."""

    strategy_id: str
    seed: int
    regime: RaceRegime
    race_time_s: float
    laps_completed: int
    dnf: bool
    dnf_reason: str | None
    fia_compliant: bool
    pit_stops: int
    sc_vsc_stops: int
    fuel_remaining_kg: float
    compounds_used: tuple[str, ...]
    stints: tuple[tuple[str, int], ...]


def _fia_rule_satisfied(dry_credited: set[Compound], wet_credited: bool) -> bool:
    """FIA Sporting Regulations Art. 30.5: >=2 dry compounds unless wet tyre used."""
    return wet_credited or len(dry_credited) >= 2


def simulate_strategy_on_schedule(
    strategy: CandidateStrategy,
    cfg: CircuitSimConfig,
    schedule: EpisodeSchedule,
    *,
    enforce_fuel_budget: bool = True,
    credit_tyre_after_lap: bool = True,
) -> SingleRaceOutcome:
    """Execute one deterministic lap-by-lap race rollout for ``strategy``.

    All randomness comes strictly from ``schedule`` (CRN).
    """
    n_laps = cfg.total_laps
    wp = cfg.wetness
    stress_mult = cfg.wear_stress_multiplier

    # Choose initial compound consistent with grid track wetness
    w0 = float(schedule.wetness[0])
    if w0 >= wp.inter_hi:
        compound = Compound.WET
    elif w0 >= wp.slick_limit:
        compound = Compound.INTER
    else:
        compound = strategy.compounds[0]

    planned_laps = [
        max(3, min(n_laps - 2, round(frac * n_laps)))
        for frac in strategy.planned_pit_fractions
    ]
    next_plan_idx = 0

    wear = 0.0
    fuel_kg = cfg.initial_fuel_kg
    cum_time = 0.0
    pit_stops = 0
    sc_vsc_stops = 0
    dry_credited: set[Compound] = set()
    wet_credited = False
    if not credit_tyre_after_lap:
        if compound in DRY_COMPOUNDS:
            dry_credited.add(compound)
        else:
            wet_credited = True

    stints_log: list[tuple[str, int]] = []
    current_stint_laps = 0
    dnf_reason: str | None = None
    laps_completed = 0

    # Pace multipliers (push > 0 saves lap time at higher wear & fuel burn)
    push = float(np.clip(strategy.pace_push, -0.5, 0.5))
    pace_delta_green = -0.75 * push
    pace_wear_mult_green = 1.0 + 0.45 * push
    pace_fuel_mult_green = 1.0 + 0.14 * push
    pace_risk_mult_green = 1.0 + 0.40 * max(0.0, push)

    for t in range(n_laps):
        lap_num = t + 1
        remaining = n_laps - t
        wetness = float(schedule.wetness[t])
        forecast = float(schedule.forecast_5lap[t])
        status = TrackStatus(int(schedule.status[t]))
        neutral = status != TrackStatus.GREEN
        neutral_left = int(schedule.neutral_left[t])
        legal_now = _fia_rule_satisfied(dry_credited, wet_credited)

        # ── Pit decision ──────────────────────────────────────────────────
        pit_target: Compound | None = None

        # 1. Weather crossover (reactive for fixed plans, anticipatory for adaptive)
        if strategy.forecast_adaptive:
            need_wet = (
                wetness >= 0.52 or forecast >= 0.62
                if compound == Compound.WET
                else wetness >= 0.78 or (wetness >= 0.52 and forecast >= 0.66)
            )
            need_inter = (
                wetness >= 0.25 or forecast >= 0.34
                if compound in DRY_COMPOUNDS
                else wetness >= 0.16 or forecast >= 0.24
            )
        else:
            need_wet = wetness >= wp.inter_hi + 0.08
            need_inter = wp.slick_limit <= wetness < wp.inter_hi + 0.08

        desired_family = (
            Compound.WET
            if need_wet
            else (Compound.INTER if need_inter else Compound.MEDIUM)
        )
        same_family = (compound == desired_family) or (
            compound in DRY_COMPOUNDS and desired_family in DRY_COMPOUNDS
        )

        if remaining >= 2 and not same_family:
            if desired_family in WET_COMPOUNDS:
                pit_target = desired_family
            else:
                # Re-entering slicks: pick a legal dry compound
                pit_target = (
                    Compound.SOFT
                    if remaining <= 16
                    else (
                        Compound.HARD
                        if Compound.HARD not in dry_credited
                        else Compound.MEDIUM
                    )
                )
                if not legal_now and pit_target in dry_credited:
                    for alt in (Compound.MEDIUM, Compound.HARD, Compound.SOFT):
                        if alt not in dry_credited:
                            pit_target = alt
                            break

        # 2. Scheduled or SC/VSC opportunistic dry stop
        if pit_target is None and remaining >= 2 and compound in DRY_COMPOUNDS:
            if next_plan_idx < len(planned_laps):
                planned_lap = planned_laps[next_plan_idx]
                next_comp = strategy.compounds[
                    min(next_plan_idx + 1, len(strategy.compounds) - 1)
                ]
                in_sc_window = (
                    strategy.sc_opportunistic
                    and neutral
                    and lap_num >= max(4, planned_lap - 8)
                    and (neutral_left == 1 or wear >= 0.48)
                )
                if lap_num >= planned_lap or in_sc_window:
                    pit_target = next_comp
                    next_plan_idx += 1
            elif strategy.forecast_adaptive and wear >= 0.74 and remaining >= 4:
                pit_target = (
                    Compound.SOFT
                    if remaining <= 16
                    and (legal_now or Compound.SOFT not in dry_credited)
                    else Compound.HARD
                )
            elif wear >= 0.88 and remaining >= 2:
                pit_target = Compound.SOFT if remaining <= 15 else Compound.MEDIUM

        # 3. Last-chance FIA Art. 30.5 compliance guard (penultimate lap)
        if (
            pit_target is None
            and remaining == 2
            and not legal_now
            and compound in DRY_COMPOUNDS
        ):
            for alt in (Compound.SOFT, Compound.MEDIUM, Compound.HARD):
                if alt != compound:
                    pit_target = alt
                    break

        is_pit = pit_target is not None

        # ── Lap physics (entry lap runs on current compound) ─────────────
        props = cfg.compounds[compound]
        if status == TrackStatus.SC:
            pace_delta = 0.0
            pace_wear_mult = SC_WEAR_MULTIPLIER
            pace_fuel_mult = SC_FUEL_MULTIPLIER
            risk_mult = NEUTRAL_RISK_MULTIPLIER
            neutral_floor = cfg.base_lap_time_s * SC_PACE_MULTIPLIER
            pit_loss = cfg.pit_loss_sc_s if is_pit else 0.0
        elif status == TrackStatus.VSC:
            pace_delta = 0.0
            pace_wear_mult = VSC_WEAR_MULTIPLIER
            pace_fuel_mult = VSC_FUEL_MULTIPLIER
            risk_mult = NEUTRAL_RISK_MULTIPLIER
            neutral_floor = cfg.base_lap_time_s * VSC_PACE_MULTIPLIER
            pit_loss = cfg.pit_loss_vsc_s if is_pit else 0.0
        else:
            pace_delta = 0.0 if is_pit else pace_delta_green
            pace_wear_mult = 1.0 if is_pit else pace_wear_mult_green
            pace_fuel_mult = 1.0 if is_pit else pace_fuel_mult_green
            risk_mult = 1.0 if is_pit else pace_risk_mult_green
            neutral_floor = 0.0
            pit_loss = cfg.pit_loss_green_s if is_pit else 0.0

        # Non-linear tyre cliff
        linear_pen = props.linear_wear_penalty_s * wear
        cliff_pen = 0.0
        if wear > props.cliff_threshold:
            rel = (wear - props.cliff_threshold) / max(
                1e-5, 1.0 - props.cliff_threshold
            )
            cliff_pen = props.cliff_max_penalty_s * (rel**props.cliff_exponent)
        tire_penalty = linear_pen + cliff_pen
        is_puncture = wear >= PUNCTURE_WEAR_THRESHOLD

        # Weather & dirty air
        wet_pen = wetness_lap_penalty(compound, wetness, wp)
        rain_slow = wp.rain_slowdown_s * wetness
        tr = float(schedule.traffic[t])
        traffic_pen = (
            0.0
            if neutral or tr <= 0.5
            else cfg.traffic_max_penalty_s * (tr - 0.5) / 0.5
        )
        traffic_wear = (
            1.0
            if neutral or tr <= 0.5
            else 1.0 + cfg.traffic_max_wear_extra * (tr - 0.5) / 0.5
        )

        # Fuel burn & 2026 reserve budget invariant
        fuel_pen = fuel_kg * cfg.fuel_time_penalty_per_kg
        fuel_burn = max(
            0.4,
            cfg.nominal_fuel_burn_per_lap_kg * pace_fuel_mult
            + float(schedule.fuel_noise[t]),
        )
        fuel_after = fuel_kg - fuel_burn
        fuel_shortfall = enforce_fuel_budget and fuel_after < cfg.fuel_reserve_kg
        fuel_kg = max(0.0, fuel_after)

        # Compound-wetness spin / crash risk
        risk = incident_risk(compound, wetness, wp) * risk_mult
        u_risk = float(schedule.risk_u[t])
        is_crash = u_risk < risk * wp.crash_fraction
        is_spin = (not is_crash) and (u_risk < risk)
        spin_time = wp.spin_time_loss_s if is_spin else 0.0

        lap_noise = float(schedule.lap_noise[t]) * (
            NEUTRAL_NOISE_MULTIPLIER if neutral else 1.0
        )
        potential = (
            cfg.base_lap_time_s
            + props.base_delta_s
            + pace_delta
            + fuel_pen
            + tire_penalty
            + wet_pen
            + rain_slow
            + traffic_pen
            + spin_time
            + lap_noise
        )
        lap_time = max(neutral_floor, potential) if neutral else potential
        lap_time = max(MIN_LAP_TIME_S, lap_time) + pit_loss
        cum_time += lap_time

        if is_puncture:
            dnf_reason = "puncture"
            break
        if is_crash:
            dnf_reason = "crash"
            break
        if fuel_shortfall:
            dnf_reason = "fuel_exhausted"
            break

        # Lap completed cleanly
        laps_completed += 1
        current_stint_laps += 1
        if credit_tyre_after_lap:
            if compound in DRY_COMPOUNDS:
                dry_credited.add(compound)
            else:
                wet_credited = True

        if is_pit and pit_target is not None:
            stints_log.append((compound.value, current_stint_laps))
            current_stint_laps = 0
            compound = pit_target
            wear = 0.0
            pit_stops += 1
            if neutral:
                sc_vsc_stops += 1
            if not credit_tyre_after_lap:
                if compound in DRY_COMPOUNDS:
                    dry_credited.add(compound)
                else:
                    wet_credited = True
        else:
            wear_step = (
                props.base_wear_rate
                * stress_mult
                * pace_wear_mult
                * (1.0 + 0.5 * wear**2)
                * wetness_wear_multiplier(compound, wetness, wp)
                * traffic_wear
                + float(schedule.wear_noise[t])
                + (wp.spin_wear_add if is_spin else 0.0)
            )
            wear = float(np.clip(wear + max(0.0, wear_step), 0.0, 1.0))

    if current_stint_laps > 0:
        stints_log.append((compound.value, current_stint_laps))

    fia_ok = _fia_rule_satisfied(dry_credited, wet_credited)
    if dnf_reason is None and not fia_ok:
        cum_time += FIA_ILLEGAL_TIME_PENALTY_S

    used_names = tuple(dict.fromkeys(comp for comp, _ in stints_log))
    return SingleRaceOutcome(
        strategy_id=strategy.strategy_id,
        seed=schedule.seed,
        regime=schedule.regime,
        race_time_s=float(cum_time),
        laps_completed=laps_completed,
        dnf=dnf_reason is not None,
        dnf_reason=dnf_reason,
        fia_compliant=fia_ok,
        pit_stops=pit_stops,
        sc_vsc_stops=sc_vsc_stops,
        fuel_remaining_kg=round(fuel_kg, 2),
        compounds_used=used_names,
        stints=tuple(stints_log),
    )


# ── Monte Carlo Aggregator & Sensitivity Audit ────────────────────────────────


@dataclass(frozen=True)
class StrategyOptionResult:
    """Aggregated Monte Carlo statistics for one candidate strategy."""

    strategy_id: str
    label: str
    win_probability_pct: float
    mean_race_time_s: float
    delta_vs_best_s: float
    ci95_vs_best_s: tuple[float, float]
    dnf_rate_pct: float
    fia_compliance_pct: float
    avg_pit_stops: float
    sc_vsc_stop_share_pct: float
    typical_stints: tuple[tuple[str, int], ...]


@dataclass(frozen=True)
class StrategyMonteCarloSummary:
    """Full CRN Monte Carlo strategy evaluation for a single Grand Prix."""

    event_name: str
    n_simulations: int
    pit_loss_green_s: float
    pit_loss_sc_s: float
    pit_loss_vsc_s: float
    sc_pit_savings_s: float
    regime_distribution_pct: dict[str, float]
    optimal_strategy_id: str
    optimal_strategy_label: str
    best_vs_runner_up_ci95_s: tuple[float, float]
    options: tuple[StrategyOptionResult, ...]

    def to_dashboard_dict(self) -> dict[str, Any]:
        """Serialize to Pydantic-validated JSON structure for ``TyreIntelligence``."""
        return {
            "n_simulations": self.n_simulations,
            "optimal_strategy_id": self.optimal_strategy_id,
            "optimal_strategy_label": self.optimal_strategy_label,
            "pit_loss_green_s": round(self.pit_loss_green_s, 1),
            "pit_loss_sc_s": round(self.pit_loss_sc_s, 1),
            "pit_loss_vsc_s": round(self.pit_loss_vsc_s, 1),
            "sc_pit_savings_s": round(self.sc_pit_savings_s, 1),
            "best_vs_runner_up_ci95_s": [
                round(self.best_vs_runner_up_ci95_s[0], 2),
                round(self.best_vs_runner_up_ci95_s[1], 2),
            ],
            "regime_distribution_pct": {
                k: round(v, 1) for k, v in self.regime_distribution_pct.items()
            },
            "options": [
                {
                    "strategy_id": opt.strategy_id,
                    "label": opt.label,
                    "win_probability_pct": round(opt.win_probability_pct, 1),
                    "mean_race_time_s": round(opt.mean_race_time_s, 2),
                    "delta_vs_best_s": round(opt.delta_vs_best_s, 2),
                    "ci95_vs_best_s": [
                        round(opt.ci95_vs_best_s[0], 2),
                        round(opt.ci95_vs_best_s[1], 2),
                    ],
                    "dnf_rate_pct": round(opt.dnf_rate_pct, 1),
                    "fia_compliance_pct": round(opt.fia_compliance_pct, 1),
                    "avg_pit_stops": round(opt.avg_pit_stops, 2),
                    "sc_vsc_stop_share_pct": round(opt.sc_vsc_stop_share_pct, 1),
                }
                for opt in self.options
            ],
        }


def run_monte_carlo_strategy(
    cfg: CircuitSimConfig,
    *,
    strategies: tuple[CandidateStrategy, ...] | None = None,
    n_seeds: int = DEFAULT_MC_SEEDS,
    base_seed: int = DEFAULT_MC_BASE_SEED,
    bootstrap_resamples: int = 4_000,
) -> StrategyMonteCarloSummary:
    """Run paired CRN Monte Carlo simulations across candidate pit strategies."""
    if n_seeds <= 0:
        msg = "n_seeds must be a positive integer."
        raise ValueError(msg)

    candidates = strategies or default_candidate_strategies()
    schedules = [build_episode_schedule(cfg, base_seed + i) for i in range(n_seeds)]

    outcomes_by_id: dict[str, list[SingleRaceOutcome]] = {
        s.strategy_id: [
            simulate_strategy_on_schedule(s, cfg, sched) for sched in schedules
        ]
        for s in candidates
    }

    # Count strict fastest-finisher wins per CRN seed
    win_counts: dict[str, int] = {s.strategy_id: 0 for s in candidates}
    for idx in range(n_seeds):
        finishers = [
            (s.strategy_id, outcomes_by_id[s.strategy_id][idx].race_time_s)
            for s in candidates
            if not outcomes_by_id[s.strategy_id][idx].dnf
        ]
        if finishers:
            winner_id = min(finishers, key=lambda pair: pair[1])[0]
            win_counts[winner_id] += 1

    # Rank strategies by mean finishing time (lower is faster)
    mean_times: dict[str, float] = {}
    for s in candidates:
        fin_times = [o.race_time_s for o in outcomes_by_id[s.strategy_id] if not o.dnf]
        mean_times[s.strategy_id] = (
            float(np.mean(fin_times)) if fin_times else float("inf")
        )

    ranked = sorted(candidates, key=lambda s: mean_times[s.strategy_id])
    best_id = ranked[0].strategy_id
    best_outcomes = outcomes_by_id[best_id]

    options_out: list[StrategyOptionResult] = []
    runner_up_ci: tuple[float, float] = (0.0, 0.0)

    for rank_idx, strat in enumerate(ranked):
        rows = outcomes_by_id[strat.strategy_id]
        strat_finishers = [o for o in rows if not o.dnf]
        dnf_rate = (len(rows) - len(strat_finishers)) / len(rows) * 100.0
        fia_rate = (
            sum(1 for o in strat_finishers if o.fia_compliant)
            / len(strat_finishers)
            * 100.0
            if strat_finishers
            else 0.0
        )
        total_pits = sum(o.pit_stops for o in rows)
        sc_pits = sum(o.sc_vsc_stops for o in rows)
        avg_pits = total_pits / len(rows)
        sc_share = (sc_pits / total_pits * 100.0) if total_pits > 0 else 0.0

        # Paired seed-by-seed time gap relative to best strategy (positive = slower)
        if strat.strategy_id == best_id:
            delta_mean = 0.0
            ci_bounds = (0.0, 0.0)
        else:
            paired_best: list[float] = []
            paired_curr: list[float] = []
            for o_best, o_curr in zip(best_outcomes, rows, strict=True):
                if not o_best.dnf and not o_curr.dnf:
                    paired_best.append(o_best.race_time_s)
                    paired_curr.append(o_curr.race_time_s)
            if paired_best:
                # positive = best_strategy saves seconds over current candidate
                bs: BootstrapSummary = paired_bootstrap_delta(
                    paired_best,
                    paired_curr,
                    higher_is_better=False,
                    n_resamples=bootstrap_resamples,
                    seed=42,
                )
                delta_mean = bs.mean
                ci_bounds = (bs.ci95_low, bs.ci95_high)
            else:
                delta_mean = 0.0
                ci_bounds = (0.0, 0.0)

        if rank_idx == 1:
            runner_up_ci = ci_bounds

        # Representative stint plan from median finisher
        typical_stints: tuple[tuple[str, int], ...] = ()
        if strat_finishers:
            sorted_fin = sorted(strat_finishers, key=lambda o: o.race_time_s)
            typical_stints = sorted_fin[len(sorted_fin) // 2].stints

        options_out.append(
            StrategyOptionResult(
                strategy_id=strat.strategy_id,
                label=strat.label,
                win_probability_pct=win_counts[strat.strategy_id] / n_seeds * 100.0,
                mean_race_time_s=mean_times[strat.strategy_id],
                delta_vs_best_s=delta_mean,
                ci95_vs_best_s=ci_bounds,
                dnf_rate_pct=dnf_rate,
                fia_compliance_pct=fia_rate,
                avg_pit_stops=avg_pits,
                sc_vsc_stop_share_pct=sc_share,
                typical_stints=typical_stints,
            )
        )

    regime_counts: dict[str, int] = {r.value: 0 for r in RaceRegime}
    for sched in schedules:
        regime_counts[sched.regime.value] += 1
    regime_dist = {k: v / n_seeds * 100.0 for k, v in regime_counts.items()}

    return StrategyMonteCarloSummary(
        event_name=cfg.event_name,
        n_simulations=n_seeds,
        pit_loss_green_s=cfg.pit_loss_green_s,
        pit_loss_sc_s=cfg.pit_loss_sc_s,
        pit_loss_vsc_s=cfg.pit_loss_vsc_s,
        sc_pit_savings_s=cfg.pit_loss_green_s - cfg.pit_loss_sc_s,
        regime_distribution_pct=regime_dist,
        optimal_strategy_id=best_id,
        optimal_strategy_label=ranked[0].label,
        best_vs_runner_up_ci95_s=runner_up_ci,
        options=tuple(options_out),
    )


@dataclass(frozen=True)
class SensitivityAuditRow:
    """Single rule-switch row from the physical/regulatory sensitivity audit."""

    enforce_fuel_budget: bool
    credit_tyre_after_lap: bool
    dnf_count: int
    fuel_dnf_count: int
    fia_compliant_finishers: int
    total_finishers: int
    mean_finish_time_s: float | None


def run_sensitivity_audit(
    strategy: CandidateStrategy,
    cfg: CircuitSimConfig,
    *,
    n_seeds: int = 50,
    base_seed: int = 202_600,
) -> list[SensitivityAuditRow]:
    """Audit a strategy across all 4 fuel and tyre-credit rule switches."""
    schedules = [build_episode_schedule(cfg, base_seed + i) for i in range(n_seeds)]
    audit_rows: list[SensitivityAuditRow] = []
    for strict_fuel in (False, True):
        for post_lap_credit in (False, True):
            outcomes = [
                simulate_strategy_on_schedule(
                    strategy,
                    cfg,
                    sched,
                    enforce_fuel_budget=strict_fuel,
                    credit_tyre_after_lap=post_lap_credit,
                )
                for sched in schedules
            ]
            finishers = [o for o in outcomes if not o.dnf]
            audit_rows.append(
                SensitivityAuditRow(
                    enforce_fuel_budget=strict_fuel,
                    credit_tyre_after_lap=post_lap_credit,
                    dnf_count=len(outcomes) - len(finishers),
                    fuel_dnf_count=sum(
                        1 for o in outcomes if o.dnf_reason == "fuel_exhausted"
                    ),
                    fia_compliant_finishers=sum(
                        1 for o in finishers if o.fia_compliant
                    ),
                    total_finishers=len(finishers),
                    mean_finish_time_s=(
                        float(np.mean([o.race_time_s for o in finishers]))
                        if finishers
                        else None
                    ),
                )
            )
    return audit_rows
