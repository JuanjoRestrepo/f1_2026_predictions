"""Unit tests for paired bootstrap confidence interval utilities."""

from __future__ import annotations

import numpy as np
import pytest

from f1_predictions.evaluation.bootstrap_metrics import (
    bootstrap_mean_ci,
    paired_bootstrap_delta,
)


def test_bootstrap_mean_ci_is_deterministic_and_ordered() -> None:
    """Identical seeds yield identical intervals with ci_low <= mean <= ci_high."""
    sample = [0.62, 0.71, 0.78, 0.85, 0.90, 0.68, 0.74, 0.81]
    a = bootstrap_mean_ci(sample, n_resamples=2_000, seed=42)
    b = bootstrap_mean_ci(sample, n_resamples=2_000, seed=42)
    assert a == b
    assert a.n == len(sample)
    assert a.ci95_low <= a.mean <= a.ci95_high
    assert a.iqr_low <= a.median <= a.iqr_high
    assert a.excludes_zero is True


def test_bootstrap_mean_ci_handles_singleton_and_rejects_empty() -> None:
    """Single finite observation collapses cleanly; empty raises ValueError."""
    single = bootstrap_mean_ci([0.82])
    assert single.mean == pytest.approx(0.82)
    assert single.ci95_low == pytest.approx(0.82)
    assert single.ci95_high == pytest.approx(0.82)

    with pytest.raises(ValueError, match="at least one finite"):
        bootstrap_mean_ci([float("nan")])


def test_paired_bootstrap_delta_time_saved_and_higher_is_better() -> None:
    """Paired deltas orient improvement correctly and count strict wins."""
    # Race time (lower is better): candidate consistently 4-6s faster than baseline.
    baseline_s = np.array([5000.0, 5010.0, 4995.0, 5020.0, 5005.0, 5015.0])
    candidate_s = baseline_s - np.array([5.0, 4.5, 6.0, 5.2, 4.8, 5.5])
    res_time = paired_bootstrap_delta(
        candidate_s, baseline_s, higher_is_better=False, n_resamples=2_000, seed=42
    )
    assert res_time.mean > 4.5
    assert res_time.ci95_low > 0.0
    assert res_time.excludes_zero is True
    assert res_time.wins == 6

    # Spearman rho (higher is better): candidate improves rank correlation.
    res_rho = paired_bootstrap_delta(
        [0.80, 0.85, 0.78, 0.90],
        [0.70, 0.75, 0.72, 0.80],
        higher_is_better=True,
        n_resamples=2_000,
        seed=42,
    )
    assert res_rho.mean == pytest.approx(0.09, abs=1e-6)
    assert res_rho.wins == 4
    assert res_rho.to_dict()["win_rate_pct"] == 100.0


def test_paired_bootstrap_delta_rejects_mismatched_lengths() -> None:
    """Mismatched sample lengths fail loudly instead of silently truncating."""
    with pytest.raises(ValueError, match="equal length"):
        paired_bootstrap_delta([1.0, 2.0], [1.0])
