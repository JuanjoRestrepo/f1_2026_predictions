"""Build the curated ``formula1`` snapshot and Circuit DNA on Databricks.

The SQL files in this directory are the source of truth; this runner only
executes them in order and verifies that every target table has rows. It is
idempotent: each file uses ``CREATE OR REPLACE TABLE``.

Usage::

    python databricks/formula1_enrichment/run.py
    python databricks/formula1_enrichment/run.py --profile f1_personal
    python databricks/formula1_enrichment/run.py --dry-run
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementState
from dotenv import load_dotenv

SQL_DIR = Path(__file__).resolve().parent
WAREHOUSE_NAME = "Serverless Starter Warehouse"
DEFAULT_EXPECTED_HOST = "https://dbc-10b40c30-2dab.cloud.databricks.com"

# Ordered list of (sql_file, table) pairs. Order matters: gold depends on silver.
STEPS: tuple[tuple[str, str], ...] = (
    ("01_silver_circuits.sql", "formula1.silver.circuits"),
    ("02_silver_drivers.sql", "formula1.silver.drivers"),
    ("03_silver_constructors.sql", "formula1.silver.constructors"),
    ("04_silver_races.sql", "formula1.silver.races"),
    ("05_silver_results.sql", "formula1.silver.results"),
    ("06_silver_sprints.sql", "formula1.silver.sprints"),
    ("10_gold_circuit_dna.sql", "formula1.gold.circuit_dna"),
    ("11_gold_circuit_dna_2026.sql", "formula1.gold.circuit_dna_2026"),
)


def _normalize_host(raw_host: str | None) -> str:
    """Normalize a Databricks workspace URL for safe host comparison.

    Args:
        raw_host: Workspace URL or hostname string.

    Returns:
        Lowercased ``scheme://netloc`` string without trailing slashes, or
        an empty string if ``raw_host`` is blank.
    """
    if not raw_host or not raw_host.strip():
        return ""
    cleaned = raw_host.strip().rstrip("/")
    parsed = urlparse(cleaned if "://" in cleaned else f"https://{cleaned}")
    if not parsed.netloc:
        return ""
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"


def _assert_expected_workspace_host(
    actual_host: str | None,
    expected_host: str,
) -> None:
    """Verify the resolved Databricks workspace matches the expected project host.

    Prevents local runs from accidentally executing SQL against an unrelated
    default profile in ``~/.databrickscfg``.

    Args:
        actual_host: Host resolved by ``WorkspaceClient.config.host``.
        expected_host: Required project workspace URL.

    Raises:
        RuntimeError: If ``actual_host`` is empty or differs from ``expected_host``.
    """
    normalized_actual = _normalize_host(actual_host)
    normalized_expected = _normalize_host(expected_host)
    if not normalized_expected:
        raise RuntimeError("Expected Databricks workspace host must be non-empty.")
    if not normalized_actual:
        raise RuntimeError(
            "Databricks SDK resolved no workspace host. Configure "
            "DATABRICKS_CONFIG_PROFILE=f1_personal or pass --profile."
        )
    if normalized_actual != normalized_expected:
        raise RuntimeError(
            f"Refusing to run against unexpected Databricks workspace "
            f"{normalized_actual!r}; expected {normalized_expected!r}. "
            "Pass --profile f1_personal or set DATABRICKS_CONFIG_PROFILE=f1_personal."
        )


def _build_client(
    profile: str | None,
    expected_host: str,
) -> WorkspaceClient:
    """Instantiate a WorkspaceClient and enforce workspace host isolation.

    Args:
        profile: Optional Databricks CLI profile name from ``~/.databrickscfg``.
        expected_host: Expected Databricks workspace URL for this project.

    Returns:
        Validated ``WorkspaceClient`` pointing at ``expected_host``.

    Raises:
        RuntimeError: If the resolved workspace host does not match ``expected_host``.
    """
    client = WorkspaceClient(profile=profile) if profile else WorkspaceClient()
    _assert_expected_workspace_host(client.config.host, expected_host)
    return client


def _warehouse_id(client: WorkspaceClient) -> str:
    """Return the id of the configured serverless warehouse."""
    for warehouse in client.warehouses.list():
        if warehouse.name == WAREHOUSE_NAME and warehouse.id:
            return warehouse.id
    raise SystemExit(f"Warehouse {WAREHOUSE_NAME!r} not found")


def _ensure_running(client: WorkspaceClient, warehouse_id: str) -> None:
    """Start the warehouse if it is stopped and wait until it is available."""
    state = client.warehouses.get(warehouse_id).state
    if state and state.value in {"RUNNING", "STARTING"}:
        return
    print(f"Starting warehouse {warehouse_id} ...")
    client.warehouses.start(warehouse_id).result()


def _execute(
    client: WorkspaceClient, warehouse_id: str, statement: str, timeout_s: int = 300
) -> None:
    """Execute one SQL statement and wait for it to finish."""
    response = client.statement_execution.execute_statement(
        warehouse_id=warehouse_id,
        statement=statement,
        wait_timeout="50s",
    )
    deadline = time.time() + timeout_s
    while response.status and response.status.state in {
        StatementState.PENDING,
        StatementState.RUNNING,
    }:
        if time.time() > deadline:
            raise TimeoutError(statement[:120])
        if not response.statement_id:
            raise RuntimeError("Databricks returned a pending statement without an ID.")
        time.sleep(2)
        response = client.statement_execution.get_statement(response.statement_id)

    if response.status and response.status.state == StatementState.FAILED:
        error = response.status.error
        message = error.message if error else "statement failed"
        raise RuntimeError(message)


ALLOWED_TABLES: frozenset[str] = frozenset(table for _, table in STEPS)


def _count(client: WorkspaceClient, warehouse_id: str, table: str) -> int:
    """Return the row count of an allowlisted curated table.

    Args:
        client: Authenticated Databricks ``WorkspaceClient``.
        warehouse_id: Target SQL Warehouse ID.
        table: Fully-qualified Unity Catalog table name from ``STEPS``.

    Returns:
        Total row count of ``table``.

    Raises:
        ValueError: If ``table`` is not in ``ALLOWED_TABLES``.
    """
    if table not in ALLOWED_TABLES:
        raise ValueError(f"Unexpected table identifier: {table!r}")
    response = client.statement_execution.execute_statement(
        warehouse_id=warehouse_id,
        statement=f"SELECT COUNT(*) FROM {table}",  # noqa: S608
        wait_timeout="50s",
    )
    data = (response.result and response.result.data_array) or []
    return int(data[0][0]) if data else 0


def main(argv: list[str] | None = None) -> int:
    """Build every curated table and report its row count.

    Args:
        argv: Optional CLI argument list; defaults to ``sys.argv[1:]``.

    Returns:
        Process exit code (``0`` on success).
    """
    load_dotenv()

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the steps without executing them.",
    )
    parser.add_argument(
        "--profile",
        default=None,
        help=(
            "Databricks CLI profile from ~/.databrickscfg "
            "(defaults to DATABRICKS_CONFIG_PROFILE from .env or environment)."
        ),
    )
    parser.add_argument(
        "--expected-host",
        default=os.environ.get("DATABRICKS_EXPECTED_HOST", DEFAULT_EXPECTED_HOST),
        help="Expected Databricks workspace URL; aborts on mismatch.",
    )
    args = parser.parse_args(argv)

    for filename, table in STEPS:
        path = SQL_DIR / filename
        if not path.exists():
            raise SystemExit(f"Missing SQL file: {path}")
        print(f"{filename} -> {table}")

    if args.dry_run:
        return 0

    client = _build_client(profile=args.profile, expected_host=args.expected_host)
    warehouse_id = _warehouse_id(client)
    _ensure_running(client, warehouse_id)

    for filename, table in STEPS:
        statement = (SQL_DIR / filename).read_text(encoding="utf-8").strip()
        print(f"Running {filename} ...")
        _execute(client, warehouse_id, statement)
        print(f"  {table}: {_count(client, warehouse_id, table):,} rows")

    return 0


if __name__ == "__main__":
    sys.exit(main())
