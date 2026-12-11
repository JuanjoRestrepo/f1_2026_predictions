"""Unit tests for FastAPI v1 historical Gold intelligence endpoints."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from f1_predictions.api.history_router import clear_history_cache, router


def _seed_gold_artifacts(tmp_path: Path) -> Path:
    season_dir = tmp_path / "2026"
    season_dir.mkdir(parents=True)

    (season_dir / "circuit_dna_2026.json").write_text(
        json.dumps(
            [
                {
                    "round": 23,
                    "event_name": "Abu Dhabi Grand Prix",
                    "race_date": "2026-12-06",
                    "circuit_id": "yas_marina",
                    "circuit_name": "Yas Marina Circuit",
                    "country": "United Arab Emirates",
                    "locality": "Abu Dhabi",
                    "latitude": 24.4672,
                    "longitude": 54.6031,
                    "has_coordinates": True,
                    "all_time_races_held": 17,
                    "modern_races_held": 12,
                    "modern_pole_win_rate": 0.667,
                    "modern_dnf_rate": 0.145,
                    "modern_avg_positions_gained": 0.42,
                    "modern_top_winner_driver_id": "max_verstappen",
                    "modern_top_winner_driver_name": "Max Verstappen",
                    "modern_top_winner_driver_wins": 4,
                    "modern_dna_signature": "position_critical",
                    "has_history": True,
                }
            ]
        ),
        encoding="utf-8",
    )

    (season_dir / "driver_circuit_history_2026.json").write_text(
        json.dumps(
            [
                {
                    "circuit_id": "yas_marina",
                    "driver_id": "max_verstappen",
                    "driver_code": "VER",
                    "driver_name": "Max Verstappen",
                    "starts": 10,
                    "wins": 4,
                    "podiums": 6,
                    "poles": 4,
                    "avg_finish": 3.1,
                    "avg_positions_gained": 0.4,
                    "dnf_rate": 0.1,
                    "total_points": 166.0,
                    "sprint_starts": 0,
                    "sprint_wins": 0,
                    "sprint_points": 0.0,
                    "last_season": 2025,
                },
                {
                    "circuit_id": "red_bull_ring",
                    "driver_id": "max_verstappen",
                    "driver_code": "VER",
                    "driver_name": "Max Verstappen",
                    "starts": 11,
                    "wins": 4,
                    "podiums": 7,
                    "poles": 5,
                    "avg_finish": 2.4,
                    "avg_positions_gained": 1.2,
                    "dnf_rate": 0.09,
                    "total_points": 190.0,
                    "sprint_starts": 3,
                    "sprint_wins": 3,
                    "sprint_points": 24.0,
                    "last_season": 2025,
                },
            ]
        ),
        encoding="utf-8",
    )

    (season_dir / "sprint_vs_race_2026.json").write_text(
        json.dumps(
            [
                {
                    "entity_type": "driver",
                    "entity_id": "max_verstappen",
                    "entity_code": "VER",
                    "entity_name": "Max Verstappen",
                    "race_starts": 110,
                    "sprint_starts": 22,
                    "race_points": 1950.0,
                    "sprint_points": 152.0,
                    "total_points": 2102.0,
                    "sprint_points_share_pct": 7.23,
                    "race_wins": 55,
                    "sprint_wins": 11,
                    "race_avg_finish": 2.3,
                    "sprint_avg_finish": 1.8,
                    "sprint_vs_race_finish_delta": 0.5,
                    "sprint_avg_positions_gained": 0.9,
                }
            ]
        ),
        encoding="utf-8",
    )

    (season_dir / "constructor_reliability_2026.json").write_text(
        json.dumps(
            [
                {
                    "constructor_id": "mercedes",
                    "constructor_name": "Mercedes",
                    "nationality": "German",
                    "region": "Europe",
                    "total_entries": 650,
                    "seasons_raced": 18,
                    "first_season": 1954,
                    "last_season": 2025,
                    "career_wins": 130,
                    "career_podiums": 298,
                    "career_poles": 141,
                    "career_points": 7800.0,
                    "career_dnf_rate": 0.092,
                    "modern_dnf_rate": 0.071,
                    "modern_entries": 490,
                    "sprint_entries": 44,
                    "sprint_wins": 2,
                    "sprint_points": 165.0,
                    "sprint_dnf_rate": 0.023,
                }
            ]
        ),
        encoding="utf-8",
    )
    return tmp_path


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    seeded = _seed_gold_artifacts(tmp_path)
    monkeypatch.setenv("F1_API_REPORTS_DIR", str(seeded))
    monkeypatch.delenv("F1_DASHBOARD_DATA_BASE_URL", raising=False)
    clear_history_cache()

    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


@pytest.mark.unit
def test_get_circuit_dna_returns_geo_and_signature(client: TestClient) -> None:
    resp = client.get("/api/v1/circuits/yas_marina/dna")
    assert resp.status_code == 200
    body = resp.json()
    assert body["circuit_id"] == "yas_marina"
    assert body["latitude"] == pytest.approx(24.4672)
    assert body["longitude"] == pytest.approx(54.6031)
    assert body["modern_top_winner_driver_name"] == "Max Verstappen"
    assert body["modern_dna_signature"] == "position_critical"


@pytest.mark.unit
def test_get_circuit_dna_404_when_unknown(client: TestClient) -> None:
    resp = client.get("/api/v1/circuits/nonexistent_track/dna")
    assert resp.status_code == 404


@pytest.mark.unit
def test_get_driver_career_matches_code_and_filters(client: TestClient) -> None:
    # Lookup by 3-letter FIA code
    resp = client.get("/api/v1/drivers/VER/career")
    assert resp.status_code == 200
    body = resp.json()
    assert body["driver_id"] == "max_verstappen"
    assert body["total_wins"] == 8
    assert body["sprint_split"]["sprint_wins"] == 11
    assert len(body["circuits"]) == 2

    # Filter by circuit_id
    circuit_resp = client.get(
        "/api/v1/drivers/max_verstappen/career?circuit_id=yas_marina"
    )
    assert circuit_resp.status_code == 200
    assert len(circuit_resp.json()["circuits"]) == 1

    # Filter by session_type=SPRINT
    sprint_resp = client.get("/api/v1/drivers/VER/career?session_type=SPRINT")
    assert sprint_resp.status_code == 200
    assert sprint_resp.json()["total_starts"] == 3
    assert sprint_resp.json()["total_wins"] == 3
    assert len(sprint_resp.json()["circuits"]) == 1


@pytest.mark.unit
def test_get_constructor_reliability(client: TestClient) -> None:
    resp = client.get("/api/v1/constructors/Mercedes/reliability")
    assert resp.status_code == 200
    body = resp.json()
    assert body["constructor_id"] == "mercedes"
    assert body["modern_dnf_rate"] == pytest.approx(0.071)
    assert body["region"] == "Europe"

    missing = client.get("/api/v1/constructors/ghost_team/reliability")
    assert missing.status_code == 404
