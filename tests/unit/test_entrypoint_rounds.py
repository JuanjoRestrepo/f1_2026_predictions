"""Unit tests for the multi-round report dispatch in the Databricks entrypoint."""

from __future__ import annotations

import databricks_entrypoint as entry


def test_parse_rounds_reads_comma_separated_ints() -> None:
    """A job parameter such as ``"1, 2,21"`` becomes three rounds."""
    assert entry._parse_rounds("1, 2,21") == [1, 2, 21]


def test_run_report_iterates_every_requested_round(
    monkeypatch,
) -> None:
    """``--rounds`` rebuilds each round in order and accumulates in the Volume."""
    calls: list[dict[str, object]] = []

    monkeypatch.setattr(entry, "_load_secrets_from_databricks", lambda *a, **k: None)

    def fake_generate(**kwargs: object) -> dict[str, object]:
        calls.append(kwargs)
        return {"generated": True}

    monkeypatch.setattr(
        "f1_predictions.databricks.report_bundle.generate_report_bundle",
        fake_generate,
    )

    entry.run_report(
        season=2026,
        rounds=[17, 18, 21],
        force=True,
        preserve_narratives=True,
    )

    assert [call["round_number"] for call in calls] == [17, 18, 21]
    assert all(call["force"] is True for call in calls)
    assert all(call["preserve_narratives"] is True for call in calls)


def test_run_report_threads_skip_ai(monkeypatch) -> None:
    """A determinism-only rebuild disables Gemini for every requested round."""
    calls: list[dict[str, object]] = []

    monkeypatch.setattr(entry, "_load_secrets_from_databricks", lambda *a, **k: None)
    monkeypatch.setattr(
        "f1_predictions.databricks.report_bundle.generate_report_bundle",
        lambda **kwargs: calls.append(kwargs) or {"generated": True},
    )

    entry.run_report(season=2026, rounds=[1, 2], skip_ai=True)

    assert all(call["skip_ai"] is True for call in calls)


def test_run_report_falls_back_to_a_single_round(monkeypatch) -> None:
    """Without ``--rounds`` the legacy single-round behaviour is unchanged."""
    calls: list[dict[str, object]] = []

    monkeypatch.setattr(entry, "_load_secrets_from_databricks", lambda *a, **k: None)
    monkeypatch.setattr(
        "f1_predictions.databricks.report_bundle.generate_report_bundle",
        lambda **kwargs: calls.append(kwargs) or {"generated": True},
    )

    entry.run_report(season=2026, round_number=19)

    assert [call["round_number"] for call in calls] == [19]
    assert calls[0]["preserve_narratives"] is False
