"""Build the curated ``main.f1_history`` Star Schema and Circuit DNA on Databricks.

The SQL files in this directory are the single source of truth; this runner
executes them in dependency order, verifies non-empty row counts, runs data
quality assertions (zero null PKs and zero duplicate keys), and optionally
runs Delta ``OPTIMIZE`` + transaction log audits.

Isolation guarantee:
    Reads read-only from ``formula1.bronze.*`` and materializes all Silver and
    Gold tables exclusively inside ``main.f1_history``, preventing any schema
    collision with standalone Databricks course notebooks.

Usage::

    python databricks/formula1_enrichment/run.py --profile f1_personal
    python databricks/formula1_enrichment/run.py --profile f1_personal --optimize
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

# Schema-creation DDL executed before table steps (has no row count).
SETUP_STEP = "00_setup_schema.sql"
CONTROL_SETUP_STEP = "07_control_batch_table.sql"

# Ordered list of (sql_file, table) pairs. Order matters: gold depends on silver.
STEPS: tuple[tuple[str, str], ...] = (
    ("01_silver_circuits.sql", "main.f1_history.silver_circuits"),
    ("02_silver_drivers.sql", "main.f1_history.silver_drivers"),
    ("03_silver_constructors.sql", "main.f1_history.silver_constructors"),
    ("04_silver_races.sql", "main.f1_history.silver_races"),
    ("05_silver_results.sql", "main.f1_history.silver_results"),
    ("06_silver_sprints.sql", "main.f1_history.silver_sprints"),
    ("10_gold_circuit_dna.sql", "main.f1_history.gold_circuit_dna"),
    ("11_gold_circuit_dna_2026.sql", "main.f1_history.gold_circuit_dna_2026"),
    (
        "12_gold_ref_nationality_region.sql",
        "main.f1_history.gold_ref_nationality_region",
    ),
    ("13_gold_dim_races.sql", "main.f1_history.gold_dim_races"),
    ("14_gold_dim_drivers.sql", "main.f1_history.gold_dim_drivers"),
    ("15_gold_dim_constructors.sql", "main.f1_history.gold_dim_constructors"),
    (
        "16_gold_fact_session_results.sql",
        "main.f1_history.gold_fact_session_results",
    ),
    (
        "17_gold_driver_circuit_history.sql",
        "main.f1_history.gold_driver_circuit_history",
    ),
    (
        "18_gold_sprint_vs_race_summary.sql",
        "main.f1_history.gold_sprint_vs_race_summary",
    ),
    (
        "19_gold_driver_standings.sql",
        "main.f1_history.gold_driver_standings",
    ),
    (
        "20_gold_constructor_standings.sql",
        "main.f1_history.gold_constructor_standings",
    ),
    (
        "21_gold_driver_dominance.sql",
        "main.f1_history.gold_driver_dominance",
    ),
    (
        "22_gold_constructor_dominance.sql",
        "main.f1_history.gold_constructor_dominance",
    ),
)

# Primary key columns enforced by post-run DQ assertions (0 nulls, 0 duplicates).
TABLE_PRIMARY_KEYS: dict[str, tuple[str, ...]] = {
    "main.f1_history.silver_drivers": ("driver_id",),
    "main.f1_history.silver_constructors": ("constructor_id",),
    "main.f1_history.silver_races": ("season", "round"),
    "main.f1_history.gold_circuit_dna": ("era", "circuit_id"),
    "main.f1_history.gold_circuit_dna_2026": ("round",),
    "main.f1_history.gold_ref_nationality_region": ("nationality",),
    "main.f1_history.gold_dim_races": ("season", "round"),
    "main.f1_history.gold_dim_drivers": ("driver_id",),
    "main.f1_history.gold_dim_constructors": ("constructor_id",),
    "main.f1_history.gold_fact_session_results": (
        "season",
        "round",
        "session_type",
        "driver_id",
    ),
    "main.f1_history.gold_driver_circuit_history": ("circuit_id", "driver_id"),
    "main.f1_history.gold_sprint_vs_race_summary": ("entity_type", "entity_id"),
    "main.f1_history.gold_driver_standings": ("season", "driver_id"),
    "main.f1_history.gold_constructor_standings": ("season", "constructor_id"),
    "main.f1_history.gold_driver_dominance": ("driver_id",),
    "main.f1_history.gold_constructor_dominance": ("constructor_id",),
}

ALLOWED_TABLES: frozenset[str] = frozenset(table for _, table in STEPS)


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
) -> list[list[str | None]]:
    """Execute one SQL statement, wait for completion, and return result rows."""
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

    return (response.result and response.result.data_array) or []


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
    data = _execute(
        client,
        warehouse_id,
        f"SELECT COUNT(*) FROM {table}",  # noqa: S608
    )
    return int(data[0][0]) if data and data[0][0] is not None else 0


def _assert_table_quality(
    client: WorkspaceClient,
    warehouse_id: str,
    table: str,
    pk_columns: tuple[str, ...],
) -> None:
    """Verify zero null primary-key values and zero duplicate composite keys.

    Args:
        client: Authenticated Databricks ``WorkspaceClient``.
        warehouse_id: Target SQL Warehouse ID.
        table: Allowlisted Unity Catalog table name.
        pk_columns: Non-empty tuple of primary key column names.

    Raises:
        ValueError: If ``table`` is not in ``ALLOWED_TABLES``.
        RuntimeError: If null PK rows or duplicate composite keys are detected.
    """
    if table not in ALLOWED_TABLES:
        raise ValueError(f"Unexpected table identifier: {table!r}")
    null_pred = " OR ".join(f"{col} IS NULL" for col in pk_columns)
    key_cols = ", ".join(pk_columns)
    statement = (
        f"SELECT "  # noqa: S608
        f"SUM(CASE WHEN {null_pred} THEN 1 ELSE 0 END) AS null_pks, "
        f"COUNT(*) - COUNT(DISTINCT struct({key_cols})) AS dup_pks "
        f"FROM {table}"
    )
    rows = _execute(client, warehouse_id, statement)
    if not rows:
        raise RuntimeError(f"DQ check returned no rows for {table}")
    null_pks = int(rows[0][0] or 0)
    dup_pks = int(rows[0][1] or 0)
    if null_pks > 0 or dup_pks > 0:
        raise RuntimeError(
            f"DQ assertion failed for {table} (PK={pk_columns}): "
            f"null_pks={null_pks}, duplicate_pks={dup_pks}"
        )


def _optimize_and_audit(
    client: WorkspaceClient,
    warehouse_id: str,
    tables: tuple[str, ...],
) -> None:
    """Run Delta ``OPTIMIZE`` and print the latest transaction log version."""
    for table in tables:
        if table not in ALLOWED_TABLES:
            raise ValueError(f"Unexpected table identifier: {table!r}")
        _execute(client, warehouse_id, f"OPTIMIZE {table}")
        history = _execute(
            client,
            warehouse_id,
            f"DESCRIBE HISTORY {table} LIMIT 1",
        )
        version = history[0][0] if history else "?"
        operation = history[0][4] if history and len(history[0]) > 4 else "?"
        print(f"  OPTIMIZE {table}: delta_version={version} ({operation})")


def _assert_non_empty(table: str, row_count: int) -> None:
    """Raise if a materialized table has zero rows."""
    if row_count <= 0:
        raise RuntimeError(f"DQ assertion failed: {table} has 0 rows")


def _run_incremental_season_sync(
    client: WorkspaceClient,
    warehouse_id: str,
    *,
    season: int,
    round_number: int | None,
    optimize: bool,
) -> int:
    """Incrementally merge one Jolpica season/round into ``main.f1_history``."""
    project_root = SQL_DIR.parents[1]
    src_dir = project_root / "src"
    if str(src_dir) not in sys.path:
        sys.path.insert(0, str(src_dir))

    from f1_predictions.databricks.incremental_merge import (
        build_claim_batch_sql,
        build_complete_batch_sql,
        build_fail_batch_sql,
        build_inline_values_merge_sql,
        fetch_jolpica_season_bundle,
    )

    pipeline_name = "main_f1_history_incremental"
    _execute(
        client,
        warehouse_id,
        (SQL_DIR / SETUP_STEP).read_text(encoding="utf-8").strip(),
    )
    _execute(
        client,
        warehouse_id,
        (SQL_DIR / CONTROL_SETUP_STEP).read_text(encoding="utf-8").strip(),
    )

    print(f"Fetching Jolpica-F1 bundle for season={season}, round={round_number} ...")
    bundle = fetch_jolpica_season_bundle(season, round_number=round_number)
    if bundle.total_rows == 0:
        print(f"No Jolpica rows returned for season={season} round={round_number}.")
        return 0

    print(
        f"Claiming batch {bundle.batch_id} ({bundle.total_rows} Silver rows: "
        f"{len(bundle.races)} races, {len(bundle.results)} results, "
        f"{len(bundle.sprints)} sprints) ..."
    )
    _execute(
        client,
        warehouse_id,
        build_claim_batch_sql(
            pipeline_name=pipeline_name,
            batch_id=bundle.batch_id,
            season=season,
            round_number=round_number,
            source="jolpica",
            job_run_id="local_cli",
        ),
    )

    entity_batches: tuple[tuple[str, tuple[dict[str, object], ...]], ...] = (
        ("main.f1_history.silver_circuits", bundle.circuits),
        ("main.f1_history.silver_drivers", bundle.drivers),
        ("main.f1_history.silver_constructors", bundle.constructors),
        ("main.f1_history.silver_races", bundle.races),
        ("main.f1_history.silver_results", bundle.results),
        ("main.f1_history.silver_sprints", bundle.sprints),
    )

    try:
        chunk_size = 75
        for table_name, rows in entity_batches:
            if not rows:
                continue
            for start in range(0, len(rows), chunk_size):
                chunk = rows[start : start + chunk_size]
                merge_sql = build_inline_values_merge_sql(table_name, chunk)
                _execute(client, warehouse_id, merge_sql)
            print(f"  MERGED {len(rows):,} row(s) into {table_name}")

        gold_steps = tuple((fname, tbl) for fname, tbl in STEPS if ".gold_" in tbl)
        for filename, table in gold_steps:
            statement = (SQL_DIR / filename).read_text(encoding="utf-8").strip()
            print(f"Refreshing Gold {filename} ...")
            _execute(client, warehouse_id, statement)
            row_count = _count(client, warehouse_id, table)
            _assert_non_empty(table, row_count)
            if table in TABLE_PRIMARY_KEYS:
                _assert_table_quality(
                    client, warehouse_id, table, TABLE_PRIMARY_KEYS[table]
                )
            print(f"  {table}: {row_count:,} rows (DQ OK)")

        if optimize:
            gold_tables = tuple(tbl for _, tbl in gold_steps)
            _optimize_and_audit(client, warehouse_id, gold_tables)

        _execute(
            client,
            warehouse_id,
            build_complete_batch_sql(
                pipeline_name=pipeline_name,
                batch_id=bundle.batch_id,
                rows_processed=bundle.total_rows,
            ),
        )
        print(f"Batch {bundle.batch_id} COMPLETED ({bundle.total_rows:,} rows merged).")
    except Exception as exc:
        _execute(
            client,
            warehouse_id,
            build_fail_batch_sql(
                pipeline_name=pipeline_name,
                batch_id=bundle.batch_id,
                error_message=f"{type(exc).__name__}: {exc}",
            ),
        )
        raise

    return 0


def main(argv: list[str] | None = None) -> int:
    """Build every curated table, run DQ checks, and report row counts.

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
        "--optimize",
        action="store_true",
        help="Run Delta OPTIMIZE and DESCRIBE HISTORY audit on Gold tables.",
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
    parser.add_argument(
        "--incremental-season",
        type=int,
        default=None,
        help=(
            "Incrementally MERGE a completed season (e.g. 2026 or 2027) from "
            "Jolpica-F1 into main.f1_history.silver_* via pipeline_batch_control."
        ),
    )
    parser.add_argument(
        "--round",
        type=int,
        default=None,
        help="Optional single round number when using --incremental-season.",
    )
    args = parser.parse_args(argv)

    if args.incremental_season is not None:
        if args.dry_run:
            print(
                f"Dry-run incremental MERGE: season={args.incremental_season}, "
                f"round={args.round} -> main.f1_history (via pipeline_batch_control)"
            )
            return 0
        client = _build_client(profile=args.profile, expected_host=args.expected_host)
        warehouse_id = _warehouse_id(client)
        _ensure_running(client, warehouse_id)
        return _run_incremental_season_sync(
            client,
            warehouse_id,
            season=args.incremental_season,
            round_number=args.round,
            optimize=bool(args.optimize),
        )

    setup_path = SQL_DIR / SETUP_STEP
    if not setup_path.exists():
        raise SystemExit(f"Missing SQL file: {setup_path}")
    print(f"{SETUP_STEP} -> main.f1_history (schema)")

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

    print(f"Running {SETUP_STEP} ...")
    _execute(client, warehouse_id, setup_path.read_text(encoding="utf-8").strip())
    control_path = SQL_DIR / CONTROL_SETUP_STEP
    if control_path.exists():
        print(f"Running {CONTROL_SETUP_STEP} ...")
        _execute(client, warehouse_id, control_path.read_text(encoding="utf-8").strip())

    for filename, table in STEPS:
        statement = (SQL_DIR / filename).read_text(encoding="utf-8").strip()
        print(f"Running {filename} ...")
        _execute(client, warehouse_id, statement)
        row_count = _count(client, warehouse_id, table)
        if row_count <= 0:
            raise RuntimeError(f"DQ assertion failed: {table} has 0 rows")
        if table in TABLE_PRIMARY_KEYS:
            _assert_table_quality(
                client, warehouse_id, table, TABLE_PRIMARY_KEYS[table]
            )
        print(f"  {table}: {row_count:,} rows (DQ OK)")

    if args.optimize:
        gold_tables = tuple(t for _, t in STEPS if ".gold_" in t)
        _optimize_and_audit(client, warehouse_id, gold_tables)

    return 0


if __name__ == "__main__":
    sys.exit(main())
