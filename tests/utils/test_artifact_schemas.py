"""Unit tests for Pandera & Pydantic artifact validation contracts."""

from __future__ import annotations

import json
from pathlib import Path

import pandera.errors as pa_errors
import pytest

from f1_predictions.utils.artifact_schemas import validate_artifact_file


def test_validate_artifact_file_accepts_valid_actual_results(tmp_path: Path) -> None:
    """Valid actual_results JSON passes schema validation."""
    p = tmp_path / "actual_results_round_22.json"
    p.write_text(
        json.dumps({"results": [{"driver": "VER", "position": 1, "team": "Red Bull"}]}),
        encoding="utf-8",
    )
    validate_artifact_file(p)


def test_validate_artifact_file_rejects_empty_results(tmp_path: Path) -> None:
    """Empty actual_results list must raise ValueError / ValidationError."""
    p = tmp_path / "actual_results_round_22.json"
    p.write_text(json.dumps({"results": []}), encoding="utf-8")
    with pytest.raises(ValueError):
        validate_artifact_file(p)


def test_validate_artifact_file_rejects_invalid_predictions_csv(tmp_path: Path) -> None:
    """Negative predicted laptime in predictions.csv must fail Pandera check."""
    p = tmp_path / "predictions.csv"
    p.write_text(
        "Driver,Team,predicted_laptime_xgb_s\nVER,Red Bull,-5.0\n",
        encoding="utf-8",
    )
    with pytest.raises(pa_errors.SchemaError):
        validate_artifact_file(p)
