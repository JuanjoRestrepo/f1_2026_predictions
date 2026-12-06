"""Guard the 2026 calendar mapping used by the Formula 1 catalog enrichment.

``formula1.gold.circuit_dna_2026`` hard-codes our 23-round calendar because the
catalog's own 2026 schedule is stale and the round offset is not constant. This
test fails when ``reports/2026/calendar.json`` changes without updating the SQL,
so the enrichment can never silently drift from the dashboard calendar.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CALENDAR_PATH = REPO_ROOT / "reports" / "2026" / "calendar.json"
SQL_PATH = (
    REPO_ROOT / "databricks" / "formula1_enrichment" / "11_gold_circuit_dna_2026.sql"
)


def _calendar() -> dict[int, dict[str, str]]:
    """Return the authoritative 2026 calendar keyed by round."""
    payload = json.loads(CALENDAR_PATH.read_text(encoding="utf-8"))
    races = payload["races"] if isinstance(payload, dict) else payload
    return {int(race["round"]): race for race in races}


def _sql_blocks() -> tuple[list[tuple[int, str, str]], list[tuple[str, str]]]:
    """Split the SQL into calendar rows and event-to-circuit mappings."""
    sql = SQL_PATH.read_text(encoding="utf-8")
    calendar_part, mapping_part = sql.split(
        "event_circuit (event_name, circuit_id) AS ("
    )
    calendar_rows = re.findall(r"\((\d+), '([^']+)', DATE '([^']+)'\)", calendar_part)
    mapping_rows = re.findall(r"\('([^']+)', '([^']+)'\)", mapping_part)
    return (
        [(int(round_no), name, date) for round_no, name, date in calendar_rows],
        mapping_rows,
    )


def test_sql_calendar_matches_the_authoritative_calendar() -> None:
    """Every round, name and date in the SQL matches reports/2026/calendar.json."""
    calendar = _calendar()
    sql_rows, _ = _sql_blocks()

    assert len(sql_rows) == len(calendar)
    assert sorted(round_no for round_no, _, _ in sql_rows) == sorted(calendar)

    for round_no, name, date in sql_rows:
        assert name == calendar[round_no]["name"], round_no
        assert date == calendar[round_no]["date"], round_no


def test_every_calendar_event_maps_to_one_circuit() -> None:
    """Each event maps exactly once, and no mapping points at an empty circuit."""
    calendar = _calendar()
    _, mappings = _sql_blocks()

    events = [event for event, _ in mappings]
    assert len(events) == len(set(events)), "duplicate event mapping"
    assert set(events) == {race["name"] for race in calendar.values()}
    assert all(circuit_id.strip() for _, circuit_id in mappings)


def test_mapping_is_not_joined_by_round() -> None:
    """The SQL must not join the stale catalog calendar by round."""
    sql = SQL_PATH.read_text(encoding="utf-8")
    assert "ORDER BY cal.round" in sql
    assert "ON ec.event_name = cal.event_name" in sql
