"""Unit tests for monotonic Delta MERGE, batch control plane, and Jolpica parsing.

All tests are strictly offline (zero real HTTP or Databricks calls) and cover:
    - Batch ID validation and zero-padded sortable formatting.
    - Monotonic Delta MERGE SQL generation and table/identifier allowlist guards.
    - Control-plane state machine (pending, completed, failed retry, stale recovery).
    - Jolpica-F1 Race/Sprint/Dimension normalization and pagination reassembly.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest

from f1_predictions.databricks.incremental_merge import (
    CONTROL_TABLE,
    BatchControlRecord,
    build_claim_batch_sql,
    build_complete_batch_sql,
    build_fail_batch_sql,
    build_inline_values_merge_sql,
    build_monotonic_merge_sql,
    fetch_jolpica_season_bundle,
    format_round_batch_id,
    format_season_batch_id,
    parse_jolpica_circuits,
    parse_jolpica_constructors,
    parse_jolpica_drivers,
    parse_jolpica_races,
    parse_jolpica_results,
    parse_jolpica_sprints,
    select_next_pending_batch,
    validate_batch_id,
)

# ── Batch ID Validators ──────────────────────────────────────────────────────


@pytest.mark.unit
def test_batch_id_formatting_and_validation() -> None:
    assert format_round_batch_id(2026, 1) == "2026_R01"
    assert format_round_batch_id(2026, 23) == "2026_R23"
    assert format_season_batch_id(2027) == "2027_FULL"
    assert validate_batch_id("2026_R09") == "2026_R09"
    assert validate_batch_id("2026_FULL") == "2026_FULL"

    # Zero-padded IDs preserve chronological ordering under string comparison
    assert format_round_batch_id(2026, 2) < format_round_batch_id(2026, 10)

    for bad in ("", "2026_R1", "batch_2", "2026_R01; DROP TABLE x", "2026_01"):
        with pytest.raises(ValueError, match="Invalid batch_id"):
            validate_batch_id(bad)

    with pytest.raises(ValueError, match="Season out of range"):
        format_round_batch_id(1940, 1)
    with pytest.raises(ValueError, match="Round number out of range"):
        format_round_batch_id(2026, 0)
    with pytest.raises(ValueError, match="Season out of range"):
        format_season_batch_id(2200)


# ── Monotonic Delta MERGE Builders ───────────────────────────────────────────


@pytest.mark.unit
def test_build_monotonic_merge_sql_enforces_monotonic_guard_and_allowlist() -> None:
    sql = build_monotonic_merge_sql("main.f1_history.silver_results", "staged_results")
    assert "MERGE INTO main.f1_history.silver_results AS t" in sql
    assert "USING staged_results AS s" in sql
    assert (
        "ON t.season = s.season AND t.round = s.round AND t.driver_id = s.driver_id"
        in sql
    )
    assert "WHEN MATCHED AND COALESCE(t.batch_id, '0000_R00') <= s.batch_id THEN" in sql
    assert "t.updated_at = current_timestamp()" in sql
    assert "t.created_at =" not in sql  # created_at preserved on update

    with pytest.raises(ValueError, match="not in Silver merge allowlist"):
        build_monotonic_merge_sql("formula1.silver.results", "staged_results")
    with pytest.raises(ValueError, match="Unsafe source relation"):
        build_monotonic_merge_sql("main.f1_history.silver_results", "x; DROP TABLE y")


@pytest.mark.unit
def test_build_inline_values_merge_sql_escapes_strings_and_types_nulls() -> None:
    sql = build_inline_values_merge_sql(
        "main.f1_history.silver_drivers",
        [
            {
                "driver_id": "o_brien",
                "given_name": "Pato",
                "family_name": "O'Ward",
                "full_name": "Pato O'Ward",
                "nationality": "Mexican",
                "date_of_birth": None,
                "source_ingested_at": "2026-12-16 20:00:00",
                "batch_id": "2026_R23",
            }
        ],
    )
    assert "Pato O''Ward" in sql
    assert "CAST(NULL AS DATE) AS date_of_birth" in sql
    assert "COALESCE(t.batch_id, '0000_R00') <= s.batch_id" in sql

    with pytest.raises(ValueError, match="0 rows"):
        build_inline_values_merge_sql("main.f1_history.silver_drivers", [])
    with pytest.raises(ValueError, match="not in Silver merge allowlist"):
        build_inline_values_merge_sql("formula1.silver.drivers", [{"driver_id": "ver"}])


# ── Control-Plane State Machine ──────────────────────────────────────────────


@pytest.mark.unit
def test_select_next_pending_batch_retries_failed_and_recovers_stale() -> None:
    now = datetime(2026, 12, 16, 20, 0, tzinfo=UTC)
    records = [
        BatchControlRecord(
            pipeline_name="main_f1_history_incremental",
            batch_id="2026_R01",
            season=2026,
            round_number=1,
            source="jolpica",
            status="completed",
            attempt_count=1,
            updated_at=now - timedelta(hours=5),
        ),
        BatchControlRecord(
            pipeline_name="main_f1_history_incremental",
            batch_id="2026_R02",
            season=2026,
            round_number=2,
            source="jolpica",
            status="failed",
            attempt_count=2,
            updated_at=now - timedelta(minutes=30),
        ),
        BatchControlRecord(
            pipeline_name="main_f1_history_incremental",
            batch_id="2026_R03",
            season=2026,
            round_number=3,
            source="jolpica",
            status="in_progress",
            attempt_count=1,
            updated_at=now - timedelta(minutes=10),  # active, not stale
        ),
    ]

    # Failed batch with attempt_count < 3 is picked ahead of new R04
    assert (
        select_next_pending_batch(
            ["2026_R01", "2026_R02", "2026_R03", "2026_R04"],
            records,
            max_attempts=3,
            now_utc=now,
        )
        == "2026_R02"
    )

    # Once R02 hits max_attempts=3, active R03 is skipped and R04 is selected
    exhausted = [
        records[0],
        BatchControlRecord(
            pipeline_name="main_f1_history_incremental",
            batch_id="2026_R02",
            season=2026,
            round_number=2,
            source="jolpica",
            status="failed",
            attempt_count=3,
            updated_at=now - timedelta(minutes=20),
        ),
        records[2],
    ]
    assert (
        select_next_pending_batch(
            ["2026_R01", "2026_R02", "2026_R03", "2026_R04"],
            exhausted,
            max_attempts=3,
            now_utc=now,
        )
        == "2026_R04"
    )

    # Stale in_progress (>120 min) is automatically recovered
    stale = [
        BatchControlRecord(
            pipeline_name="main_f1_history_incremental",
            batch_id="2026_R03",
            season=2026,
            round_number=3,
            source="jolpica",
            status="in_progress",
            attempt_count=1,
            updated_at=now - timedelta(minutes=180),
        )
    ]
    assert (
        select_next_pending_batch(
            ["2026_R03"], stale, stale_after_minutes=120, now_utc=now
        )
        == "2026_R03"
    )

    # All completed returns None
    assert select_next_pending_batch(["2026_R01"], [records[0]], now_utc=now) is None


@pytest.mark.unit
def test_control_table_sql_builders_are_safe_and_complete() -> None:
    claim = build_claim_batch_sql(
        pipeline_name="main_f1_history_incremental",
        batch_id="2026_R23",
        season=2026,
        round_number=23,
        source="jolpica",
        job_run_id="run-991",
    )
    assert f"MERGE INTO {CONTROL_TABLE}" in claim
    assert "t.attempt_count = COALESCE(t.attempt_count, 0) + 1" in claim

    done = build_complete_batch_sql(
        pipeline_name="main_f1_history_incremental",
        batch_id="2026_R23",
        rows_processed=506,
    )
    assert "t.status = 'completed'" in done
    assert "CAST(506 AS BIGINT)" in done

    failed = build_fail_batch_sql(
        pipeline_name="main_f1_history_incremental",
        batch_id="2026_R23",
        error_message="TimeoutError: Jolpica's API failed\nline2",
    )
    assert "t.status = 'failed'" in failed
    assert "Jolpica''s API failed line2" in failed

    with pytest.raises(ValueError, match="Invalid pipeline_name"):
        build_claim_batch_sql(
            pipeline_name="bad;name",
            batch_id="2026_R23",
            season=2026,
            round_number=23,
            source="jolpica",
        )


# ── Jolpica Normalization & Mocked Pagination ────────────────────────────────


@pytest.mark.unit
def test_jolpica_parsers_normalize_silver_contracts() -> None:
    ts = "2026-12-16 20:00:00"
    circuits = parse_jolpica_circuits(
        [
            {
                "circuitId": "MADring",
                "circuitName": "madring circuit",
                "Location": {
                    "locality": "madrid",
                    "country": "USA",
                    "lat": "40.46",
                    "long": "-3.61",
                },
            }
        ],
        batch_id="2026_R16",
        ingested_at_iso=ts,
    )
    assert circuits[0]["circuit_id"] == "madring"
    assert circuits[0]["country"] == "United States"
    assert circuits[0]["has_coordinates"] is True

    drivers = parse_jolpica_drivers(
        [
            {
                "driverId": "antonelli",
                "givenName": "Kimi",
                "familyName": "Antonelli",
                "nationality": "Italian",
                "dateOfBirth": "2006-08-25",
            }
        ],
        batch_id="2026_R16",
        ingested_at_iso=ts,
    )
    assert drivers[0]["full_name"] == "Kimi Antonelli"

    constructors = parse_jolpica_constructors(
        [{"constructorId": "audi", "name": "audi", "nationality": "german"}],
        batch_id="2026_R16",
        ingested_at_iso=ts,
    )
    assert constructors[0]["constructor_name"] == "Audi"

    races = parse_jolpica_races(
        [
            {
                "season": "2026",
                "round": "1",
                "raceName": "Australian Grand Prix",
                "date": "2026-03-08",
                "Circuit": {"circuitId": "albert_park"},
            }
        ],
        batch_id="2026_R01",
        ingested_at_iso=ts,
    )
    assert races[0]["batch_id"] == "2026_R01"

    race_payload = [
        {
            "season": "2026",
            "round": "1",
            "raceName": "Australian Grand Prix",
            "date": "2026-03-08",
            "Circuit": {"circuitId": "albert_park"},
            "Results": [
                {
                    "Driver": {"driverId": "russell"},
                    "Constructor": {"constructorId": "mercedes"},
                    "grid": "1",
                    "position": "1",
                    "positionText": "1",
                    "points": "25",
                    "laps": "58",
                    "number": "63",
                    "status": "Finished",
                },
                {
                    "Driver": {"driverId": "stroll"},
                    "Constructor": {"constructorId": "aston_martin"},
                    "grid": "14",
                    "position": "20",
                    "positionText": "R",
                    "points": "0",
                    "laps": "12",
                    "number": "18",
                    "status": "Retired",
                },
            ],
            "SprintResults": [
                {
                    "Driver": {"driverId": "russell"},
                    "Constructor": {"constructorId": "mercedes"},
                    "grid": "2",
                    "position": "1",
                    "positionText": "1",
                    "points": "8",
                    "laps": "19",
                    "number": "63",
                    "status": "Finished",
                }
            ],
        }
    ]
    results = parse_jolpica_results(race_payload, ingested_at_iso=ts)
    by_drv = {row["driver_id"]: row for row in results}
    assert by_drv["russell"]["is_win"] is True
    assert by_drv["russell"]["is_pole"] is True
    assert by_drv["russell"]["is_classified"] is True
    assert by_drv["stroll"]["is_dnf"] is True
    assert by_drv["stroll"]["is_classified"] is False
    assert by_drv["stroll"]["positions_gained"] is None

    sprints = parse_jolpica_sprints(race_payload, ingested_at_iso=ts)
    assert len(sprints) == 1
    assert sprints[0]["points"] == 8.0
    assert sprints[0]["positions_gained"] == 1


@pytest.mark.unit
def test_fetch_jolpica_season_bundle_with_mock_transport() -> None:
    def _handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        payload: dict[str, Any]
        if path.endswith("/circuits.json"):
            payload = {
                "MRData": {
                    "total": "1",
                    "CircuitTable": {
                        "Circuits": [
                            {
                                "circuitId": "albert_park",
                                "circuitName": "Albert Park",
                                "Location": {
                                    "locality": "Melbourne",
                                    "country": "Australia",
                                    "lat": "-37.8497",
                                    "long": "144.968",
                                },
                            }
                        ]
                    },
                }
            }
        elif path.endswith("/drivers.json"):
            payload = {
                "MRData": {
                    "total": "1",
                    "DriverTable": {
                        "Drivers": [
                            {
                                "driverId": "russell",
                                "givenName": "George",
                                "familyName": "Russell",
                                "nationality": "British",
                                "dateOfBirth": "1998-02-15",
                            }
                        ]
                    },
                }
            }
        elif path.endswith("/constructors.json"):
            payload = {
                "MRData": {
                    "total": "1",
                    "ConstructorTable": {
                        "Constructors": [
                            {
                                "constructorId": "mercedes",
                                "name": "Mercedes",
                                "nationality": "German",
                            }
                        ]
                    },
                }
            }
        elif path.endswith("/results.json"):
            payload = {
                "MRData": {
                    "total": "1",
                    "RaceTable": {
                        "Races": [
                            {
                                "season": "2026",
                                "round": "1",
                                "raceName": "Australian Grand Prix",
                                "date": "2026-03-08",
                                "Circuit": {"circuitId": "albert_park"},
                                "Results": [
                                    {
                                        "Driver": {"driverId": "russell"},
                                        "Constructor": {"constructorId": "mercedes"},
                                        "grid": "1",
                                        "position": "1",
                                        "positionText": "1",
                                        "points": "25",
                                        "laps": "58",
                                        "number": "63",
                                        "status": "Finished",
                                    }
                                ],
                            }
                        ]
                    },
                }
            }
        elif path.endswith("/sprint.json"):
            payload = {"MRData": {"total": "0", "RaceTable": {"Races": []}}}
        else:
            payload = {
                "MRData": {
                    "total": "1",
                    "RaceTable": {
                        "Races": [
                            {
                                "season": "2026",
                                "round": "1",
                                "raceName": "Australian Grand Prix",
                                "date": "2026-03-08",
                                "Circuit": {"circuitId": "albert_park"},
                            }
                        ]
                    },
                }
            }
        return httpx.Response(200, json=payload)

    with httpx.Client(transport=httpx.MockTransport(_handler)) as mock_client:
        bundle = fetch_jolpica_season_bundle(2026, round_number=1, client=mock_client)

    assert bundle.batch_id == "2026_R01"
    assert bundle.total_rows == 5
    assert len(bundle.results) == 1
    assert bundle.results[0]["driver_id"] == "russell"
