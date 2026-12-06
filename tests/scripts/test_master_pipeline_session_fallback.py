"""Tests for the event-name session fallback in the master pipeline.

The curated 2026 calendar can drift from the upstream FastF1 schedule. When a
round lookup finds no laps but the event name does, the pipeline must treat the
race as post-race instead of silently degrading to placeholder insights and
geometry-only telemetry.
"""

from __future__ import annotations

from typing import Any

import pytest

from scripts import master_pipeline


class _Laps:
    """Minimal FastF1 laps frame exposing the ``empty`` flag."""

    def __init__(self, count: int) -> None:
        self.empty = count == 0


class _Session:
    """Minimal FastF1 session with load tracking and optional failure."""

    def __init__(self, *, laps: int = 0, error: Exception | None = None) -> None:
        self.laps = _Laps(laps)
        self._error = error
        self.load_calls: list[dict[str, Any]] = []

    def load(self, **kwargs: Any) -> None:
        self.load_calls.append(kwargs)
        if self._error is not None:
            raise self._error


class _FakeFastF1:
    """FastF1 double that resolves numeric and string session keys."""

    def __init__(
        self, *, by_round: _Session, by_name: _Session | Exception
    ) -> None:
        self.by_round = by_round
        self.by_name = by_name
        self.calls: list[tuple[int, int | str, str]] = []

    def get_session(self, year: int, key: int | str, code: str) -> _Session:
        self.calls.append((year, key, code))
        if isinstance(key, str):
            if isinstance(self.by_name, Exception):
                raise self.by_name
            return self.by_name
        return self.by_round


def test_fallback_switches_to_completed_event_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A completed event-name session replaces the empty round session."""
    round_session = _Session(laps=0)
    event_session = _Session(laps=12)
    fake = _FakeFastF1(by_round=round_session, by_name=event_session)
    monkeypatch.setattr(master_pipeline, "fastf1", fake)

    session, is_post_race = master_pipeline._load_by_event_name_fallback(
        2026, "Bahrain Grand Prix", round_session
    )

    assert session is event_session
    assert is_post_race is True
    assert fake.calls == [(2026, "Bahrain Grand Prix", "R")]


def test_fallback_keeps_round_session_when_event_has_no_laps(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A genuinely upcoming race stays on the pre-race path."""
    round_session = _Session(laps=0)
    event_session = _Session(laps=0)
    fake = _FakeFastF1(by_round=round_session, by_name=event_session)
    monkeypatch.setattr(master_pipeline, "fastf1", fake)

    session, is_post_race = master_pipeline._load_by_event_name_fallback(
        2026, "Abu Dhabi Grand Prix", round_session
    )

    assert session is round_session
    assert is_post_race is False


def test_fallback_keeps_round_session_when_event_lookup_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A failed event-name lookup never raises out of the pipeline."""
    round_session = _Session(laps=0)
    fake = _FakeFastF1(
        by_round=round_session, by_name=RuntimeError("session unavailable")
    )
    monkeypatch.setattr(master_pipeline, "fastf1", fake)

    session, is_post_race = master_pipeline._load_by_event_name_fallback(
        2026, "Mexico City Grand Prix", round_session
    )

    assert session is round_session
    assert is_post_race is False


def test_fallback_without_event_name_does_not_query(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An empty event name short-circuits without touching FastF1."""
    round_session = _Session(laps=0)
    fake = _FakeFastF1(by_round=round_session, by_name=round_session)
    monkeypatch.setattr(master_pipeline, "fastf1", fake)

    session, is_post_race = master_pipeline._load_by_event_name_fallback(
        2026, "", round_session
    )

    assert session is round_session
    assert is_post_race is False
    assert fake.calls == []
