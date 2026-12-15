"""Leakage-free causal racecraft features derived from OpenF1 overtaking data.

Computes 2027-ready overtaking & defensive racecraft priors strictly from races
completed *before* ``target_race_date`` (``race_date < target_race_date``):

- ``driver_overtake_rate_5r``: rolling 5-race average overtakes made per race.
- ``driver_defensive_hold_rate_5r``: Bayesian-shrunk ratio of overtakes made to
  total overtaking interactions (made + lost), shrunk toward ``0.5`` with
  pseudocount ``PRIOR_INTERACTION_WEIGHT = 10.0`` so rookies do not get noisy
  0.0 / 1.0 extremes.
- ``circuit_overtaking_index``: historical circuit average total overtakes
  normalized by the prior-history median (``1.0`` = average overtaking circuit).
"""

from __future__ import annotations

from typing import Final

import pandas as pd

ROLLING_RACE_WINDOW: Final[int] = 5
PRIOR_HOLD_RATE: Final[float] = 0.5
PRIOR_INTERACTION_WEIGHT: Final[float] = 10.0
DEFAULT_CIRCUIT_OVERTAKING_INDEX: Final[float] = 1.0


def compute_causal_racecraft_features(
    history_df: pd.DataFrame,
    target_drivers: list[str],
    target_circuit_id: str,
    target_race_date: str | pd.Timestamp,
) -> pd.DataFrame:
    """Compute strictly causal racecraft priors for an upcoming race.

    Args:
        history_df: Historical race-level overtaking rows containing columns
            ``race_date``, ``circuit_id``, ``driver``, ``overtakes_made``,
            ``times_overtaken``, and ``race_total_overtakes``.
        target_drivers: Driver abbreviations entered for the target race.
        target_circuit_id: Canonical circuit identifier for the target race.
        target_race_date: Date of the target race; only rows strictly earlier
            than this timestamp are eligible.

    Returns:
        DataFrame with one row per driver in ``target_drivers`` and columns
        ``driver``, ``driver_overtake_rate_5r``,
        ``driver_defensive_hold_rate_5r``, and ``circuit_overtaking_index``.
    """
    cutoff = pd.Timestamp(target_race_date)
    if history_df.empty:
        return pd.DataFrame(
            [
                {
                    "driver": drv,
                    "driver_overtake_rate_5r": 0.0,
                    "driver_defensive_hold_rate_5r": PRIOR_HOLD_RATE,
                    "circuit_overtaking_index": DEFAULT_CIRCUIT_OVERTAKING_INDEX,
                }
                for drv in target_drivers
            ]
        )

    df = history_df.copy()
    df["race_date"] = pd.to_datetime(df["race_date"])
    causal = df.loc[df["race_date"] < cutoff].sort_values("race_date")

    if causal.empty:
        return pd.DataFrame(
            [
                {
                    "driver": drv,
                    "driver_overtake_rate_5r": 0.0,
                    "driver_defensive_hold_rate_5r": PRIOR_HOLD_RATE,
                    "circuit_overtaking_index": DEFAULT_CIRCUIT_OVERTAKING_INDEX,
                }
                for drv in target_drivers
            ]
        )

    # Circuit overtaking density normalized to global historical median.
    race_totals = causal.drop_duplicates(subset=["race_date", "circuit_id"])
    global_median = float(race_totals["race_total_overtakes"].median())
    circuit_rows = race_totals.loc[race_totals["circuit_id"] == target_circuit_id]
    if not circuit_rows.empty and global_median > 0.0:
        circuit_index = round(
            float(circuit_rows["race_total_overtakes"].mean()) / global_median, 3
        )
    else:
        circuit_index = DEFAULT_CIRCUIT_OVERTAKING_INDEX

    out_rows: list[dict[str, object]] = []
    for drv in target_drivers:
        drv_hist = causal.loc[causal["driver"] == drv].tail(ROLLING_RACE_WINDOW)
        if drv_hist.empty:
            out_rows.append(
                {
                    "driver": drv,
                    "driver_overtake_rate_5r": 0.0,
                    "driver_defensive_hold_rate_5r": PRIOR_HOLD_RATE,
                    "circuit_overtaking_index": circuit_index,
                }
            )
            continue

        made_sum = float(drv_hist["overtakes_made"].sum())
        lost_sum = float(drv_hist["times_overtaken"].sum())
        overtake_rate = round(made_sum / len(drv_hist), 3)
        hold_rate = round(
            (made_sum + PRIOR_HOLD_RATE * PRIOR_INTERACTION_WEIGHT)
            / (made_sum + lost_sum + PRIOR_INTERACTION_WEIGHT),
            4,
        )
        out_rows.append(
            {
                "driver": drv,
                "driver_overtake_rate_5r": overtake_rate,
                "driver_defensive_hold_rate_5r": hold_rate,
                "circuit_overtaking_index": circuit_index,
            }
        )

    return pd.DataFrame(out_rows)
