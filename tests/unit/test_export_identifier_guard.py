"""The JSON export helper must never interpolate an unvalidated table name.

``_export_table_as_json`` builds a SQL statement around the table identifier
because serverless Spark Connect does not implement ``DataFrame.toJSON()``.
The identifier is validated against a strict Unity Catalog pattern first, so a
typo or a caller passing arbitrary text fails before any SQL is executed.
"""

from __future__ import annotations

import pathlib

import pytest

import databricks_entrypoint as entry

_SAFE_NAMES = [
    "table",
    "schema.table",
    "catalog.schema.table",
    "_private.table_v2",
]


@pytest.mark.parametrize("table_name", _SAFE_NAMES)
def test_accepts_plain_unity_catalog_identifiers(table_name: str) -> None:
    """Plain identifiers up to three parts are accepted."""
    assert entry._UC_IDENTIFIER_RE.fullmatch(table_name) is not None


@pytest.mark.parametrize(
    "table_name",
    [
        "main.f1_history.gold; DROP TABLE x",
        "main.f1_history.gold`",
        "main..gold",
        "main.f1-history.gold",
        "main.f1_history.gold extra",
        "",
    ],
)
def test_rejects_unsafe_identifiers(table_name: str) -> None:
    """Anything that is not a plain dotted identifier is rejected."""
    assert entry._UC_IDENTIFIER_RE.fullmatch(table_name) is None


def test_export_fails_before_touching_spark_for_unsafe_name(
    tmp_path: pathlib.Path,
) -> None:
    """An unsafe name raises before ``spark.catalog`` or ``spark.sql`` is used."""

    class _ExplodingSpark:
        @property
        def catalog(self) -> object:  # pragma: no cover - must not be reached
            raise AssertionError("catalog accessed for an unsafe identifier")

        def sql(self, _query: str) -> object:  # pragma: no cover - unreachable
            raise AssertionError("SQL executed for an unsafe identifier")

    with pytest.raises(ValueError, match="unsafe table identifier"):
        entry._export_table_as_json(
            _ExplodingSpark(), "main.f1_history.gold; DROP TABLE x", tmp_path / "o.json"
        )
