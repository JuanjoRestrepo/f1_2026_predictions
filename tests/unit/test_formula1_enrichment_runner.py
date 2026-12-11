"""Unit tests for workspace host isolation in databricks/formula1_enrichment/run.py."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
_RUNNER_PATH = REPO_ROOT / "databricks" / "formula1_enrichment" / "run.py"
_SPEC = importlib.util.spec_from_file_location("formula1_enrichment_run", _RUNNER_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_RUNNER = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_RUNNER)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw_host", "expected"),
    [
        (
            "https://dbc-10b40c30-2dab.cloud.databricks.com",
            "https://dbc-10b40c30-2dab.cloud.databricks.com",
        ),
        (
            "HTTPS://DBC-10B40C30-2DAB.CLOUD.DATABRICKS.COM/",
            "https://dbc-10b40c30-2dab.cloud.databricks.com",
        ),
        (
            "dbc-10b40c30-2dab.cloud.databricks.com",
            "https://dbc-10b40c30-2dab.cloud.databricks.com",
        ),
        ("  ", ""),
        (None, ""),
    ],
)
def test_normalize_host(raw_host: str | None, expected: str) -> None:
    assert _RUNNER._normalize_host(raw_host) == expected


@pytest.mark.unit
def test_assert_expected_workspace_host_accepts_matching_host() -> None:
    _RUNNER._assert_expected_workspace_host(
        "https://dbc-10b40c30-2dab.cloud.databricks.com/",
        _RUNNER.DEFAULT_EXPECTED_HOST,
    )


@pytest.mark.unit
def test_assert_expected_workspace_host_rejects_unrelated_workspace() -> None:
    with pytest.raises(RuntimeError, match="Refusing to run against unexpected"):
        _RUNNER._assert_expected_workspace_host(
            "https://adb-0000000000000000.11.azuredatabricks.net",
            _RUNNER.DEFAULT_EXPECTED_HOST,
        )


@pytest.mark.unit
def test_assert_expected_workspace_host_rejects_missing_host() -> None:
    with pytest.raises(RuntimeError, match="resolved no workspace host"):
        _RUNNER._assert_expected_workspace_host(None, _RUNNER.DEFAULT_EXPECTED_HOST)


@pytest.mark.unit
def test_build_client_passes_profile_and_validates_host(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_client = SimpleNamespace(
        config=SimpleNamespace(host="https://dbc-10b40c30-2dab.cloud.databricks.com")
    )
    mock_cls = MagicMock(return_value=fake_client)
    monkeypatch.setattr(_RUNNER, "WorkspaceClient", mock_cls)

    client = _RUNNER._build_client(
        profile="f1_personal",
        expected_host=_RUNNER.DEFAULT_EXPECTED_HOST,
    )

    mock_cls.assert_called_once_with(profile="f1_personal")
    assert client is fake_client


@pytest.mark.unit
def test_build_client_aborts_when_profile_resolves_wrong_host(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_client = SimpleNamespace(
        config=SimpleNamespace(
            host="https://adb-0000000000000000.11.azuredatabricks.net"
        )
    )
    monkeypatch.setattr(_RUNNER, "WorkspaceClient", MagicMock(return_value=fake_client))

    with pytest.raises(RuntimeError, match="Refusing to run against unexpected"):
        _RUNNER._build_client(
            profile=None,
            expected_host=_RUNNER.DEFAULT_EXPECTED_HOST,
        )


@pytest.mark.unit
def test_repository_bundle_pins_personal_workspace_host() -> None:
    bundle = yaml.safe_load((REPO_ROOT / "databricks.yml").read_text(encoding="utf-8"))
    workspace = bundle.get("workspace", {})

    assert workspace.get("host") == "https://dbc-10b40c30-2dab.cloud.databricks.com"
    assert "profile" not in workspace
    for target_cfg in (bundle.get("targets") or {}).values():
        target_ws = (target_cfg or {}).get("workspace") or {}
        assert "profile" not in target_ws


@pytest.mark.unit
def test_enrichment_targets_isolated_main_f1_history_schema() -> None:
    """All enrichment outputs live in main.f1_history to prevent course collisions."""
    assert len(_RUNNER.STEPS) == 15
    for filename, table in _RUNNER.STEPS:
        assert table.startswith("main.f1_history."), table
        sql_path = _RUNNER.SQL_DIR / filename
        assert sql_path.exists(), filename
        sql = sql_path.read_text(encoding="utf-8")
        assert "CREATE OR REPLACE TABLE formula1." not in sql, filename
        assert f"CREATE OR REPLACE TABLE {table}" in sql, filename


@pytest.mark.unit
def test_dq_assertion_raises_on_null_or_duplicate_pk() -> None:
    fake_client = MagicMock()
    fake_client.statement_execution.execute_statement.return_value = SimpleNamespace(
        status=SimpleNamespace(state=_RUNNER.StatementState.SUCCEEDED, error=None),
        result=SimpleNamespace(data_array=[["1", "0"]]),
        statement_id="stmt-1",
    )
    with pytest.raises(RuntimeError, match="DQ assertion failed"):
        _RUNNER._assert_table_quality(
            fake_client,
            "wh-1",
            "main.f1_history.gold_dim_drivers",
            ("driver_id",),
        )


@pytest.mark.unit
def test_dq_assertion_passes_when_zero_nulls_and_duplicates() -> None:
    fake_client = MagicMock()
    fake_client.statement_execution.execute_statement.return_value = SimpleNamespace(
        status=SimpleNamespace(state=_RUNNER.StatementState.SUCCEEDED, error=None),
        result=SimpleNamespace(data_array=[["0", "0"]]),
        statement_id="stmt-2",
    )
    _RUNNER._assert_table_quality(
        fake_client,
        "wh-1",
        "main.f1_history.gold_dim_drivers",
        ("driver_id",),
    )
