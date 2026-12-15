"""Unit tests for the OpenF1 API client and artifact builders."""

from __future__ import annotations

from unittest.mock import patch

from f1_predictions.ingestion.openf1_client import (
    build_gap_to_leader,
    build_pit_stop_efficiency,
    get_session_key,
)


def test_get_session_key_returns_none_on_empty_response() -> None:
    """Empty session list from OpenF1 should return None cleanly."""
    with patch("f1_predictions.ingestion.openf1_client._get", return_value=[]):
        assert get_session_key(2026, 22) is None


def test_get_session_key_returns_int_when_found() -> None:
    """Valid OpenF1 /sessions row should resolve to integer session_key."""
    sample = [
        {
            "session_key": 9912,
            "country_name": "Qatar",
            "location": "Lusail",
            "date_start": "2026-11-29T16:00:00+00:00",
            "is_cancelled": False,
        }
    ]
    with patch("f1_predictions.ingestion.openf1_client._get", return_value=sample):
        assert get_session_key(2026, 22, event_name="Qatar Grand Prix") == 9912


def test_get_session_key_skips_cancelled_and_matches_by_event() -> None:
    """Cancelled sessions should be ignored when resolving by event_name."""
    sample = [
        {
            "session_key": 1001,
            "country_name": "Bahrain",
            "location": "Sakhir",
            "date_start": "2026-04-12T15:00:00+00:00",
            "is_cancelled": True,
        },
        {
            "session_key": 11428,
            "country_name": "Qatar",
            "location": "Lusail",
            "date_start": "2026-11-29T16:00:00+00:00",
            "is_cancelled": False,
        },
    ]
    with patch("f1_predictions.ingestion.openf1_client._get", return_value=sample):
        assert get_session_key(2026, 22, event_name="Qatar Grand Prix") == 11428


def test_build_gap_to_leader_maps_sc_and_drivers() -> None:
    """Safety Car windows and per-driver gaps should map into the expected schema."""
    intervals = [
        {"driver_number": 1, "lap_number": 1, "gap_to_leader": "0.0"},
        {"driver_number": 1, "lap_number": 2, "gap_to_leader": "0.0"},
        {"driver_number": 4, "lap_number": 1, "gap_to_leader": "+1.450"},
        {"driver_number": 4, "lap_number": 2, "gap_to_leader": "+2.100"},
        {"driver_number": 4, "lap_number": 3, "gap_to_leader": "1 LAP"},
    ]
    race_control = [
        {
            "date": "2026-11-29T17:10:00Z",
            "lap_number": 10,
            "message": "SAFETY CAR DEPLOYED",
        },
        {
            "date": "2026-11-29T17:15:00Z",
            "lap_number": 13,
            "message": "SAFETY CAR IN THIS LAP",
        },
        {
            "date": "2026-11-29T17:25:00Z",
            "lap_number": 20,
            "message": "VIRTUAL SAFETY CAR DEPLOYED",
        },
        {
            "date": "2026-11-29T17:27:00Z",
            "lap_number": 21,
            "message": "VIRTUAL SAFETY CAR ENDING",
        },
    ]
    drivers_meta = [
        {"driver_number": 1, "name_acronym": "VER"},
        {"driver_number": 4, "name_acronym": "NOR"},
    ]

    result = build_gap_to_leader(
        intervals=intervals,
        race_control=race_control,
        drivers_meta=drivers_meta,
        event_name="Qatar Grand Prix",
        year=2026,
    )

    assert result["event"] == "Qatar Grand Prix"
    assert result["year"] == 2026
    assert result["total_laps"] == 3
    assert result["safety_car_laps"] == [
        {"start_lap": 10, "end_lap": 13, "type": "SC"},
        {"start_lap": 20, "end_lap": 21, "type": "VSC"},
    ]

    drivers_by_code = {d["driver"]: d for d in result["drivers"]}
    assert drivers_by_code["VER"]["gaps_s"] == {"1": 0.0, "2": 0.0}
    assert drivers_by_code["NOR"]["gaps_s"] == {"1": 1.45, "2": 2.1, "3": 999.0}
    assert drivers_by_code["NOR"]["team"] == "McLaren"


def test_build_pit_stop_efficiency_aggregates_by_team() -> None:
    """Pit stops should be grouped by team with stationary time clamped >= 0."""
    pit_stops = [
        {"driver_number": 4, "lap_number": 18, "pit_duration": 21.45},
        {"driver_number": 81, "lap_number": 20, "pit_duration": 20.80},
        {"driver_number": 1, "lap_number": 15, "pit_duration": 16.50},
    ]
    drivers_meta = [
        {"driver_number": 4, "name_acronym": "NOR"},
        {"driver_number": 81, "name_acronym": "PIA"},
        {"driver_number": 1, "name_acronym": "VER"},
    ]

    result = build_pit_stop_efficiency(
        pit_stops=pit_stops,
        drivers_meta=drivers_meta,
        event_name="Qatar Grand Prix",
        year=2026,
    )

    teams = {t["team"]: t for t in result["teams"]}
    assert len(teams["McLaren"]["stops"]) == 2
    assert teams["McLaren"]["stops"][0] == {
        "driver": "NOR",
        "lap": 18,
        "pit_duration_s": 21.45,
        "stationary_s": 3.45,
    }
    # Transit estimate is 18.0 s, so 16.50 s clamps stationary_s to 0.0
    assert teams["Red Bull Racing"]["stops"][0]["stationary_s"] == 0.0


def test_build_stints_tyre_fallback_and_weather_fallback() -> None:
    """OpenF1 /stints and /weather fallbacks produce valid dashboard payloads."""
    from f1_predictions.ingestion.openf1_client import (
        build_stints_tyre_fallback,
        build_weather_fallback,
    )

    drivers_meta = [
        {
            "driver_number": 16,
            "name_acronym": "LEC",
            "full_name": "CHARLES LECLERC",
            "team_name": "Ferrari",
            "team_colour": "E8002D",
        }
    ]
    stints = [
        {
            "driver_number": 16,
            "stint_number": 1,
            "lap_start": 1,
            "lap_end": 21,
            "compound": "SOFT",
        },
        {
            "driver_number": 16,
            "stint_number": 2,
            "lap_start": 22,
            "lap_end": 58,
            "compound": "HARD",
        },
    ]
    tyre = build_stints_tyre_fallback(
        stints, drivers_meta, "Abu Dhabi Grand Prix", 2026
    )
    assert tyre["total_laps"] == 58
    assert tyre["source"] == "openf1_stints_fallback"
    assert tyre["drivers"][0]["driver"] == "LEC"
    assert len(tyre["drivers"][0]["stints"]) == 2

    weather = build_weather_fallback(
        [
            {
                "air_temperature": 26.8,
                "track_temperature": 32.6,
                "humidity": 64.0,
                "wind_speed": 1.0,
                "rainfall": 0,
            },
            {
                "air_temperature": 27.2,
                "track_temperature": 33.4,
                "humidity": 66.0,
                "wind_speed": 2.0,
                "rainfall": 0,
            },
        ],
        "Abu Dhabi Grand Prix",
        2026,
        target_date="2026-12-06",
    )
    assert weather["provider"] == "openf1_weather"
    assert weather["race_day"]["air_temp_c"] == 27.0
    assert weather["race_day"]["track_temp_c"] == 33.0
    assert weather["risk_level"] == "low"


def test_build_overtakes_racecraft_and_team_radio_filters_urls() -> None:
    """Overtakes computes net delta/duels; team_radio filters untrusted URLs."""
    from f1_predictions.ingestion.openf1_client import (
        build_overtakes_racecraft,
        build_team_radio,
    )

    drivers_meta = [
        {
            "driver_number": 3,
            "name_acronym": "VER",
            "full_name": "MAX VERSTAPPEN",
            "team_name": "Red Bull Racing",
            "team_colour": "3671C6",
        },
        {
            "driver_number": 4,
            "name_acronym": "NOR",
            "full_name": "LANDO NORRIS",
            "team_name": "McLaren",
            "team_colour": "FF8000",
        },
    ]
    overtakes = [
        {"overtaking_driver_number": 3, "overtaken_driver_number": 4},
        {"overtaking_driver_number": 3, "overtaken_driver_number": 4},
        {"overtaking_driver_number": 4, "overtaken_driver_number": 3},
    ]
    ov = build_overtakes_racecraft(
        overtakes, drivers_meta, "Abu Dhabi Grand Prix", 2026, 23
    )
    assert ov["total_overtakes"] == 3
    assert ov["drivers"][0]["driver"] == "VER"
    assert ov["drivers"][0]["net_overtakes"] == 1
    assert ov["top_duels"][0] == {"attacker": "VER", "defender": "NOR", "passes": 2}

    laps = [
        {
            "driver_number": 3,
            "lap_number": 1,
            "date_start": "2026-12-06T13:03:00+00:00",
        },
        {
            "driver_number": 3,
            "lap_number": 2,
            "date_start": "2026-12-06T13:04:30+00:00",
        },
    ]
    radio_rows = [
        {
            "driver_number": 3,
            "date": "2026-12-06T13:04:45+00:00",
            "recording_url": (
                "https://livetiming.formula1.com/static/2026/TeamRadio/VER.mp3"
            ),
        },
        {
            "driver_number": 3,
            "date": "2026-12-06T13:05:00+00:00",
            "recording_url": "https://evil.example.com/inject.mp3",
        },
    ]
    tr = build_team_radio(
        radio_rows, drivers_meta, laps, "Abu Dhabi Grand Prix", 2026, 23
    )
    assert tr["clip_count"] == 1
    assert tr["clips"][0]["driver"] == "VER"
    assert tr["clips"][0]["lap"] == 2


def test_openf1_telemetry_fallback_builds_samples() -> None:
    """build_telemetry_and_track falls back to OpenF1 car_data + location."""
    from f1_predictions.ingestion.telemetry_track import build_telemetry_and_track

    laps = [
        {
            "driver_number": 3,
            "lap_number": 42,
            "lap_duration": 86.5,
            "date_start": "2026-12-06T14:10:00+00:00",
            "is_pit_out_lap": False,
        }
    ]
    car_rows = [
        {
            "date": f"2026-12-06T14:10:{i:02d}+00:00",
            "speed": 200 + i * 10,
            "throttle": 100,
            "brake": 0,
            "n_gear": 7,
            "drs": None,
        }
        for i in range(10)
    ]
    loc_rows = [
        {
            "date": f"2026-12-06T14:10:{i:02d}+00:00",
            "x": float(i * 100),
            "y": float(i * 50),
        }
        for i in range(10)
    ]
    drivers_meta = [
        {
            "driver_number": 3,
            "name_acronym": "VER",
            "team_name": "Red Bull Racing",
            "team_colour": "3671C6",
        }
    ]

    with (
        patch(
            "f1_predictions.ingestion.telemetry_track.fetch_tum_track_geometry",
            return_value=None,
        ),
        patch(
            "f1_predictions.ingestion.openf1_client.fetch_laps",
            return_value=laps,
        ),
        patch(
            "f1_predictions.ingestion.openf1_client.fetch_car_data",
            return_value=car_rows,
        ),
        patch(
            "f1_predictions.ingestion.openf1_client.fetch_location",
            return_value=loc_rows,
        ),
    ):
        artifact = build_telemetry_and_track(
            session=None,
            event_name="Abu Dhabi Grand Prix",
            year=2026,
            round_number=23,
            is_post_race=True,
            openf1_session_key=11436,
            openf1_drivers_meta=drivers_meta,
        )

    assert artifact is not None
    assert artifact["track_source"] == "openf1_location"
    assert len(artifact["drivers"]) == 1
    assert artifact["drivers"][0]["driver"] == "VER"
    assert len(artifact["drivers"][0]["samples"]) > 0
