"""Tests for the Circuit DNA export into the dashboard bundle.

The export runs inside a Spark Python task in production. These tests inject a
fake ``pyspark.sql`` module so the file layout and the skip paths are covered
without a cluster.
"""

from __future__ import annotations

import json
import sys
import types
from pathlib import Path
from typing import Any

import pytest

import databricks_entrypoint as entry


class _FakeCatalog:
    """Minimal catalog double with a configurable table-exists answer."""

    def __init__(self, *, exists: bool) -> None:
        self._exists = exists

    def tableExists(self, name: str) -> bool:  # noqa: N802
        """Return the configured answer."""
        return self._exists


class _FakeFrame:
    """Minimal DataFrame double exposing ``toJSON().collect()``."""

    def __init__(self, rows: list[str]) -> None:
        self._rows = rows

    def toJSON(self) -> _FakeFrame:  # noqa: N802
        """Return self so the chain mirrors the Spark API."""
        return self

    def collect(self) -> list[str]:
        """Return the configured JSON rows."""
        return self._rows


class _FakeSpark:
    """Minimal SparkSession double."""

    def __init__(self, *, exists: bool, rows: list[str]) -> None:
        self.catalog = _FakeCatalog(exists=exists)
        self._rows = rows

    def table(self, name: str) -> _FakeFrame:
        """Return a frame with the configured rows."""
        return _FakeFrame(self._rows)


def _install_fake_spark(monkeypatch: pytest.MonkeyPatch, spark: _FakeSpark) -> None:
    """Install a fake ``pyspark.sql`` module for the duration of a test."""
    session = type(
        "SparkSession",
        (),
        {
            "getActiveSession": staticmethod(lambda: spark),
            "builder": types.SimpleNamespace(getOrCreate=lambda: spark),
        },
    )
    module = types.ModuleType("pyspark.sql")
    module.SparkSession = session  # type: ignore[attr-defined]
    package = types.ModuleType("pyspark")
    package.sql = module  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pyspark", package)
    monkeypatch.setitem(sys.modules, "pyspark.sql", module)


def test_export_writes_valid_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two rows become a valid JSON array at the season root."""
    rows = [
        '{"round":1,"event_name":"Australian Grand Prix"}',
        '{"round":2,"event_name":"Chinese Grand Prix"}',
    ]
    _install_fake_spark(monkeypatch, _FakeSpark(exists=True, rows=rows))

    target = entry._export_circuit_dna(tmp_path / "2026")

    assert target == tmp_path / "2026" / "circuit_dna_2026.json"
    payload: list[dict[str, Any]] = json.loads(target.read_text(encoding="utf-8"))
    assert [row["round"] for row in payload] == [1, 2]


def test_export_skips_when_table_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A missing table returns None and writes nothing."""
    _install_fake_spark(monkeypatch, _FakeSpark(exists=False, rows=[]))

    assert entry._export_circuit_dna(tmp_path / "2026") is None
    assert not (tmp_path / "2026" / "circuit_dna_2026.json").exists()


def test_export_skips_when_table_is_empty(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An empty table returns None and writes nothing."""
    _install_fake_spark(monkeypatch, _FakeSpark(exists=True, rows=[]))

    assert entry._export_circuit_dna(tmp_path / "2026") is None
    assert not (tmp_path / "2026" / "circuit_dna_2026.json").exists()


def test_export_skips_without_pyspark(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A local run without pyspark is a no-op, never an exception."""
    monkeypatch.setitem(sys.modules, "pyspark", None)
    monkeypatch.setitem(sys.modules, "pyspark.sql", None)

    assert entry._export_circuit_dna(tmp_path / "2026") is None
