"""Unit tests for FastF1 telemetry & TUM Racetrack DB client."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pandas as pd

from f1_predictions.ingestion.telemetry_track import (
    build_telemetry_and_track,
    parse_tum_track_csv,
    resolve_tum_track_name,
)


def test_resolve_tum_track_name_matches_known_circuits() -> None:
    """Known Grand Prix names should map to TUM Racetrack DB filenames."""
    assert resolve_tum_track_name("Italian Grand Prix") == "Monza"
    assert resolve_tum_track_name("Monaco Grand Prix") == "MonteCarlo"
    assert resolve_tum_track_name("Unknown Street Circuit") is None


def test_parse_tum_track_csv_computes_length_and_normalizes() -> None:
    """Valid TUM CSV rows should normalize to [0.05, 0.95] and compute length."""
    rows = ["# x_m, y_m, w_tr_right_m, w_tr_left_m"]
    for i in range(20):
        rows.append(f"{i * 10.0}, {(i % 5) * 5.0}, 6.5, 6.5")
    csv_text = "\n".join(rows)

    parsed = parse_tum_track_csv(csv_text)
    assert parsed is not None
    assert parsed["track_length_m"] > 0.0
    assert len(parsed["track_points"]) == 20
    for pt in parsed["track_points"]:
        assert 0.0 <= pt["x"] <= 1.0
        assert 0.0 <= pt["y"] <= 1.0


def test_build_telemetry_and_track_prerace_with_tum_only() -> None:
    """Pre-race should emit circuit geometry with empty drivers list."""
    tum_payload = {
        "track_name": "Monza",
        "track_length_m": 5793.0,
        "track_points": [{"x": 0.1, "y": 0.2, "w_left": 6.0, "w_right": 6.0}],
    }
    with patch(
        "f1_predictions.ingestion.telemetry_track.fetch_tum_track_geometry",
        return_value=tum_payload,
    ):
        result = build_telemetry_and_track(
            session=None,
            event_name="Italian Grand Prix",
            year=2026,
            round_number=16,
            is_post_race=False,
        )

    assert result is not None
    assert result["track_source"] == "tum_racetrack_db"
    assert result["track_name"] == "Monza"
    assert result["drivers"] == []


def test_build_telemetry_and_track_loads_telemetry_on_demand() -> None:
    """Post-race must request telemetry when the session was loaded without it."""
    from fastf1.exceptions import DataNotLoadedError

    class _UnloadedSession:
        def __init__(self) -> None:
            self.results = pd.DataFrame(
                [{"Abbreviation": "VER", "TeamName": "Red Bull Racing"}]
            )
            self.laps = MagicMock()
            self.load_calls: list[dict[str, bool]] = []
            self._loaded = False

        @property
        def car_data(self) -> dict[str, object]:
            if not self._loaded:
                raise DataNotLoadedError("telemetry not loaded")
            return {"1": object()}

        def load(self, **kwargs: bool) -> None:
            self.load_calls.append(kwargs)
            self._loaded = True

    tum_payload = {
        "track_name": "Monza",
        "track_length_m": 5793.0,
        "track_points": [{"x": 0.1, "y": 0.2, "w_left": 6.0, "w_right": 6.0}],
    }
    session = _UnloadedSession()

    with patch(
        "f1_predictions.ingestion.telemetry_track.fetch_tum_track_geometry",
        return_value=tum_payload,
    ):
        build_telemetry_and_track(
            session=session,  # type: ignore[arg-type]
            event_name="Italian Grand Prix",
            year=2026,
            round_number=16,
            is_post_race=True,
        )

    assert session.load_calls == [
        {"laps": True, "telemetry": True, "weather": False, "messages": False}
    ]


def test_build_telemetry_and_track_postrace_fastf1_fallback() -> None:
    """Post-race should extract resampled telemetry and fallback GPS track map."""
    tel_df = pd.DataFrame(
        {
            "Distance": [0.0, 500.0, 1000.0, 1500.0, 2000.0, 2500.0],
            "Speed": [250.0, 310.0, 120.0, 200.0, 325.0, 280.0],
            "Throttle": [100.0, 100.0, 0.0, 80.0, 100.0, 100.0],
            "Brake": [0.0, 0.0, 1.0, 0.0, 0.0, 0.0],
            "nGear": [6, 8, 3, 5, 8, 7],
            "X": [0.0, 100.0, 200.0, 200.0, 100.0, 0.0],
            "Y": [0.0, 0.0, 50.0, 150.0, 150.0, 50.0],
        }
    )

    fastest_lap = MagicMock()
    fastest_lap.empty = False
    fastest_lap.get.side_effect = lambda k, default=None: {
        "LapNumber": 42,
        "LapTime": pd.Timedelta(seconds=81.234),
    }.get(k, default)
    fastest_lap.get_telemetry.return_value.add_distance.return_value = tel_df

    drv_laps = MagicMock()
    drv_laps.empty = False
    drv_laps.pick_fastest.return_value = fastest_lap

    session = MagicMock()
    session.results = pd.DataFrame(
        [{"Abbreviation": "VER", "TeamName": "Red Bull Racing"}]
    )
    session.laps.pick_drivers.return_value = drv_laps

    with patch(
        "f1_predictions.ingestion.telemetry_track.fetch_tum_track_geometry",
        return_value=None,
    ):
        result = build_telemetry_and_track(
            session=session,
            event_name="Qatar Grand Prix",
            year=2026,
            round_number=22,
            is_post_race=True,
        )

    assert result is not None
    assert result["track_source"] == "fastf1_pos_data"
    assert len(result["track_points"]) > 0
    assert len(result["drivers"]) == 1
    drv = result["drivers"][0]
    assert drv["driver"] == "VER"
    assert drv["max_speed_kmh"] == 325.0
    assert len(drv["samples"]) == 120
