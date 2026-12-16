"""Leakage-free 2027 historical affinity, sprint specialization & experience features.

Consumes the unified Star Schema fact (``main.f1_history.gold_fact_session_results``)
and driver/race metadata to enrich pre-race and lap-level feature matrices with
temporally causal signals:

1. **Sprint Weekend Specialization:** captures drivers and constructors who
   outperform in short Sprint formats (6 rounds/season).
2. **Driver Experience & Age Curve (Bayesian-shrunk):** prevents rookies
   (e.g., ``ANT``, ``HAD``, ``BEA``, ``BOR``, ``LIN``) from receiving noisy
   ``0.0``/``1.0`` circuit rates by shrinking small samples toward global priors.
3. **Constructor Reliability & Driver Circuit Affinity (3-year window):**
   focuses attrition and overtaking signals on recent technical eras to calibrate
   LightGBM P05/P95 uncertainty bands on attrition-heavy street circuits.
4. **Home-Race / Regional Context:** provides both weak tabular features and
   rich context for Gemini pre-race intelligence briefings.

Strict Leakage Guarantee:
    Every historical lookup filters ``race_date < target_race_date`` (strict
    inequality). Rows on or after ``target_race_date`` are excluded before any
    aggregation is computed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

import numpy as np
import pandas as pd

from f1_predictions.utils.logging_setup import get_logger

logger = get_logger(__name__)

# Ordered tuple of all 11 features produced by ``add_historical_affinity_features``.
HISTORICAL_AFFINITY_FEATURES: Final[tuple[str, ...]] = (
    "driver_sprint_avg_pos_gained",
    "driver_sprint_to_race_delta",
    "constructor_sprint_points_rate",
    "driver_age_at_race_years",
    "career_starts_prior",
    "circuit_starts_prior",
    "circuit_podium_rate_prior",
    "constructor_circuit_dnf_rate_3yr",
    "driver_circuit_pos_gained_3yr",
    "is_home_race",
    "is_home_region",
)

# Ordered tuple of 6 strictly causal championship momentum & dominance features
# produced by ``add_championship_momentum_features`` (Workstream C / v8.0.0).
CHAMPIONSHIP_MOMENTUM_FEATURES: Final[tuple[str, ...]] = (
    "driver_prior_wdc_rank",
    "constructor_prior_wcc_rank",
    "driver_career_titles_prior",
    "driver_era_dominance_prior",
    "in_season_points_gap_to_leader",
    "teammate_points_ratio_prior",
)

_DEFAULT_WDC_RANK: Final[float] = 12.0
_DEFAULT_WCC_RANK: Final[float] = 6.0
_TEAMMATE_RATIO_PRIOR_NUM: Final[float] = 5.0
_TEAMMATE_RATIO_PRIOR_DENOM: Final[float] = 10.0

# Bayesian shrinkage priors chosen so rookies / first-time circuit entrants
# smoothly revert toward modern F1 grid baselines rather than extreme 0/1 values.
_DEFAULT_GRID_AGE_YEARS: Final[float] = 26.5
_GLOBAL_PODIUM_RATE_PRIOR: Final[float] = 0.15
_PODIUM_PRIOR_STRENGTH: Final[float] = 3.0
_GLOBAL_DNF_RATE_PRIOR: Final[float] = 0.10
_DNF_PRIOR_STRENGTH: Final[float] = 4.0
_RECENT_WINDOW_YEARS: Final[int] = 3


@dataclass(frozen=True)
class RaceContext:
    """Target race metadata used to enforce strict temporal filtering.

    Attributes:
        target_race_date: Scheduled date of the target Grand Prix.
        circuit_id: Canonical circuit identifier (e.g., ``yas_marina``).
        circuit_country: Normalized host country (e.g., ``United Arab Emirates``).
        circuit_region: Geographic region (e.g., ``Middle East``).
    """

    target_race_date: date
    circuit_id: str
    circuit_country: str = ""
    circuit_region: str = ""


def _to_timestamp(value: date | pd.Timestamp | str) -> pd.Timestamp:
    """Convert a date-like value into a timezone-naive pandas Timestamp."""
    ts = pd.Timestamp(value)
    if ts.tzinfo is not None:
        ts = ts.tz_convert(None)
    return ts


def _bayesian_rate(
    successes: float,
    trials: float,
    prior_rate: float,
    prior_strength: float,
) -> float:
    """Compute a Beta-Binomial posterior mean with configurable prior strength.

    Args:
        successes: Observed count of positive outcomes.
        trials: Total observed trials (``>= 0``).
        prior_rate: Global baseline rate in ``[0.0, 1.0]``.
        prior_strength: Effective pseudo-count weight of the prior (``> 0``).

    Returns:
        Posterior mean rate strictly bounded in ``[0.0, 1.0]``.
    """
    denom = max(trials, 0.0) + prior_strength
    if denom <= 0.0:
        return prior_rate
    return float((max(successes, 0.0) + prior_strength * prior_rate) / denom)


def _normalize_key(series: pd.Series) -> pd.Series:
    """Normalize string join identifiers to stripped lowercase."""
    return series.astype(str).str.strip().str.lower()


def _filter_strictly_prior(
    fact_df: pd.DataFrame,
    target_ts: pd.Timestamp,
) -> pd.DataFrame:
    """Return a copy of ``fact_df`` containing only rows strictly before ``target_ts``.

    Args:
        fact_df: Historical session results DataFrame with ``race_date``.
        target_ts: Exclusive upper-bound timestamp for the target race.

    Returns:
        Filtered DataFrame guaranteed to contain zero rows on or after ``target_ts``.

    Raises:
        KeyError: If ``race_date`` is missing from a non-empty ``fact_df``.
    """
    if fact_df.empty:
        return fact_df.copy()
    if "race_date" not in fact_df.columns:
        msg = "fact_df must contain a 'race_date' column for temporal leakage guards."
        raise KeyError(msg)

    parsed_dates = pd.to_datetime(fact_df["race_date"], errors="coerce", utc=False)
    if getattr(parsed_dates.dt, "tz", None) is not None:
        parsed_dates = parsed_dates.dt.tz_convert(None)

    mask = parsed_dates.notna() & (parsed_dates < target_ts)
    filtered = fact_df.loc[mask].copy()
    filtered["_parsed_race_date"] = parsed_dates.loc[mask]
    return filtered


def add_historical_affinity_features(
    df: pd.DataFrame,
    race_context: RaceContext,
    fact_history: pd.DataFrame | None = None,
    drivers_dim: pd.DataFrame | None = None,
    *,
    driver_col: str = "driver_id",
    constructor_col: str = "constructor_id",
) -> pd.DataFrame:
    """Append 11 leakage-free 2027 historical affinity & sprint features to ``df``.

    Args:
        df: Target race/lap feature DataFrame containing driver and constructor
            identifiers.
        race_context: Target race date, circuit ID, country, and region.
        fact_history: Historical ``gold_fact_session_results`` DataFrame (both
            ``RACE`` and ``SPRINT`` rows). When ``None`` or empty, clean priors
            are populated so inference never crashes on cold-start runs.
        drivers_dim: Optional ``gold_dim_drivers`` DataFrame providing
            ``date_of_birth``, ``home_country``, and ``region`` per driver.
        driver_col: Column in ``df`` identifying each driver (falls back to
            ``Driver`` or ``Abbreviation`` when absent).
        constructor_col: Column in ``df`` identifying each constructor (falls
            back to ``Team`` or ``TeamName`` when absent).

    Returns:
        Copy of ``df`` with all 11 ``HISTORICAL_AFFINITY_FEATURES`` columns as
        ``float32``.

    Raises:
        TypeError: If ``df`` is not a pandas DataFrame.
    """
    if not isinstance(df, pd.DataFrame):
        msg = f"Expected df to be pd.DataFrame, got {type(df).__name__}"
        raise TypeError(msg)

    result = df.copy()
    target_ts = _to_timestamp(race_context.target_race_date)
    recent_cutoff_ts = target_ts - pd.Timedelta(days=int(_RECENT_WINDOW_YEARS * 365.25))
    target_circuit = race_context.circuit_id.strip().lower()
    target_country = race_context.circuit_country.strip().lower()
    target_region = race_context.circuit_region.strip().lower()

    resolved_driver_col = next(
        (c for c in (driver_col, "driver_id", "Driver", "Abbreviation") if c in result),
        None,
    )
    resolved_ctor_col = next(
        (
            c
            for c in (constructor_col, "constructor_id", "Team", "TeamName")
            if c in result
        ),
        None,
    )

    # Seed neutral priors so cold-start or missing metadata yields valid floats.
    defaults: dict[str, float] = {
        "driver_sprint_avg_pos_gained": 0.0,
        "driver_sprint_to_race_delta": 0.0,
        "constructor_sprint_points_rate": 0.0,
        "driver_age_at_race_years": _DEFAULT_GRID_AGE_YEARS,
        "career_starts_prior": 0.0,
        "circuit_starts_prior": 0.0,
        "circuit_podium_rate_prior": _GLOBAL_PODIUM_RATE_PRIOR,
        "constructor_circuit_dnf_rate_3yr": _GLOBAL_DNF_RATE_PRIOR,
        "driver_circuit_pos_gained_3yr": 0.0,
        "is_home_race": 0.0,
        "is_home_region": 0.0,
    }
    for col, val in defaults.items():
        result[col] = np.float32(val)

    if result.empty or resolved_driver_col is None:
        return result

    driver_keys = _normalize_key(result[resolved_driver_col])
    ctor_keys = (
        _normalize_key(result[resolved_ctor_col])
        if resolved_ctor_col is not None
        else pd.Series("", index=result.index)
    )

    # ── 1. Driver demographics & home-race context ────────────────────────────
    if drivers_dim is not None and not drivers_dim.empty and "driver_id" in drivers_dim:
        dim = drivers_dim.copy()
        dim["_drv_key"] = _normalize_key(dim["driver_id"])
        dim = dim.drop_duplicates(subset=["_drv_key"], keep="last").set_index(
            "_drv_key"
        )

        if "date_of_birth" in dim.columns:
            dob = pd.to_datetime(dim["date_of_birth"], errors="coerce")
            age_map = ((target_ts - dob).dt.days / 365.25).dropna().to_dict()
            result["driver_age_at_race_years"] = (
                driver_keys.map(age_map)
                .fillna(_DEFAULT_GRID_AGE_YEARS)
                .astype("float32")
            )

        if target_country and "home_country" in dim.columns:
            home_map = (
                dim["home_country"]
                .fillna("")
                .astype(str)
                .str.strip()
                .str.lower()
                .eq(target_country)
                .astype("float32")
                .to_dict()
            )
            result["is_home_race"] = (
                driver_keys.map(home_map).fillna(0.0).astype("float32")
            )

        if target_region and target_region != "other" and "region" in dim.columns:
            region_map = (
                dim["region"]
                .fillna("")
                .astype(str)
                .str.strip()
                .str.lower()
                .eq(target_region)
                .astype("float32")
                .to_dict()
            )
            result["is_home_region"] = (
                driver_keys.map(region_map).fillna(0.0).astype("float32")
            )

    # ── 2. Strictly prior session history aggregations ────────────────────────
    if fact_history is None or fact_history.empty:
        return result

    prior = _filter_strictly_prior(fact_history, target_ts)
    if prior.empty:
        return result

    prior["_drv_key"] = _normalize_key(prior["driver_id"])
    prior["_ctor_key"] = (
        _normalize_key(prior["constructor_id"])
        if "constructor_id" in prior.columns
        else ""
    )
    prior["_circuit_key"] = (
        _normalize_key(prior["circuit_id"]) if "circuit_id" in prior.columns else ""
    )
    session_series = (
        prior["session_type"].astype(str).str.strip().str.upper()
        if "session_type" in prior.columns
        else pd.Series("RACE", index=prior.index)
    )
    prior["_session_type"] = session_series

    races = prior.loc[prior["_session_type"] == "RACE"]
    sprints = prior.loc[prior["_session_type"] == "SPRINT"]

    # Career GP starts prior to target race
    if not races.empty:
        career_starts_map = races.groupby("_drv_key").size().astype("float32").to_dict()
        result["career_starts_prior"] = (
            driver_keys.map(career_starts_map).fillna(0.0).astype("float32")
        )

    # Circuit-specific driver starts & Bayesian-shrunk podium rate
    circuit_races = races.loc[races["_circuit_key"] == target_circuit]
    if not circuit_races.empty:
        starts_s = circuit_races.groupby("_drv_key").size()
        podiums_s = (
            circuit_races.groupby("_drv_key")["is_podium"].sum()
            if "is_podium" in circuit_races.columns
            else pd.Series(0.0, index=starts_s.index)
        )
        circuit_starts_map = starts_s.astype("float32").to_dict()
        podium_rate_map = {
            drv: _bayesian_rate(
                float(podiums_s.get(drv, 0.0)),
                float(cnt),
                _GLOBAL_PODIUM_RATE_PRIOR,
                _PODIUM_PRIOR_STRENGTH,
            )
            for drv, cnt in starts_s.items()
        }
        result["circuit_starts_prior"] = (
            driver_keys.map(circuit_starts_map).fillna(0.0).astype("float32")
        )
        result["circuit_podium_rate_prior"] = (
            driver_keys.map(podium_rate_map)
            .fillna(_GLOBAL_PODIUM_RATE_PRIOR)
            .astype("float32")
        )

    # 3-year rolling window at target circuit: constructor DNF rate + driver pos gained
    recent_circuit = circuit_races.loc[
        circuit_races["_parsed_race_date"] >= recent_cutoff_ts
    ]
    if not recent_circuit.empty:
        if "is_dnf" in recent_circuit.columns and resolved_ctor_col is not None:
            ctor_entries = recent_circuit.groupby("_ctor_key").size()
            ctor_dnfs = recent_circuit.groupby("_ctor_key")["is_dnf"].sum()
            ctor_dnf_map = {
                ctor: _bayesian_rate(
                    float(ctor_dnfs.get(ctor, 0.0)),
                    float(cnt),
                    _GLOBAL_DNF_RATE_PRIOR,
                    _DNF_PRIOR_STRENGTH,
                )
                for ctor, cnt in ctor_entries.items()
            }
            result["constructor_circuit_dnf_rate_3yr"] = (
                ctor_keys.map(ctor_dnf_map)
                .fillna(_GLOBAL_DNF_RATE_PRIOR)
                .astype("float32")
            )

        if "positions_gained" in recent_circuit.columns:
            drv_pos_map = (
                recent_circuit.groupby("_drv_key")["positions_gained"]
                .mean()
                .dropna()
                .to_dict()
            )
            result["driver_circuit_pos_gained_3yr"] = (
                driver_keys.map(drv_pos_map).fillna(0.0).astype("float32")
            )

    # Sprint specialization features (2021+ Sprint format)
    if not sprints.empty:
        if "positions_gained" in sprints.columns:
            sprint_gain_map = (
                sprints.groupby("_drv_key")["positions_gained"]
                .mean()
                .dropna()
                .to_dict()
            )
            result["driver_sprint_avg_pos_gained"] = (
                driver_keys.map(sprint_gain_map).fillna(0.0).astype("float32")
            )

        if "points" in sprints.columns and resolved_ctor_col is not None:
            ctor_sprint_pts = (
                sprints.groupby("_ctor_key")["points"].mean().dropna().to_dict()
            )
            result["constructor_sprint_points_rate"] = (
                ctor_keys.map(ctor_sprint_pts).fillna(0.0).astype("float32")
            )

        if (
            "finish_position" in sprints.columns
            and "finish_position" in races.columns
            and not races.empty
        ):
            classified_sprints = (
                sprints.loc[sprints["is_classified"].astype(bool)]
                if "is_classified" in sprints.columns
                else sprints
            )
            classified_races = (
                races.loc[races["is_classified"].astype(bool)]
                if "is_classified" in races.columns
                else races
            )
            sprint_avg = classified_sprints.groupby("_drv_key")[
                "finish_position"
            ].mean()
            race_avg = classified_races.groupby("_drv_key")["finish_position"].mean()
            shared = sprint_avg.index.intersection(race_avg.index)
            delta_map = (race_avg.loc[shared] - sprint_avg.loc[shared]).to_dict()
            result["driver_sprint_to_race_delta"] = (
                driver_keys.map(delta_map).fillna(0.0).astype("float32")
            )

    logger.info(
        "Added %d historical affinity features for circuit=%s (prior_rows=%d)",
        len(HISTORICAL_AFFINITY_FEATURES),
        target_circuit,
        len(prior),
    )
    return result


def add_championship_momentum_features(
    df: pd.DataFrame,
    race_context: RaceContext,
    driver_standings: pd.DataFrame | None = None,
    constructor_standings: pd.DataFrame | None = None,
    fact_history: pd.DataFrame | None = None,
    *,
    driver_col: str = "driver_id",
    constructor_col: str = "constructor_id",
) -> pd.DataFrame:
    """Append 6 strictly causal championship momentum & dominance features.

    Enforces two independent temporal firewalls so zero future information can
    ever leak into model training or pre-race inference:
      1. Season-level standings & career titles filter ``season < target_season``.
      2. In-season title gap & teammate points ratio filter
         ``season == target_season AND race_date < target_race_date``.

    Args:
        df: Target race/lap feature DataFrame containing driver and constructor
            identifiers.
        race_context: Target race metadata (``target_race_date`` defines the
            causal cutoff).
        driver_standings: Optional ``main.f1_history.gold_driver_standings``
            DataFrame.
        constructor_standings: Optional
            ``main.f1_history.gold_constructor_standings`` DataFrame.
        fact_history: Optional ``main.f1_history.gold_fact_session_results``
            DataFrame for strictly prior in-season points accumulation.
        driver_col: Driver identifier column in ``df``.
        constructor_col: Constructor identifier column in ``df``.

    Returns:
        Copy of ``df`` with all 6 :data:`CHAMPIONSHIP_MOMENTUM_FEATURES`
        appended as finite ``float32`` columns.

    Raises:
        TypeError: If ``df`` is not a ``pd.DataFrame``.
    """
    if not isinstance(df, pd.DataFrame):
        msg = f"Expected df to be pd.DataFrame, got {type(df).__name__}"
        raise TypeError(msg)

    result = df.copy()
    result["driver_prior_wdc_rank"] = np.float32(_DEFAULT_WDC_RANK)
    result["constructor_prior_wcc_rank"] = np.float32(_DEFAULT_WCC_RANK)
    result["driver_career_titles_prior"] = np.float32(0.0)
    result["driver_era_dominance_prior"] = np.float32(0.0)
    result["in_season_points_gap_to_leader"] = np.float32(0.0)
    result["teammate_points_ratio_prior"] = np.float32(0.5)

    if result.empty:
        return result

    resolved_drv_col = (
        driver_col
        if driver_col in result.columns
        else ("Driver" if "Driver" in result.columns else None)
    )
    resolved_ctor_col = (
        constructor_col
        if constructor_col in result.columns
        else ("Team" if "Team" in result.columns else None)
    )
    if resolved_drv_col is None:
        return result

    target_ts = _to_timestamp(race_context.target_race_date)
    target_season = int(target_ts.year)
    driver_keys = _normalize_key(result[resolved_drv_col])
    ctor_keys = (
        _normalize_key(result[resolved_ctor_col])
        if resolved_ctor_col is not None
        else pd.Series("", index=result.index)
    )

    # 1. Strictly prior-season WDC rank, career titles & era-adjusted dominance
    if (
        driver_standings is not None
        and not driver_standings.empty
        and {"season", "driver_id"}.issubset(driver_standings.columns)
    ):
        prior_ds = driver_standings.loc[
            pd.to_numeric(driver_standings["season"], errors="coerce") < target_season
        ].copy()
        if not prior_ds.empty:
            prior_ds["_drv_key"] = _normalize_key(prior_ds["driver_id"])
            if "standing" in prior_ds.columns:
                latest_rows = prior_ds.sort_values("season").drop_duplicates(
                    subset=["_drv_key"], keep="last"
                )
                rank_map = (
                    latest_rows.set_index("_drv_key")["standing"]
                    .astype(float)
                    .to_dict()
                )
                result["driver_prior_wdc_rank"] = (
                    driver_keys.map(rank_map)
                    .fillna(_DEFAULT_WDC_RANK)
                    .astype("float32")
                )

            if "is_champion" in prior_ds.columns:
                titles_series = (
                    prior_ds.groupby("_drv_key")["is_champion"].sum().astype(float)
                )
                result["driver_career_titles_prior"] = (
                    driver_keys.map(titles_series.to_dict())
                    .fillna(0.0)
                    .astype("float32")
                )

            # Causal era-adjusted dominance computed exclusively on season < target
            gp_starts = (
                prior_ds.groupby("_drv_key")["gp_starts"].sum()
                if "gp_starts" in prior_ds.columns
                else pd.Series(dtype=float)
            )
            gp_wins = (
                prior_ds.groupby("_drv_key")["gp_wins"].sum()
                if "gp_wins" in prior_ds.columns
                else pd.Series(dtype=float)
            )
            gp_podiums = (
                prior_ds.groupby("_drv_key")["gp_podiums"].sum()
                if "gp_podiums" in prior_ds.columns
                else pd.Series(dtype=float)
            )
            seasons_cnt = prior_ds.groupby("_drv_key")["season"].nunique()
            avg_share = (
                prior_ds.groupby("_drv_key")["points_share_pct"].mean()
                if "points_share_pct" in prior_ds.columns
                else pd.Series(0.0, index=seasons_cnt.index)
            )
            titles_cnt = (
                prior_ds.groupby("_drv_key")["is_champion"].sum()
                if "is_champion" in prior_ds.columns
                else pd.Series(0.0, index=seasons_cnt.index)
            )
            if not gp_starts.empty:
                dom_map: dict[str, float] = {}
                for drv, starts_val in gp_starts.items():
                    s_f = float(starts_val)
                    w_rate = (
                        100.0 * float(gp_wins.get(drv, 0.0)) / s_f if s_f > 0 else 0.0
                    )
                    p_rate = (
                        100.0 * float(gp_podiums.get(drv, 0.0)) / s_f
                        if s_f > 0
                        else 0.0
                    )
                    n_seasons = max(float(seasons_cnt.get(drv, 1.0)), 1.0)
                    t_rate = 100.0 * float(titles_cnt.get(drv, 0.0)) / n_seasons
                    share = float(avg_share.get(drv, 0.0))
                    dom_map[str(drv)] = round(
                        w_rate * 1.5 + p_rate * 0.5 + t_rate * 1.2 + share, 2
                    )
                result["driver_era_dominance_prior"] = (
                    driver_keys.map(dom_map).fillna(0.0).astype("float32")
                )

    # 2. Strictly prior-season WCC constructor rank
    if (
        constructor_standings is not None
        and not constructor_standings.empty
        and resolved_ctor_col is not None
        and {"season", "constructor_id", "standing"}.issubset(
            constructor_standings.columns
        )
    ):
        prior_cs = constructor_standings.loc[
            pd.to_numeric(constructor_standings["season"], errors="coerce")
            < target_season
        ].copy()
        if not prior_cs.empty:
            prior_cs["_ctor_key"] = _normalize_key(prior_cs["constructor_id"])
            latest_cs = prior_cs.sort_values("season").drop_duplicates(
                subset=["_ctor_key"], keep="last"
            )
            wcc_map = (
                latest_cs.set_index("_ctor_key")["standing"].astype(float).to_dict()
            )
            result["constructor_prior_wcc_rank"] = (
                ctor_keys.map(wcc_map).fillna(_DEFAULT_WCC_RANK).astype("float32")
            )

    # 3. Strictly prior in-season title gap & Bayesian teammate points share
    if fact_history is not None and not fact_history.empty:
        prior_fact = _filter_strictly_prior(fact_history, target_ts)
        if not prior_fact.empty and "season" in prior_fact.columns:
            in_season = prior_fact.loc[
                pd.to_numeric(prior_fact["season"], errors="coerce") == target_season
            ].copy()
            if (
                not in_season.empty
                and "driver_id" in in_season.columns
                and "points" in in_season.columns
            ):
                in_season["_drv_key"] = _normalize_key(in_season["driver_id"])
                drv_pts = (
                    in_season.groupby("_drv_key")["points"]
                    .sum()
                    .fillna(0.0)
                    .astype(float)
                )
                if not drv_pts.empty:
                    leader_pts = float(drv_pts.max())
                    gap_map = {
                        str(drv): max(0.0, leader_pts - float(pts))
                        for drv, pts in drv_pts.items()
                    }
                    result["in_season_points_gap_to_leader"] = (
                        driver_keys.map(gap_map).fillna(leader_pts).astype("float32")
                    )

                if "constructor_id" in in_season.columns:
                    in_season["_ctor_key"] = _normalize_key(in_season["constructor_id"])
                    team_pts = (
                        in_season.groupby("_ctor_key")["points"]
                        .sum()
                        .fillna(0.0)
                        .astype(float)
                    )
                    ratios: list[float] = []
                    for d_key, c_key in zip(driver_keys, ctor_keys, strict=True):
                        d_p = float(drv_pts.get(d_key, 0.0))
                        t_p = float(team_pts.get(c_key, 0.0))
                        ratio = (d_p + _TEAMMATE_RATIO_PRIOR_NUM) / (
                            max(t_p, d_p) + _TEAMMATE_RATIO_PRIOR_DENOM
                        )
                        ratios.append(min(max(ratio, 0.0), 1.0))
                    result["teammate_points_ratio_prior"] = np.asarray(
                        ratios, dtype=np.float32
                    )

    logger.info(
        "Added %d causal championship momentum features for season=%d",
        len(CHAMPIONSHIP_MOMENTUM_FEATURES),
        target_season,
    )
    return result


def build_gemini_affinity_context(
    enriched_df: pd.DataFrame,
    race_context: RaceContext,
    driver_col: str = "driver_id",
) -> str:
    """Format home-race, rookie, and circuit-affinity highlights for Gemini prompts.

    Args:
        enriched_df: Output of :func:`add_historical_affinity_features`.
        race_context: Target race metadata.
        driver_col: Driver identifier column in ``enriched_df``.

    Returns:
        Compact Markdown summary block suitable for Gemini pre-race briefings.
    """
    if enriched_df.empty or driver_col not in enriched_df.columns:
        return ""

    unique = enriched_df.drop_duplicates(subset=[driver_col])
    lines: list[str] = [
        f"### Historical Circuit Affinity Context ({race_context.circuit_id})"
    ]

    if "is_home_race" in unique.columns:
        home_drivers = (
            unique.loc[unique["is_home_race"] >= 0.5, driver_col].astype(str).tolist()
        )
        if home_drivers:
            lines.append(f"- **Home-race drivers:** {', '.join(home_drivers)}")

    if "career_starts_prior" in unique.columns:
        rookies = (
            unique.loc[unique["career_starts_prior"] < 20.0, driver_col]
            .astype(str)
            .tolist()
        )
        if rookies:
            lines.append(
                f"- **Low-experience / rookie grid entrants (<20 starts):** "
                f"{', '.join(rookies)}"
            )

    if "circuit_podium_rate_prior" in unique.columns:
        top_affinity = unique.sort_values(
            "circuit_podium_rate_prior", ascending=False
        ).head(3)
        formatted = ", ".join(
            f"{row[driver_col]} ({float(row['circuit_podium_rate_prior']) * 100:.0f}%)"
            for _, row in top_affinity.iterrows()
        )
        lines.append(f"- **Top prior circuit podium affinity:** {formatted}")

    if "driver_career_titles_prior" in unique.columns:
        champs = unique.loc[unique["driver_career_titles_prior"] >= 1.0].sort_values(
            "driver_career_titles_prior", ascending=False
        )
        if not champs.empty:
            champ_str = ", ".join(
                f"{row[driver_col]} ({int(row['driver_career_titles_prior'])}x WDC)"
                for _, row in champs.iterrows()
            )
            lines.append(f"- **World Champions on grid:** {champ_str}")

    if "in_season_points_gap_to_leader" in unique.columns:
        contenders = unique.sort_values("in_season_points_gap_to_leader").head(3)
        if float(contenders["in_season_points_gap_to_leader"].max()) > 0.0:
            parts: list[str] = []
            for _, row in contenders.iterrows():
                gap_val = float(row["in_season_points_gap_to_leader"])
                label = "Leader" if gap_val == 0.0 else f"-{gap_val:.0f} pts"
                parts.append(f"{row[driver_col]} ({label})")
            lines.append(
                f"- **Championship battle entering weekend:** {', '.join(parts)}"
            )

    return "\n".join(lines)
