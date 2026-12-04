"""Tests for Gemini AI fallback behavior in the master pipeline."""

from pathlib import Path

import pytest

from f1_predictions.utils.config import Settings
from scripts.master_pipeline import (
    _is_placeholder_insight,
    _preservable_insight,
    call_ai_with_retry,
    setup_gemini,
)


class _FakeResponse:
    """Minimal Gemini response object for AI caller tests."""

    def __init__(self, text: str) -> None:
        self.text = text


class _FakeModels:
    """Fake Gemini models namespace that returns or raises configured outcomes."""

    def __init__(self, outcomes: dict[str, list[object]]) -> None:
        self.outcomes = outcomes
        self.calls: list[str] = []

    def generate_content(self, model: str, contents: str) -> _FakeResponse:
        self.calls.append(model)
        outcome = self.outcomes[model].pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return _FakeResponse(str(outcome))


class _FakeClient:
    """Fake Gemini client exposing the same .models shape as google-genai."""

    def __init__(self, outcomes: dict[str, list[object]]) -> None:
        self.models = _FakeModels(outcomes)


def test_call_ai_with_retry_primary_success() -> None:
    """The primary Gemini model is used when it succeeds."""
    client = _FakeClient({"gemini-3.1-pro-preview": ["primary report"]})

    result = call_ai_with_retry(
        "prompt",
        client,  # type: ignore[arg-type]
        ["gemini-3.1-pro-preview", "gemini-3.5-flash"],
        retries=0,
        delay=0,
    )

    assert result == "primary report"
    assert client.models.calls == ["gemini-3.1-pro-preview"]


def test_call_ai_with_retry_fallback_success() -> None:
    """The fallback Gemini model is used after primary failure."""
    client = _FakeClient(
        {
            "gemini-3.1-pro-preview": [RuntimeError("quota exhausted")],
            "gemini-3.5-flash": ["fallback report"],
        }
    )

    result = call_ai_with_retry(
        "prompt",
        client,  # type: ignore[arg-type]
        ["gemini-3.1-pro-preview", "gemini-3.5-flash"],
        retries=0,
        delay=0,
    )

    assert result == "fallback report"
    assert client.models.calls == ["gemini-3.1-pro-preview", "gemini-3.5-flash"]


def test_call_ai_with_retry_returns_none_when_all_models_fail() -> None:
    """The caller returns None so the pipeline can use local fallback copy."""
    client = _FakeClient(
        {
            "gemini-3.1-pro-preview": [RuntimeError("quota exhausted")],
            "gemini-3.5-flash": [RuntimeError("service unavailable")],
        }
    )

    result = call_ai_with_retry(
        "prompt",
        client,  # type: ignore[arg-type]
        ["gemini-3.1-pro-preview", "gemini-3.5-flash"],
        retries=0,
        delay=0,
    )

    assert result is None
    assert client.models.calls == ["gemini-3.1-pro-preview", "gemini-3.5-flash"]


def test_call_ai_with_retry_does_not_retry_missing_model() -> None:
    """A 404/NOT_FOUND model must fail fast and move to the fallback."""
    client = _FakeClient(
        {
            "gemini-3.1-pro-preview": [
                RuntimeError(
                    "404 NOT_FOUND. models/gemini-3.1-pro-preview is not found"
                )
            ],
            "gemini-3.5-flash": ["fallback report"],
        }
    )

    result = call_ai_with_retry(
        "prompt",
        client,  # type: ignore[arg-type]
        ["gemini-3.1-pro-preview", "gemini-3.5-flash"],
        retries=3,
        delay=0,
    )

    assert result == "fallback report"
    assert client.models.calls == ["gemini-3.1-pro-preview", "gemini-3.5-flash"]


def test_is_placeholder_insight_detects_fallback_copy() -> None:
    """The documented fallback string is classified as a placeholder."""
    assert _is_placeholder_insight(
        "Strategic Intelligence Report: Telemetry analysis of stint-loading and "
        "compound degradation for the British Grand Prix is currently being "
        "synchronized with AI predictive models. Full strategic narrative will be "
        "available shortly."
    )
    assert _is_placeholder_insight("")
    assert _is_placeholder_insight(None)
    assert _is_placeholder_insight("too short")


def test_is_placeholder_insight_accepts_real_copy() -> None:
    """A real Gemini insight is not treated as fallback copy."""
    real = (
        "Leveraging a 22.5-second pit loss and an 80% overtake difficulty, "
        "Verstappen and Norris executed a superior Soft-Medium one-stop strategy "
        "to retain track position while managing high mechanical tyre wear."
    )

    assert not _is_placeholder_insight(real)


def test_preservable_insight_keeps_real_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A rebuild must reuse a real insight instead of overwriting it."""
    import json

    import scripts.master_pipeline as pipeline

    summaries = tmp_path / "2026" / "summaries"
    summaries.mkdir(parents=True)
    real = (
        "Driven by severe thermal degradation, the one-stop Medium-Hard strategy "
        "proved optimal by limiting total race time loss to a single pit delta."
    )
    (summaries / "tyre_intelligence_round_20.json").write_text(
        json.dumps({"proven_strategy_insight": real}), encoding="utf-8"
    )
    monkeypatch.setattr(pipeline, "REPORTS_BASE", tmp_path)

    assert _preservable_insight("tyre_intelligence_round_20.json", 2026, "X") == real


def test_preservable_insight_ignores_placeholder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A placeholder must never be treated as a reusable insight."""
    import json

    import scripts.master_pipeline as pipeline

    summaries = tmp_path / "2026" / "summaries"
    summaries.mkdir(parents=True)
    (summaries / "tyre_intelligence_round_20.json").write_text(
        json.dumps(
            {
                "proven_strategy_insight": (
                    "Strategic Intelligence Report: Telemetry analysis of "
                    "stint-loading and compound degradation for the São Paulo "
                    "Grand Prix is currently being synchronized with AI "
                    "predictive models. Full strategic narrative will be "
                    "available shortly."
                )
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(pipeline, "REPORTS_BASE", tmp_path)

    assert _preservable_insight("tyre_intelligence_round_20.json", 2026, "X") is None


def test_setup_gemini_pins_v1beta(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The client must use v1beta so preview models do not 404 on v1."""
    from google import genai

    captured: dict[str, object] = {}

    def _fake_client(**kwargs: object) -> object:
        captured.update(kwargs)
        return object()

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("F1_GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(genai, "Client", _fake_client)
    settings = Settings()

    client = setup_gemini(settings)

    assert client is not None
    http_options = captured["http_options"]
    assert getattr(http_options, "api_version", None) == "v1beta"


def test_setup_gemini_skips_missing_api_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Missing Gemini API key disables AI without crashing the pipeline."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("F1_GEMINI_API_KEY", raising=False)

    settings = Settings()

    assert setup_gemini(settings) is None
