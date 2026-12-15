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


def test_validate_artifact_file_accepts_overtakes_and_team_radio(
    tmp_path: Path,
) -> None:
    """Valid overtakes and official F1 team_radio JSONs pass validation."""
    ov = tmp_path / "overtakes_round_23.json"
    ov.write_text(
        json.dumps(
            {
                "event": "Abu Dhabi Grand Prix",
                "year": 2026,
                "round": 23,
                "total_overtakes": 2,
                "drivers": [
                    {
                        "driver": "VER",
                        "team": "Red Bull Racing",
                        "color": "#3671C6",
                        "overtakes_made": 2,
                        "times_overtaken": 0,
                        "net_overtakes": 2,
                    }
                ],
                "top_duels": [{"attacker": "VER", "defender": "NOR", "passes": 2}],
            }
        ),
        encoding="utf-8",
    )
    validate_artifact_file(ov)

    tr = tmp_path / "team_radio_round_23.json"
    tr.write_text(
        json.dumps(
            {
                "event": "Abu Dhabi Grand Prix",
                "year": 2026,
                "round": 23,
                "clip_count": 1,
                "clips": [
                    {
                        "driver": "VER",
                        "full_name": "Max Verstappen",
                        "team": "Red Bull Racing",
                        "color": "#3671C6",
                        "date": "2026-12-06T12:55:14+00:00",
                        "lap": 1,
                        "recording_url": (
                            "https://livetiming.formula1.com/static/2026/radio.mp3"
                        ),
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    validate_artifact_file(tr)


def test_validate_artifact_file_rejects_untrusted_team_radio_url(
    tmp_path: Path,
) -> None:
    """Untrusted team_radio recording_url must fail strict regex validation."""
    tr = tmp_path / "team_radio_round_23.json"
    tr.write_text(
        json.dumps(
            {
                "event": "Abu Dhabi Grand Prix",
                "year": 2026,
                "round": 23,
                "clip_count": 1,
                "clips": [
                    {
                        "driver": "VER",
                        "team": "Red Bull Racing",
                        "color": "#3671C6",
                        "date": "2026-12-06T12:55:14+00:00",
                        "lap": 1,
                        "recording_url": "https://evil.example.com/payload.mp3",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        validate_artifact_file(tr)
