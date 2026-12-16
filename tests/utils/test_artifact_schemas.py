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


def test_validate_artifact_file_standings_and_dominance_marts(tmp_path: Path) -> None:
    """Validate FIA championship standings and all-time dominance Gold exports."""
    ds = tmp_path / "driver_standings_2026.json"
    ds.write_text(
        json.dumps(
            [
                {
                    "season": 2026,
                    "standing": 1,
                    "driver_id": "russell",
                    "full_name": "George Russell",
                    "nationality": "British",
                    "driver_region": "Europe",
                    "primary_constructor_id": "mercedes",
                    "primary_constructor_name": "Mercedes",
                    "gp_starts": 23,
                    "gp_wins": 7,
                    "gp_podiums": 14,
                    "gp_poles": 6,
                    "sprint_starts": 6,
                    "sprint_wins": 2,
                    "sprint_podiums": 4,
                    "total_points": 389.0,
                    "points_share_pct": 16.2,
                    "gap_to_champion": 0.0,
                    "is_champion": True,
                }
            ]
        ),
        encoding="utf-8",
    )
    validate_artifact_file(ds)

    cs = tmp_path / "constructor_standings_2026.json"
    cs.write_text(
        json.dumps(
            [
                {
                    "season": 2026,
                    "standing": 1,
                    "constructor_id": "mercedes",
                    "constructor_name": "Mercedes",
                    "nationality": "German",
                    "constructor_region": "Europe",
                    "gp_entries": 46,
                    "gp_wins": 11,
                    "gp_podiums": 24,
                    "gp_poles": 9,
                    "sprint_points": 42.0,
                    "total_points": 710.0,
                    "reliability_finish_rate_pct": 93.48,
                    "points_share_pct": 29.5,
                    "gap_to_champion": 0.0,
                    "is_champion": True,
                }
            ]
        ),
        encoding="utf-8",
    )
    validate_artifact_file(cs)

    dd = tmp_path / "driver_dominance_2026.json"
    dd.write_text(
        json.dumps(
            [
                {
                    "driver_id": "hamilton",
                    "full_name": "Lewis Hamilton",
                    "nationality": "British",
                    "driver_region": "Europe",
                    "first_season": 2007,
                    "last_season": 2026,
                    "seasons_active": 20,
                    "gp_starts": 380,
                    "total_championships": 7,
                    "gp_wins": 105,
                    "gp_podiums": 202,
                    "gp_poles": 104,
                    "sprint_wins": 1,
                    "career_points": 5000.5,
                    "win_rate_pct": 27.63,
                    "podium_rate_pct": 53.16,
                    "titles_per_season_pct": 35.0,
                    "greatness_score": 2356,
                    "era_adjusted_dominance_index": 124.8,
                }
            ]
        ),
        encoding="utf-8",
    )
    validate_artifact_file(dd)

    cd = tmp_path / "constructor_dominance_2026.json"
    cd.write_text(
        json.dumps(
            [
                {
                    "constructor_id": "ferrari",
                    "constructor_name": "Ferrari",
                    "nationality": "Italian",
                    "constructor_region": "Europe",
                    "first_season": 1950,
                    "last_season": 2026,
                    "seasons_active": 77,
                    "gp_entries": 2400,
                    "total_championships": 16,
                    "gp_wins": 248,
                    "gp_podiums": 830,
                    "gp_poles": 253,
                    "career_points": 10800.0,
                    "reliability_finish_rate_pct": 78.4,
                    "win_rate_pct": 10.33,
                    "podium_rate_pct": 34.58,
                    "greatness_score": 6570,
                    "era_adjusted_dominance_index": 72.1,
                }
            ]
        ),
        encoding="utf-8",
    )
    validate_artifact_file(cd)

    bad = tmp_path / "driver_standings_2026.json"
    bad.write_text(json.dumps({"not": "a list"}), encoding="utf-8")
    with pytest.raises(ValueError, match="expected list"):
        validate_artifact_file(bad)
