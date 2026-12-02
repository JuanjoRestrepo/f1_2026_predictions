"""Unit tests for the notify task's report-tree resolution.

Notify used to read the committed ``reports/`` tree unconditionally. A round
whose artifacts were produced in the cloud but not yet committed (Qatar R22)
was therefore invisible, and the briefing silently reported an older race.
``_resolve_reports_root`` prefers the published Volume bundle, exactly like the
export task already does.
"""

from __future__ import annotations

from pathlib import Path

import databricks_entrypoint as entry
from f1_predictions.databricks import report_bundle


def test_prefers_the_published_bundle(monkeypatch, tmp_path: Path) -> None:
    """An existing bundle season directory wins over the committed tree."""
    bundle_root = tmp_path / "dashboard_bundle"
    (bundle_root / "2026").mkdir(parents=True)
    monkeypatch.setattr(report_bundle, "volume_bundle_root", lambda *_: bundle_root)

    assert entry._resolve_reports_root("main", "f1_2026_prod", 2026) == bundle_root


def test_falls_back_when_the_season_is_not_in_the_bundle(
    monkeypatch, tmp_path: Path
) -> None:
    """A bundle without the requested season must not hide local reports."""
    bundle_root = tmp_path / "dashboard_bundle"
    bundle_root.mkdir()
    monkeypatch.setattr(report_bundle, "volume_bundle_root", lambda *_: bundle_root)

    assert entry._resolve_reports_root("main", "f1_2026_prod", 2026) == (
        entry.PROJECT_ROOT / "reports"
    )


def test_falls_back_when_the_volume_is_unavailable(monkeypatch, tmp_path: Path) -> None:
    """Outside Databricks the Volume import or stat may fail; stay local."""

    def explode(*_: object) -> Path:
        raise OSError("no such volume")

    monkeypatch.setattr(report_bundle, "volume_bundle_root", explode)

    assert entry._resolve_reports_root("main", "f1_2026_prod", 2026) == (
        entry.PROJECT_ROOT / "reports"
    )
