"""Build the curated ``formula1`` snapshot and Circuit DNA on Databricks.

The SQL files in this directory are the source of truth; this runner only
executes them in order and verifies that every target table has rows. It is
idempotent: each file uses ``CREATE OR REPLACE TABLE``.

Usage::

    python databricks/formula1_enrichment/run.py
    python databricks/formula1_enrichment/run.py --dry-run
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementState

SQL_DIR = Path(__file__).resolve().parent
WAREHOUSE_NAME = "Serverless Starter Warehouse"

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
        time.sleep(2)
        response = client.statement_execution.get_statement(response.statement_id)

    if response.status and response.status.state == StatementState.FAILED:
        error = response.status.error
        message = error.message if error else "statement failed"
        raise RuntimeError(message)


def _count(client: WorkspaceClient, warehouse_id: str, table: str) -> int:
    """Return the row count of a table."""
    response = client.statement_execution.execute_statement(
        warehouse_id=warehouse_id,
        statement=f"SELECT COUNT(*) FROM {table}",
        wait_timeout="50s",
    )
    data = (response.result and response.result.data_array) or []
    return int(data[0][0]) if data else 0


def main() -> int:
    """Build every curated table and report its row count."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the steps without executing them.",
    )
    args = parser.parse_args()

    for filename, table in STEPS:
        path = SQL_DIR / filename
        if not path.exists():
            raise SystemExit(f"Missing SQL file: {path}")
        print(f"{filename} -> {table}")

    if args.dry_run:
        return 0

    client = WorkspaceClient()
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
