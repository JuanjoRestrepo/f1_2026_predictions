"""Paired-bootstrap confidence interval and statistical comparison utilities.

Provides deterministic percentile bootstrap intervals and paired delta tests
following best-practice statistical reporting (effect size + 95% CI + IQR).
Used both by the CRN Monte Carlo race strategy engine and post-race model
calibration evaluation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

DEFAULT_BOOTSTRAP_RESAMPLES: int = 10_000
DEFAULT_BOOTSTRAP_SEED: int = 42


@dataclass(frozen=True)
class BootstrapSummary:
    """Statistical summary with percentile bootstrap 95% confidence interval."""

    n: int
    mean: float
    median: float
    iqr_low: float
    iqr_high: float
    ci95_low: float
    ci95_high: float
    wins: int | None = None

    @property
    def excludes_zero(self) -> bool:
        """Return True when the 95% confidence interval does not straddle zero."""
        return self.ci95_low > 0.0 or self.ci95_high < 0.0

    def to_dict(self, decimals: int = 3) -> dict[str, Any]:
        """Serialize summary to a JSON-safe dictionary."""
        out: dict[str, Any] = {
            "n": self.n,
            "mean": round(self.mean, decimals),
            "median": round(self.median, decimals),
            "iqr": [round(self.iqr_low, decimals), round(self.iqr_high, decimals)],
            "ci95": [round(self.ci95_low, decimals), round(self.ci95_high, decimals)],
        }
        if self.wins is not None:
            out["wins"] = self.wins
            out["win_rate_pct"] = round(
                (self.wins / self.n * 100.0) if self.n > 0 else 0.0, 1
            )
        return out


def bootstrap_mean_ci(
    values: list[float] | np.ndarray[Any, Any],
    *,
    n_resamples: int = DEFAULT_BOOTSTRAP_RESAMPLES,
    seed: int = DEFAULT_BOOTSTRAP_SEED,
) -> BootstrapSummary:
    """Compute mean, median, IQR, and 95% percentile bootstrap CI of a sample.

    Args:
        values: One-dimensional sequence of numeric observations.
        n_resamples: Number of bootstrap resamples (default 10,000).
        seed: Deterministic RNG seed for reproducibility.

    Returns:
        ``BootstrapSummary`` with point estimates and interval bounds.

    Raises:
        ValueError: If ``values`` is empty or ``n_resamples <= 0``.
    """
    arr = np.asarray(values, dtype=np.float64).ravel()
    arr = arr[np.isfinite(arr)]
    if arr.size == 0:
        msg = "bootstrap_mean_ci requires at least one finite observation."
        raise ValueError(msg)
    if n_resamples <= 0:
        msg = "n_resamples must be a positive integer."
        raise ValueError(msg)

    q25, q50, q75 = np.percentile(arr, [25.0, 50.0, 75.0])
    if arr.size == 1:
        val = float(arr[0])
        return BootstrapSummary(
            n=1,
            mean=val,
            median=val,
            iqr_low=val,
            iqr_high=val,
            ci95_low=val,
            ci95_high=val,
        )

    rng = np.random.default_rng(seed)
    idx = rng.integers(0, arr.size, size=(n_resamples, arr.size))
    boot_means = arr[idx].mean(axis=1)
    ci_low, ci_high = np.percentile(boot_means, [2.5, 97.5])
    return BootstrapSummary(
        n=int(arr.size),
        mean=float(arr.mean()),
        median=float(q50),
        iqr_low=float(q25),
        iqr_high=float(q75),
        ci95_low=float(ci_low),
        ci95_high=float(ci_high),
    )


def paired_bootstrap_delta(
    candidate: list[float] | np.ndarray[Any, Any],
    baseline: list[float] | np.ndarray[Any, Any],
    *,
    higher_is_better: bool = False,
    n_resamples: int = DEFAULT_BOOTSTRAP_RESAMPLES,
    seed: int = DEFAULT_BOOTSTRAP_SEED,
) -> BootstrapSummary:
    """Compute paired-seed improvement of ``candidate`` over ``baseline``.

    Positive deltas always favor ``candidate``:
    - When ``higher_is_better=False`` (e.g. race time in s): ``baseline - candidate``.
    - When ``higher_is_better=True`` (e.g. Spearman rho): ``candidate - baseline``.

    Args:
        candidate: Metrics for the candidate policy/model across shared seeds.
        baseline: Metrics for the reference policy/model across identical seeds.
        higher_is_better: Direction of improvement.
        n_resamples: Bootstrap resample count.
        seed: Deterministic RNG seed.

    Returns:
        ``BootstrapSummary`` including strict win count (``delta > 0``).

    Raises:
        ValueError: If input lengths mismatch or contain no finite pairs.
    """
    c_arr = np.asarray(candidate, dtype=np.float64).ravel()
    b_arr = np.asarray(baseline, dtype=np.float64).ravel()
    if c_arr.size != b_arr.size:
        msg = (
            f"Paired inputs must have equal length; got {c_arr.size} and {b_arr.size}."
        )
        raise ValueError(msg)

    mask = np.isfinite(c_arr) & np.isfinite(b_arr)
    if not np.any(mask):
        msg = "paired_bootstrap_delta requires at least one finite pair."
        raise ValueError(msg)

    deltas = (
        (c_arr[mask] - b_arr[mask]) if higher_is_better else (b_arr[mask] - c_arr[mask])
    )
    base = bootstrap_mean_ci(deltas, n_resamples=n_resamples, seed=seed)
    wins = int(np.count_nonzero(deltas > 0.0))
    return BootstrapSummary(
        n=base.n,
        mean=base.mean,
        median=base.median,
        iqr_low=base.iqr_low,
        iqr_high=base.iqr_high,
        ci95_low=base.ci95_low,
        ci95_high=base.ci95_high,
        wins=wins,
    )
