"""Tests for the ``--skip-ai`` artifact-preservation helpers."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import master_pipeline


def test_read_existing_artifact_prefers_the_results_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The event directory wins over the summaries copy."""
    monkeypatch.setattr(master_pipeline, "REPORTS_BASE", tmp_path)
    results = tmp_path / "2026" / "Australian_Grand_Prix" / "results"
    summaries = tmp_path / "2026" / "summaries"
    results.mkdir(parents=True)
    summaries.mkdir(parents=True)
    (results / "tyre_intelligence_round_1.json").write_text(
        json.dumps({"proven_strategy_insight": "RESULTS COPY"}), encoding="utf-8"
    )
    (summaries / "tyre_intelligence_round_1.json").write_text(
        json.dumps({"proven_strategy_insight": "SUMMARIES COPY"}), encoding="utf-8"
    )

    loaded = master_pipeline._read_existing_artifact(
        "tyre_intelligence_round_1.json", 2026, "Australian_Grand_Prix"
    )

    assert loaded is not None
    assert loaded["proven_strategy_insight"] == "RESULTS COPY"


def test_read_existing_artifact_returns_none_when_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A round without a prior artifact yields ``None`` so callers use fallback."""
    monkeypatch.setattr(master_pipeline, "REPORTS_BASE", tmp_path)

    assert (
        master_pipeline._read_existing_artifact(
            "tyre_intelligence_round_9.json", 2026, "Italian_Grand_Prix"
        )
        is None
    )


def test_existing_text_artifact_returns_contents(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Existing narrative markdown is detected and returned verbatim."""
    monkeypatch.setattr(master_pipeline, "REPORTS_BASE", tmp_path)
    summaries = tmp_path / "2026" / "summaries"
    summaries.mkdir(parents=True)
    (summaries / "report_round_2.md").write_text("KEEP ME", encoding="utf-8")

    text = master_pipeline._existing_text_artifact(
        "report_round_2.md", 2026, "Chinese_Grand_Prix"
    )

    assert text == "KEEP ME"


def test_existing_text_artifact_returns_none_when_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A missing narrative lets ``--skip-ai`` write the documented fallback."""
    monkeypatch.setattr(master_pipeline, "REPORTS_BASE", tmp_path)

    assert (
        master_pipeline._existing_text_artifact(
            "predicted_report_round_3.md", 2026, "Japanese_Grand_Prix"
        )
        is None
    )
