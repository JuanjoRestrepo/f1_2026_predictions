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

    (season_dir / "driver_standings_2026.json").write_text(
        json.dumps(
            [
                {
                    "season": 2025,
                    "standing": 2,
                    "driver_id": "max_verstappen",
                    "full_name": "Max Verstappen",
                    "nationality": "Dutch",
                    "driver_region": "Europe",
                    "primary_constructor_id": "red_bull",
                    "primary_constructor_name": "Red Bull",
                    "gp_starts": 24,
                    "gp_wins": 7,
                    "gp_podiums": 14,
                    "gp_poles": 6,
                    "sprint_starts": 6,
                    "sprint_wins": 2,
                    "sprint_podiums": 4,
                    "total_points": 410.0,
                    "points_share_pct": 17.5,
                    "gap_to_champion": 12.0,
                    "is_champion": False,
                },
                {
                    "season": 2026,
                    "standing": 1,
                    "driver_id": "max_verstappen",
                    "full_name": "Max Verstappen",
                    "nationality": "Dutch",
                    "driver_region": "Europe",
                    "primary_constructor_id": "red_bull",
                    "primary_constructor_name": "Red Bull",
                    "gp_starts": 23,
                    "gp_wins": 9,
                    "gp_podiums": 16,
                    "gp_poles": 8,
                    "sprint_starts": 6,
                    "sprint_wins": 3,
                    "sprint_podiums": 5,
                    "total_points": 450.0,
                    "points_share_pct": 19.2,
                    "gap_to_champion": 0.0,
                    "is_champion": True,
                },
                {
                    "season": 2026,
                    "standing": 2,
                    "driver_id": "hamilton",
                    "full_name": "Lewis Hamilton",
                    "nationality": "British",
                    "driver_region": "Europe",
                    "primary_constructor_id": "ferrari",
                    "primary_constructor_name": "Ferrari",
                    "gp_starts": 23,
                    "gp_wins": 5,
                    "gp_podiums": 13,
                    "gp_poles": 4,
                    "sprint_starts": 6,
                    "sprint_wins": 1,
                    "sprint_podiums": 2,
                    "total_points": 388.0,
                    "points_share_pct": 16.5,
                    "gap_to_champion": 62.0,
                    "is_champion": False,
                },
            ]
        ),
        encoding="utf-8",
    )

    (season_dir / "constructor_standings_2026.json").write_text(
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
                    "gp_wins": 10,
                    "gp_podiums": 22,
                    "gp_poles": 8,
                    "sprint_points": 35.0,
                    "total_points": 690.0,
                    "reliability_finish_rate_pct": 93.4,
                    "points_share_pct": 29.4,
                    "gap_to_champion": 0.0,
                    "is_champion": True,
                }
            ]
        ),
        encoding="utf-8",
    )

    (season_dir / "driver_dominance_2026.json").write_text(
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
                    "career_points": 5000.0,
                    "win_rate_pct": 27.6,
                    "podium_rate_pct": 53.2,
                    "titles_per_season_pct": 35.0,
                    "greatness_score": 2356,
                    "era_adjusted_dominance_index": 124.8,
                },
                {
                    "driver_id": "fangio",
                    "full_name": "Juan Manuel Fangio",
                    "nationality": "Argentine",
                    "driver_region": "South America",
                    "first_season": 1950,
                    "last_season": 1958,
                    "seasons_active": 8,
                    "gp_starts": 51,
                    "total_championships": 5,
                    "gp_wins": 24,
                    "gp_podiums": 35,
                    "gp_poles": 29,
                    "sprint_wins": 0,
                    "career_points": 277.6,
                    "win_rate_pct": 47.06,
                    "podium_rate_pct": 68.63,
                    "titles_per_season_pct": 62.5,
                    "greatness_score": 845,
                    "era_adjusted_dominance_index": 204.2,
                },
            ]
        ),
        encoding="utf-8",
    )

    (season_dir / "constructor_dominance_2026.json").write_text(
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


@pytest.mark.unit
def test_get_driver_and_constructor_standings(client: TestClient) -> None:
    d_resp = client.get("/api/v1/standings/drivers?season=2026")
    assert d_resp.status_code == 200
    d_body = d_resp.json()
    assert d_body["season"] == 2026
    assert d_body["total_drivers"] == 2
    assert d_body["standings"][0]["driver_id"] == "max_verstappen"
    assert d_body["standings"][0]["is_champion"] is True

    c_resp = client.get("/api/v1/standings/constructors?season=2026")
    assert c_resp.status_code == 200
    assert c_resp.json()["standings"][0]["constructor_id"] == "mercedes"

    assert client.get("/api/v1/standings/drivers?season=1950").status_code == 404
    assert client.get("/api/v1/standings/constructors?season=1950").status_code == 404


@pytest.mark.unit
def test_get_all_time_dominance_and_rivalries(client: TestClient) -> None:
    by_greatness = client.get(
        "/api/v1/dominance?entity=drivers&sort_by=greatness_score"
    )
    assert by_greatness.status_code == 200
    assert by_greatness.json()["items"][0]["entity_id"] == "hamilton"

    by_era = client.get(
        "/api/v1/dominance?entity=drivers&sort_by=era_adjusted_dominance_index"
    )
    assert by_era.status_code == 200
    assert by_era.json()["items"][0]["entity_id"] == "fangio"

    ctors = client.get("/api/v1/dominance?entity=constructors")
    assert ctors.status_code == 200
    assert ctors.json()["items"][0]["entity_id"] == "ferrari"

    riv = client.get(
        "/api/v1/rivalries?drivers=max_verstappen,hamilton&from_season=2025&to_season=2026"
    )
    assert riv.status_code == 200
    r_body = riv.json()
    assert len(r_body["drivers"]) == 2
    assert len(r_body["drivers"][0]["seasons"]) == 2

    assert client.get("/api/v1/rivalries?drivers=nobody").status_code == 404
