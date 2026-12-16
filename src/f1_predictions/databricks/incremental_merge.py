"""Monotonic Delta MERGE, control-plane state machine, and Jolpica sync helpers.

Rationale for this module:
    - Adapts the incremental-load architecture from the Databricks Lakehouse
      course (``batch_control`` state machine + monotonic ``batch_id`` MERGE)
      to ``f1_2026_predictions`` while fixing its production gaps:
        1. Liquid Clustering compatibility: uses atomic Delta ``MERGE INTO``
           instead of ``partitionBy('batch_id') + replaceWhere`` (which cannot
           be combined with ``CLUSTER BY``).
        2. Deadlock prevention: tracks ``failed`` status, ``attempt_count``,
           ``job_run_id``, and stale ``in_progress`` timeouts so failed batches
           recover cleanly instead of blocking the pipeline forever.
        3. Strictly sortable keys: validates zero-padded ``YYYY_RNN`` or
           ``YYYY_FULL`` batch identifiers so monotonic comparisons
           (``COALESCE(t.batch_id, '0000_R00') <= s.batch_id``) never break on
           lexicographic order (``"batch_10" < "batch_2"``).
        4. Continuous 1950-2027+ history: ingests completed 2026 and 2027+
           rounds directly from Jolpica-F1 (Ergast-compatible JSON) into
           ``main.f1_history.silver_*`` without touching ``formula1.*``.

Security invariants:
    - Compile-time allowlists for all Unity Catalog table and column names.
    - Strictly HTTPS-only Jolpica endpoint via ``httpx``.
    - Zero credentials handled or logged.
"""

from __future__ import annotations

import re
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import httpx

from f1_predictions.utils.logging_setup import get_logger

logger = get_logger(__name__)

# ── Constants & Allowlists ───────────────────────────────────────────────────

CONTROL_TABLE = "main.f1_history.pipeline_batch_control"
HISTORY_SCHEMA = "main.f1_history"
JOLPICA_BASE_URL = "https://api.jolpi.ca/ergast/f1"

BatchStatus = Literal["pending", "in_progress", "completed", "failed"]

_BATCH_ID_RE = re.compile(r"^[0-9]{4}_(R[0-9]{2}|FULL)$")
_SAFE_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*){0,2}$")
_PIPELINE_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")
_JOB_RUN_ID_RE = re.compile(r"^[A-Za-z0-9_.-]{0,64}$")

_COUNTRY_NORMALIZATION: Mapping[str, str] = {
    "USA": "United States",
    "UK": "United Kingdom",
    "UAE": "United Arab Emirates",
}


# ── Contracts ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class SilverTableSpec:
    """Declarative merge contract for one ``main.f1_history`` Silver table.

    Attributes:
        table_name: Fully-qualified Unity Catalog table name.
        key_columns: Primary key columns matched in ``MERGE ... ON``.
        update_columns: Non-key mutable columns refreshed when matched.
        column_types: SQL type cast per column for typed ``VALUES`` merges.
    """

    table_name: str
    key_columns: tuple[str, ...]
    update_columns: tuple[str, ...]
    column_types: Mapping[str, str]

    @property
    def all_columns(self) -> tuple[str, ...]:
        """Return ordered tuple of all columns written on INSERT."""
        return (
            *self.key_columns,
            *self.update_columns,
            "created_at",
            "updated_at",
        )


SILVER_TABLE_SPECS: Mapping[str, SilverTableSpec] = {
    "main.f1_history.silver_circuits": SilverTableSpec(
        table_name="main.f1_history.silver_circuits",
        key_columns=("circuit_id",),
        update_columns=(
            "circuit_name",
            "locality",
            "country",
            "latitude",
            "longitude",
            "has_coordinates",
            "source_ingested_at",
            "batch_id",
        ),
        column_types={
            "circuit_id": "STRING",
            "circuit_name": "STRING",
            "locality": "STRING",
            "country": "STRING",
            "latitude": "DOUBLE",
            "longitude": "DOUBLE",
            "has_coordinates": "BOOLEAN",
            "source_ingested_at": "TIMESTAMP",
            "batch_id": "STRING",
        },
    ),
    "main.f1_history.silver_drivers": SilverTableSpec(
        table_name="main.f1_history.silver_drivers",
        key_columns=("driver_id",),
        update_columns=(
            "given_name",
            "family_name",
            "full_name",
            "nationality",
            "date_of_birth",
            "source_ingested_at",
            "batch_id",
        ),
        column_types={
            "driver_id": "STRING",
            "given_name": "STRING",
            "family_name": "STRING",
            "full_name": "STRING",
            "nationality": "STRING",
            "date_of_birth": "DATE",
            "source_ingested_at": "TIMESTAMP",
            "batch_id": "STRING",
        },
    ),
    "main.f1_history.silver_constructors": SilverTableSpec(
        table_name="main.f1_history.silver_constructors",
        key_columns=("constructor_id",),
        update_columns=(
            "constructor_name",
            "nationality",
            "source_ingested_at",
            "batch_id",
        ),
        column_types={
            "constructor_id": "STRING",
            "constructor_name": "STRING",
            "nationality": "STRING",
            "source_ingested_at": "TIMESTAMP",
            "batch_id": "STRING",
        },
    ),
    "main.f1_history.silver_races": SilverTableSpec(
        table_name="main.f1_history.silver_races",
        key_columns=("season", "round"),
        update_columns=(
            "race_name",
            "race_date",
            "circuit_id",
            "source_ingested_at",
            "batch_id",
        ),
        column_types={
            "season": "INT",
            "round": "INT",
            "race_name": "STRING",
            "race_date": "DATE",
            "circuit_id": "STRING",
            "source_ingested_at": "TIMESTAMP",
            "batch_id": "STRING",
        },
    ),
    "main.f1_history.silver_results": SilverTableSpec(
        table_name="main.f1_history.silver_results",
        key_columns=("season", "round", "driver_id"),
        update_columns=(
            "race_name",
            "race_date",
            "circuit_id",
            "constructor_id",
            "grid_position",
            "finish_position",
            "position_text",
            "points",
            "laps_completed",
            "car_number",
            "status",
            "is_classified",
            "is_dnf",
            "is_win",
            "is_podium",
            "is_pole",
            "positions_gained",
            "source_ingested_at",
            "batch_id",
        ),
        column_types={
            "season": "INT",
            "round": "INT",
            "race_name": "STRING",
            "race_date": "DATE",
            "circuit_id": "STRING",
            "driver_id": "STRING",
            "constructor_id": "STRING",
            "grid_position": "INT",
            "finish_position": "INT",
            "position_text": "STRING",
            "points": "DOUBLE",
            "laps_completed": "INT",
            "car_number": "INT",
            "status": "STRING",
            "is_classified": "BOOLEAN",
            "is_dnf": "BOOLEAN",
            "is_win": "BOOLEAN",
            "is_podium": "BOOLEAN",
            "is_pole": "BOOLEAN",
            "positions_gained": "INT",
            "source_ingested_at": "TIMESTAMP",
            "batch_id": "STRING",
        },
    ),
    "main.f1_history.silver_sprints": SilverTableSpec(
        table_name="main.f1_history.silver_sprints",
        key_columns=("season", "round", "driver_id"),
        update_columns=(
            "race_name",
            "race_date",
            "circuit_id",
            "constructor_id",
            "grid_position",
            "finish_position",
            "position_text",
            "points",
            "laps_completed",
            "car_number",
            "status",
            "is_classified",
            "is_dnf",
            "is_win",
            "is_podium",
            "is_pole",
            "positions_gained",
            "source_ingested_at",
            "batch_id",
        ),
        column_types={
            "season": "INT",
            "round": "INT",
            "race_name": "STRING",
            "race_date": "DATE",
            "circuit_id": "STRING",
            "driver_id": "STRING",
            "constructor_id": "STRING",
            "grid_position": "INT",
            "finish_position": "INT",
            "position_text": "STRING",
            "points": "DOUBLE",
            "laps_completed": "INT",
            "car_number": "INT",
            "status": "STRING",
            "is_classified": "BOOLEAN",
            "is_dnf": "BOOLEAN",
            "is_win": "BOOLEAN",
            "is_podium": "BOOLEAN",
            "is_pole": "BOOLEAN",
            "positions_gained": "INT",
            "source_ingested_at": "TIMESTAMP",
            "batch_id": "STRING",
        },
    ),
}


@dataclass(frozen=True)
class BatchControlRecord:
    """In-memory projection of one row in ``pipeline_batch_control``.

    Attributes:
        pipeline_name: Logical pipeline identifier.
        batch_id: Zero-padded sortable batch key (``YYYY_RNN`` or ``YYYY_FULL``).
        season: Championship season year.
        round_number: Round number (or ``None`` for full-season batches).
        source: Origin system (``jolpica``, ``formula1_bronze``, ``fastf1``).
        status: Current lifecycle status.
        attempt_count: Number of execution attempts recorded.
        updated_at: UTC timestamp of the last status transition.
    """

    pipeline_name: str
    batch_id: str
    season: int
    round_number: int | None
    source: str
    status: BatchStatus
    attempt_count: int = 1
    updated_at: datetime | None = None


@dataclass(frozen=True)
class JolpicaSeasonBundle:
    """Normalized Silver payloads parsed from Jolpica-F1 for one season/round.

    Attributes:
        season: Target F1 season year.
        batch_id: Assigned sortable batch identifier.
        circuits: Parsed ``silver_circuits`` records.
        drivers: Parsed ``silver_drivers`` records.
        constructors: Parsed ``silver_constructors`` records.
        races: Parsed ``silver_races`` records.
        results: Parsed ``silver_results`` records.
        sprints: Parsed ``silver_sprints`` records.
    """

    season: int
    batch_id: str
    circuits: tuple[dict[str, Any], ...]
    drivers: tuple[dict[str, Any], ...]
    constructors: tuple[dict[str, Any], ...]
    races: tuple[dict[str, Any], ...]
    results: tuple[dict[str, Any], ...]
    sprints: tuple[dict[str, Any], ...]

    @property
    def total_rows(self) -> int:
        """Return total number of Silver rows across all six entities."""
        return (
            len(self.circuits)
            + len(self.drivers)
            + len(self.constructors)
            + len(self.races)
            + len(self.results)
            + len(self.sprints)
        )


# ── Validators & Formatting ──────────────────────────────────────────────────


def validate_batch_id(batch_id: str) -> str:
    """Validate that ``batch_id`` follows the strictly sortable contract.

    Args:
        batch_id: Candidate batch identifier (e.g., ``"2026_R23"`` or ``"2026_FULL"``).

    Returns:
        Validated batch identifier string.

    Raises:
        ValueError: If ``batch_id`` does not match ``YYYY_RNN`` or ``YYYY_FULL``.
    """
    cleaned = batch_id.strip()
    if not _BATCH_ID_RE.match(cleaned):
        raise ValueError(
            f"Invalid batch_id {batch_id!r}; expected 'YYYY_RNN' or 'YYYY_FULL'."
        )
    return cleaned


def format_round_batch_id(season: int, round_number: int) -> str:
    """Build a zero-padded sortable batch identifier for a single GP round.

    Args:
        season: F1 season year (1950-2100).
        round_number: Round number (1-99).

    Returns:
        Sortable identifier such as ``"2026_R01"``.

    Raises:
        ValueError: If ``season`` or ``round_number`` is out of bounds.
    """
    if not 1950 <= season <= 2100:
        raise ValueError(f"Season out of range: {season}")
    if not 1 <= round_number <= 99:
        raise ValueError(f"Round number out of range: {round_number}")
    return f"{season}_R{round_number:02d}"


def format_season_batch_id(season: int) -> str:
    """Build a sortable batch identifier for a full-season backfill.

    Args:
        season: F1 season year (1950-2100).

    Returns:
        Identifier such as ``"2026_FULL"``.

    Raises:
        ValueError: If ``season`` is out of bounds.
    """
    if not 1950 <= season <= 2100:
        raise ValueError(f"Season out of range: {season}")
    return f"{season}_FULL"


def _sql_literal(value: object, sql_type: str) -> str:
    """Render a Python scalar into a strictly typed Spark SQL literal.

    Args:
        value: Scalar value or ``None``.
        sql_type: Declared target SQL type from ``SilverTableSpec.column_types``.

    Returns:
        Safe Spark SQL literal expression.
    """
    if value is None:
        return f"CAST(NULL AS {sql_type})"
    if sql_type == "BOOLEAN":
        return "TRUE" if bool(value) else "FALSE"
    if sql_type in {"INT", "BIGINT"}:
        return f"CAST({int(str(value))} AS {sql_type})"
    if sql_type == "DOUBLE":
        return f"CAST({float(str(value))} AS DOUBLE)"
    escaped = str(value).replace("'", "''")
    if sql_type == "DATE":
        return f"CAST('{escaped}' AS DATE)"
    if sql_type == "TIMESTAMP":
        return f"CAST('{escaped}' AS TIMESTAMP)"
    return f"'{escaped}'"


def _validate_pipeline_name(pipeline_name: str) -> str:
    cleaned = pipeline_name.strip()
    if not _PIPELINE_NAME_RE.match(cleaned):
        raise ValueError(f"Invalid pipeline_name: {pipeline_name!r}")
    return cleaned


def _validate_job_run_id(job_run_id: str) -> str:
    cleaned = job_run_id.strip()
    if not _JOB_RUN_ID_RE.match(cleaned):
        raise ValueError(f"Invalid job_run_id: {job_run_id!r}")
    return cleaned


# ── Monotonic Delta MERGE Builders ───────────────────────────────────────────


def build_monotonic_merge_sql(table_name: str, source_relation: str) -> str:
    """Build an atomic monotonic Delta ``MERGE INTO`` statement for Silver tables.

    Preserves ``created_at`` on existing records, advances ``updated_at``, and
    guards updates with ``COALESCE(t.batch_id, '0000_R00') <= s.batch_id`` so
    out-of-order late backfills can never overwrite newer rounds.

    Args:
        table_name: Allowlisted fully-qualified ``main.f1_history.silver_*`` table.
        source_relation: Validated SQL view or table identifier holding staged rows.

    Returns:
        Spark SQL ``MERGE INTO`` statement string.

    Raises:
        ValueError: If ``table_name`` is not allowlisted or ``source_relation``
            is invalid.
    """
    if table_name not in SILVER_TABLE_SPECS:
        raise ValueError(f"Table not in Silver merge allowlist: {table_name!r}")
    if not _SAFE_IDENT_RE.match(source_relation.strip()):
        raise ValueError(f"Unsafe source relation identifier: {source_relation!r}")

    spec = SILVER_TABLE_SPECS[table_name]
    on_clause = " AND ".join(f"t.{col} = s.{col}" for col in spec.key_columns)
    update_assignments = [f"t.{col} = s.{col}" for col in spec.update_columns]
    update_assignments.append("t.updated_at = current_timestamp()")
    insert_cols = ", ".join(spec.all_columns)
    insert_vals = ", ".join(
        "current_timestamp()" if col in {"created_at", "updated_at"} else f"s.{col}"
        for col in spec.all_columns
    )
    clauses = (
        f"MERGE INTO {spec.table_name} AS t",
        f"USING {source_relation.strip()} AS s",
        f"ON {on_clause}",
        "WHEN MATCHED AND COALESCE(t.batch_id, '0000_R00') <= s.batch_id THEN",
        "  UPDATE SET",
        "    " + ",\n    ".join(update_assignments),
        "WHEN NOT MATCHED THEN",
        f"  INSERT ({insert_cols})",
        f"  VALUES ({insert_vals})",
    )
    return "\n".join(clauses)


def build_inline_values_merge_sql(
    table_name: str,
    rows: Sequence[Mapping[str, Any]],
) -> str:
    """Build a self-contained Spark SQL ``MERGE INTO`` using typed inline rows.

    Eliminates the need for staging files or temporary Volumes when merging
    compact Jolpica round/season batches over Databricks SQL Statement Execution.

    Args:
        table_name: Allowlisted ``main.f1_history.silver_*`` target table.
        rows: Non-empty sequence of row dictionaries matching ``SilverTableSpec``.

    Returns:
        Complete Spark SQL ``MERGE INTO`` statement with inline typed rows.

    Raises:
        ValueError: If ``table_name`` is not allowlisted or ``rows`` is empty.
    """
    if table_name not in SILVER_TABLE_SPECS:
        raise ValueError(f"Table not in Silver merge allowlist: {table_name!r}")
    if not rows:
        raise ValueError(f"Cannot build inline MERGE with 0 rows for {table_name}")

    spec = SILVER_TABLE_SPECS[table_name]
    source_cols = (*spec.key_columns, *spec.update_columns)
    select_lines: list[str] = []
    for row in rows:
        exprs = [
            f"{_sql_literal(row.get(col), spec.column_types[col])} AS {col}"
            for col in source_cols
        ]
        select_lines.append("SELECT " + ", ".join(exprs))

    on_clause = " AND ".join(f"t.{col} = s.{col}" for col in spec.key_columns)
    update_assignments = [f"t.{col} = s.{col}" for col in spec.update_columns]
    update_assignments.append("t.updated_at = current_timestamp()")
    insert_cols = ", ".join(spec.all_columns)
    insert_vals = ", ".join(
        "current_timestamp()" if col in {"created_at", "updated_at"} else f"s.{col}"
        for col in spec.all_columns
    )
    source_subquery = "\n  UNION ALL\n  ".join(select_lines)
    clauses = (
        f"MERGE INTO {spec.table_name} AS t",
        "USING (",
        f"  {source_subquery}",
        ") AS s",
        f"ON {on_clause}",
        "WHEN MATCHED AND COALESCE(t.batch_id, '0000_R00') <= s.batch_id THEN",
        "  UPDATE SET",
        "    " + ",\n    ".join(update_assignments),
        "WHEN NOT MATCHED THEN",
        f"  INSERT ({insert_cols})",
        f"  VALUES ({insert_vals})",
    )
    return "\n".join(clauses)


# ── Control-Plane State Machine ──────────────────────────────────────────────


def select_next_pending_batch(
    available_batches: Sequence[str],
    records: Sequence[BatchControlRecord],
    *,
    max_attempts: int = 3,
    stale_after_minutes: int = 120,
    now_utc: datetime | None = None,
) -> str | None:
    """Deterministically select the earliest batch eligible for execution.

    Fixes the course deadlock bug:
        - ``completed`` batches are skipped.
        - ``failed`` batches are automatically retried while
          ``attempt_count < max_attempts``.
        - ``in_progress`` batches are skipped unless older than
          ``stale_after_minutes`` (recovering crashed workers).

    Args:
        available_batches: Candidate batch IDs discovered upstream.
        records: Existing rows from ``pipeline_batch_control``.
        max_attempts: Maximum retries allowed before quarantining a batch.
        stale_after_minutes: Age threshold after which ``in_progress`` is treated
            as abandoned and eligible for retry.
        now_utc: Optional UTC reference clock for deterministic testing.

    Returns:
        Earliest eligible sortable ``batch_id``, or ``None`` if all caught up.
    """
    reference_now = now_utc if now_utc is not None else datetime.now(UTC)
    stale_cutoff = reference_now - timedelta(minutes=stale_after_minutes)

    by_batch: dict[str, BatchControlRecord] = {rec.batch_id: rec for rec in records}
    eligible: list[str] = []

    for raw_batch in sorted({validate_batch_id(b) for b in available_batches}):
        rec = by_batch.get(raw_batch)
        if rec is None:
            eligible.append(raw_batch)
            continue
        if rec.status == "completed":
            continue
        if rec.status == "failed" and rec.attempt_count < max_attempts:
            eligible.append(raw_batch)
            continue
        if rec.status == "in_progress":
            updated = rec.updated_at
            if updated is not None:
                updated_utc = (
                    updated.replace(tzinfo=UTC) if updated.tzinfo is None else updated
                )
                if updated_utc <= stale_cutoff and rec.attempt_count < max_attempts:
                    eligible.append(raw_batch)
            continue
        if rec.status == "pending":
            eligible.append(raw_batch)

    return eligible[0] if eligible else None


def build_claim_batch_sql(
    *,
    pipeline_name: str,
    batch_id: str,
    season: int,
    round_number: int | None,
    source: str,
    job_run_id: str = "",
) -> str:
    """Build atomic MERGE SQL to mark a batch ``in_progress`` and bump attempts.

    Args:
        pipeline_name: Logical pipeline identifier.
        batch_id: Validated sortable batch ID.
        season: F1 season year.
        round_number: Optional round number.
        source: Source identifier (e.g. ``"jolpica"``).
        job_run_id: Optional Databricks Lakeflow run ID for audit lineage.

    Returns:
        Spark SQL ``MERGE INTO main.f1_history.pipeline_batch_control`` statement.
    """
    p_name = _validate_pipeline_name(pipeline_name)
    b_id = validate_batch_id(batch_id)
    src = _validate_pipeline_name(source)
    run_id = _validate_job_run_id(job_run_id)
    rnd_sql = (
        "CAST(NULL AS INT)"
        if round_number is None
        else f"CAST({int(round_number)} AS INT)"
    )
    clauses = (
        f"MERGE INTO {CONTROL_TABLE} AS t",
        "USING (",
        f"  SELECT '{p_name}' AS pipeline_name,",
        f"         '{b_id}' AS batch_id,",
        f"         CAST({int(season)} AS INT) AS season,",
        f"         {rnd_sql} AS round,",
        f"         '{src}' AS source,",
        f"         '{run_id}' AS job_run_id",
        ") AS s",
        "ON t.pipeline_name = s.pipeline_name AND t.batch_id = s.batch_id",
        "WHEN MATCHED THEN UPDATE SET",
        "  t.status = 'in_progress',",
        "  t.job_run_id = s.job_run_id,",
        "  t.attempt_count = COALESCE(t.attempt_count, 0) + 1,",
        "  t.error_message = CAST(NULL AS STRING),",
        "  t.updated_at = current_timestamp()",
        "WHEN NOT MATCHED THEN INSERT (",
        "  pipeline_name, batch_id, season, round, source, status,",
        "  rows_processed, job_run_id, attempt_count, error_message,",
        "  created_at, updated_at",
        ") VALUES (",
        "  s.pipeline_name, s.batch_id, s.season, s.round, s.source, 'in_progress',",
        "  CAST(0 AS BIGINT), s.job_run_id, CAST(1 AS INT), CAST(NULL AS STRING),",
        "  current_timestamp(), current_timestamp()",
        ")",
    )
    return "\n".join(clauses)


def build_complete_batch_sql(
    *,
    pipeline_name: str,
    batch_id: str,
    rows_processed: int,
) -> str:
    """Build atomic MERGE SQL transitioning an ``in_progress`` batch to ``completed``.

    Args:
        pipeline_name: Logical pipeline identifier.
        batch_id: Validated sortable batch ID.
        rows_processed: Total number of Silver rows upserted in this batch.

    Returns:
        Spark SQL ``MERGE INTO`` statement updating ``pipeline_batch_control``.
    """
    p_name = _validate_pipeline_name(pipeline_name)
    b_id = validate_batch_id(batch_id)
    clauses = (
        f"MERGE INTO {CONTROL_TABLE} AS t",
        f"USING (SELECT '{p_name}' AS pipeline_name, '{b_id}' AS batch_id) AS s",
        "ON t.pipeline_name = s.pipeline_name",
        "   AND t.batch_id = s.batch_id",
        "   AND t.status = 'in_progress'",
        "WHEN MATCHED THEN UPDATE SET",
        "  t.status = 'completed',",
        f"  t.rows_processed = CAST({max(0, int(rows_processed))} AS BIGINT),",
        "  t.error_message = CAST(NULL AS STRING),",
        "  t.updated_at = current_timestamp()",
    )
    return "\n".join(clauses)


def build_fail_batch_sql(
    *,
    pipeline_name: str,
    batch_id: str,
    error_message: str,
) -> str:
    """Build atomic MERGE SQL transitioning a failed batch to ``failed``.

    Prevents batches from staying permanently stuck in ``in_progress``.

    Args:
        pipeline_name: Logical pipeline identifier.
        batch_id: Validated sortable batch ID.
        error_message: Concise error summary (sanitized and truncated to 500 chars).

    Returns:
        Spark SQL ``MERGE INTO`` statement updating ``pipeline_batch_control``.
    """
    p_name = _validate_pipeline_name(pipeline_name)
    b_id = validate_batch_id(batch_id)
    safe_err = error_message.replace("\r", " ").replace("\n", " ").strip()[:500]
    err_lit = _sql_literal(safe_err, "STRING")
    clauses = (
        f"MERGE INTO {CONTROL_TABLE} AS t",
        f"USING (SELECT '{p_name}' AS pipeline_name, '{b_id}' AS batch_id) AS s",
        "ON t.pipeline_name = s.pipeline_name",
        "   AND t.batch_id = s.batch_id",
        "   AND t.status = 'in_progress'",
        "WHEN MATCHED THEN UPDATE SET",
        "  t.status = 'failed',",
        f"  t.error_message = {err_lit},",
        "  t.updated_at = current_timestamp()",
    )
    return "\n".join(clauses)


# ── Pure Jolpica-F1 → main.f1_history.silver_* Parsers ───────────────────────


def _title_clean(value: object) -> str:
    text = str(value or "").strip()
    return text.title() if text else ""


def _safe_int(value: object) -> int | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        return int(str(value).strip())
    except ValueError:
        return None


def _safe_float(value: object) -> float | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        return float(str(value).strip())
    except ValueError:
        return None


def parse_jolpica_circuits(
    circuits: Sequence[Mapping[str, Any]],
    *,
    batch_id: str,
    ingested_at_iso: str,
) -> tuple[dict[str, Any], ...]:
    """Normalize Jolpica ``CircuitTable.Circuits`` into ``silver_circuits`` rows.

    Args:
        circuits: Raw circuit dicts from Jolpica JSON.
        batch_id: Validated batch identifier.
        ingested_at_iso: UTC ISO timestamp string for ``source_ingested_at``.

    Returns:
        Deduplicated tuple of ``silver_circuits`` row dictionaries.
    """
    b_id = validate_batch_id(batch_id)
    seen: dict[str, dict[str, Any]] = {}
    for item in circuits:
        cid = str(item.get("circuitId") or "").strip().lower()
        if not cid:
            continue
        loc = item.get("Location") or {}
        raw_country = str(loc.get("country") or "").strip()
        country = _COUNTRY_NORMALIZATION.get(
            raw_country.upper(), _title_clean(raw_country)
        )
        lat = _safe_float(loc.get("lat"))
        lon = _safe_float(loc.get("long"))
        seen[cid] = {
            "circuit_id": cid,
            "circuit_name": _title_clean(item.get("circuitName")),
            "locality": _title_clean(loc.get("locality")),
            "country": country,
            "latitude": lat,
            "longitude": lon,
            "has_coordinates": lat is not None and lon is not None,
            "source_ingested_at": ingested_at_iso,
            "batch_id": b_id,
        }
    return tuple(seen.values())


def parse_jolpica_drivers(
    drivers: Sequence[Mapping[str, Any]],
    *,
    batch_id: str,
    ingested_at_iso: str,
) -> tuple[dict[str, Any], ...]:
    """Normalize Jolpica ``DriverTable.Drivers`` into ``silver_drivers`` rows."""
    b_id = validate_batch_id(batch_id)
    seen: dict[str, dict[str, Any]] = {}
    for item in drivers:
        did = str(item.get("driverId") or "").strip().lower()
        if not did:
            continue
        given = _title_clean(item.get("givenName"))
        family = _title_clean(item.get("familyName"))
        full_name = " ".join(part for part in (given, family) if part)
        dob = str(item.get("dateOfBirth") or "").strip() or None
        seen[did] = {
            "driver_id": did,
            "given_name": given,
            "family_name": family,
            "full_name": full_name,
            "nationality": _title_clean(item.get("nationality")),
            "date_of_birth": dob,
            "source_ingested_at": ingested_at_iso,
            "batch_id": b_id,
        }
    return tuple(seen.values())


def parse_jolpica_constructors(
    constructors: Sequence[Mapping[str, Any]],
    *,
    batch_id: str,
    ingested_at_iso: str,
) -> tuple[dict[str, Any], ...]:
    """Normalize Jolpica constructors into ``silver_constructors`` rows."""
    b_id = validate_batch_id(batch_id)
    seen: dict[str, dict[str, Any]] = {}
    for item in constructors:
        cid = str(item.get("constructorId") or "").strip().lower()
        if not cid:
            continue
        seen[cid] = {
            "constructor_id": cid,
            "constructor_name": _title_clean(item.get("name")),
            "nationality": _title_clean(item.get("nationality")),
            "source_ingested_at": ingested_at_iso,
            "batch_id": b_id,
        }
    return tuple(seen.values())


def parse_jolpica_races(
    races: Sequence[Mapping[str, Any]],
    *,
    batch_id: str,
    ingested_at_iso: str,
) -> tuple[dict[str, Any], ...]:
    """Normalize Jolpica ``RaceTable.Races`` into ``silver_races`` rows."""
    validate_batch_id(batch_id)
    seen: dict[tuple[int, int], dict[str, Any]] = {}
    for item in races:
        season = _safe_int(item.get("season"))
        rnd = _safe_int(item.get("round"))
        if season is None or rnd is None:
            continue
        circuit = item.get("Circuit") or {}
        cid = str(circuit.get("circuitId") or "").strip().lower() or None
        race_date = str(item.get("date") or "").strip() or None
        seen[(season, rnd)] = {
            "season": season,
            "round": rnd,
            "race_name": _title_clean(item.get("raceName")),
            "race_date": race_date,
            "circuit_id": cid,
            "source_ingested_at": ingested_at_iso,
            "batch_id": format_round_batch_id(season, rnd),
        }
    return tuple(seen.values())


def _parse_session_entries(
    races: Sequence[Mapping[str, Any]],
    *,
    entry_key: Literal["Results", "SprintResults"],
    ingested_at_iso: str,
) -> tuple[dict[str, Any], ...]:
    """Normalize Jolpica Race or Sprint result entries into Silver contract."""
    seen: dict[tuple[int, int, str], dict[str, Any]] = {}
    for race in races:
        season = _safe_int(race.get("season"))
        rnd = _safe_int(race.get("round"))
        if season is None or rnd is None:
            continue
        race_name = _title_clean(race.get("raceName"))
        race_date = str(race.get("date") or "").strip() or None
        circuit = race.get("Circuit") or {}
        circuit_id = str(circuit.get("circuitId") or "").strip().lower() or None
        row_batch_id = format_round_batch_id(season, rnd)

        entries = race.get(entry_key) or []
        for entry in entries:
            driver = entry.get("Driver") or {}
            constructor = entry.get("Constructor") or {}
            driver_id = str(driver.get("driverId") or "").strip().lower()
            constructor_id = str(constructor.get("constructorId") or "").strip().lower()
            if not driver_id:
                continue
            grid = _safe_int(entry.get("grid"))
            pos = _safe_int(entry.get("position"))
            pos_text = str(entry.get("positionText") or "").strip()
            points = _safe_float(entry.get("points")) or 0.0
            laps = _safe_int(entry.get("laps"))
            car_num = _safe_int(entry.get("number"))
            status = str(entry.get("status") or "").strip()

            is_classified = pos_text not in {"R", "D", "E", "W", "F", "N", ""}
            is_dnf = pos_text == "R"
            is_win = bool(pos == 1 and is_classified)
            is_podium = bool(pos is not None and 1 <= pos <= 3 and is_classified)
            is_pole = bool(grid == 1)
            positions_gained = (
                (grid - pos)
                if (grid is not None and grid > 0 and pos is not None and is_classified)
                else None
            )

            seen[(season, rnd, driver_id)] = {
                "season": season,
                "round": rnd,
                "race_name": race_name,
                "race_date": race_date,
                "circuit_id": circuit_id,
                "driver_id": driver_id,
                "constructor_id": constructor_id or None,
                "grid_position": grid,
                "finish_position": pos,
                "position_text": pos_text,
                "points": points,
                "laps_completed": laps,
                "car_number": car_num,
                "status": status,
                "is_classified": is_classified,
                "is_dnf": is_dnf,
                "is_win": is_win,
                "is_podium": is_podium,
                "is_pole": is_pole,
                "positions_gained": positions_gained,
                "source_ingested_at": ingested_at_iso,
                "batch_id": row_batch_id,
            }
    return tuple(seen.values())


def parse_jolpica_results(
    races: Sequence[Mapping[str, Any]],
    *,
    ingested_at_iso: str,
) -> tuple[dict[str, Any], ...]:
    """Normalize Jolpica Grand Prix ``Results`` into ``silver_results`` rows."""
    return _parse_session_entries(
        races, entry_key="Results", ingested_at_iso=ingested_at_iso
    )


def parse_jolpica_sprints(
    races: Sequence[Mapping[str, Any]],
    *,
    ingested_at_iso: str,
) -> tuple[dict[str, Any], ...]:
    """Normalize Jolpica ``SprintResults`` into ``silver_sprints`` rows."""
    return _parse_session_entries(
        races, entry_key="SprintResults", ingested_at_iso=ingested_at_iso
    )


# ── Jolpica HTTPS Paginator ──────────────────────────────────────────────────


def _paginate_jolpica_endpoint(
    client: httpx.Client,
    url: str,
    table_key: str,
    items_key: str,
    *,
    page_size: int = 100,
) -> list[dict[str, Any]]:
    """Fetch all pages from a Jolpica Ergast JSON endpoint with polite backoff.

    Args:
        client: Active ``httpx.Client`` instance.
        url: Strictly HTTPS Jolpica URL.
        table_key: Top-level MRData table key (e.g., ``"RaceTable"``).
        items_key: Nested list key inside ``table_key`` (e.g., ``"Races"``).
        page_size: Ergast page limit (max 100).

    Returns:
        Combined list of JSON objects across all pages.

    Raises:
        ValueError: If ``url`` does not point at ``JOLPICA_BASE_URL``.
    """
    if not url.startswith(f"{JOLPICA_BASE_URL}/"):
        raise ValueError(f"Refusing non-Jolpica URL: {url!r}")

    collected: list[dict[str, Any]] = []
    offset = 0
    total = 1

    while offset < total:
        response: httpx.Response | None = None
        for attempt in range(4):
            response = client.get(
                url,
                params={"limit": page_size, "offset": offset},
                timeout=20.0,
            )
            if response.status_code == 429:
                wait_s = 1.5 * (attempt + 1)
                logger.warning("Jolpica 429 rate-limited; backing off %.1fs", wait_s)
                time.sleep(wait_s)
                continue
            response.raise_for_status()
            break

        if response is None:
            break
        mr_data = response.json().get("MRData") or {}
        total = int(mr_data.get("total") or 0)
        table = mr_data.get(table_key) or {}
        page_items = table.get(items_key) or []
        if not page_items:
            break
        collected.extend(page_items)
        offset += page_size
        if offset < total:
            time.sleep(0.35)

    return collected


def _merge_paginated_races(
    races: Sequence[Mapping[str, Any]],
    entry_key: Literal["Results", "SprintResults"],
) -> list[dict[str, Any]]:
    """Reassemble races split across Ergast result pagination boundaries."""
    by_key: dict[tuple[str, str], dict[str, Any]] = {}
    for race in races:
        key = (str(race.get("season") or ""), str(race.get("round") or ""))
        if key not in by_key:
            copied = dict(race)
            copied[entry_key] = list(race.get(entry_key) or [])
            by_key[key] = copied
        else:
            by_key[key][entry_key].extend(race.get(entry_key) or [])
    return list(by_key.values())


def fetch_jolpica_season_bundle(
    season: int,
    *,
    round_number: int | None = None,
    client: httpx.Client | None = None,
) -> JolpicaSeasonBundle:
    """Download and normalize a full season or single round from Jolpica-F1.

    Args:
        season: F1 season year (e.g., ``2026`` or ``2027``).
        round_number: Optional specific round to fetch incrementally.
        client: Optional injected ``httpx.Client`` for deterministic tests.

    Returns:
        ``JolpicaSeasonBundle`` ready for monotonic Delta ``MERGE`` into
        ``main.f1_history.silver_*``.
    """
    prefix = (
        f"{JOLPICA_BASE_URL}/{int(season)}/{int(round_number)}"
        if round_number is not None
        else f"{JOLPICA_BASE_URL}/{int(season)}"
    )
    ingested_iso = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")

    own_client = client is None
    http = client if client is not None else httpx.Client()
    try:
        raw_circuits = _paginate_jolpica_endpoint(
            http, f"{prefix}/circuits.json", "CircuitTable", "Circuits"
        )
        raw_drivers = _paginate_jolpica_endpoint(
            http, f"{prefix}/drivers.json", "DriverTable", "Drivers"
        )
        raw_constructors = _paginate_jolpica_endpoint(
            http, f"{prefix}/constructors.json", "ConstructorTable", "Constructors"
        )
        raw_races = _paginate_jolpica_endpoint(
            http, f"{prefix}.json", "RaceTable", "Races"
        )
        raw_results_pages = _paginate_jolpica_endpoint(
            http, f"{prefix}/results.json", "RaceTable", "Races"
        )
        raw_sprints_pages = _paginate_jolpica_endpoint(
            http, f"{prefix}/sprint.json", "RaceTable", "Races"
        )
    finally:
        if own_client:
            http.close()

    merged_results_races = _merge_paginated_races(raw_results_pages, "Results")
    merged_sprints_races = _merge_paginated_races(raw_sprints_pages, "SprintResults")

    parsed_results = parse_jolpica_results(
        merged_results_races, ingested_at_iso=ingested_iso
    )
    parsed_sprints = parse_jolpica_sprints(
        merged_sprints_races, ingested_at_iso=ingested_iso
    )

    if round_number is not None:
        batch_id = format_round_batch_id(season, round_number)
    elif parsed_results:
        max_round = max(int(row["round"]) for row in parsed_results)
        batch_id = format_round_batch_id(season, max_round)
    else:
        batch_id = format_season_batch_id(season)

    return JolpicaSeasonBundle(
        season=season,
        batch_id=batch_id,
        circuits=parse_jolpica_circuits(
            raw_circuits, batch_id=batch_id, ingested_at_iso=ingested_iso
        ),
        drivers=parse_jolpica_drivers(
            raw_drivers, batch_id=batch_id, ingested_at_iso=ingested_iso
        ),
        constructors=parse_jolpica_constructors(
            raw_constructors, batch_id=batch_id, ingested_at_iso=ingested_iso
        ),
        races=parse_jolpica_races(
            raw_races, batch_id=batch_id, ingested_at_iso=ingested_iso
        ),
        results=parsed_results,
        sprints=parsed_sprints,
    )
