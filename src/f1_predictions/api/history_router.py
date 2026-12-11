"""Read-only v1 REST endpoints serving Gold Star Schema historical marts.

Architecture (Ports & Adapters):
    Databricks materializes ``main.f1_history`` Gold tables and exports them as
    compact JSON bundles to public object storage (``f1-dashboard``). These
    endpoints read those JSON marts (via HTTP when ``F1_DASHBOARD_DATA_BASE_URL``
    is configured, or from the local ``reports/<season>/`` mirror), giving
    sub-10ms responses with zero Databricks SQL Warehouse cold start.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Final, Literal

import httpx
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from f1_predictions.utils.config import get_settings
from f1_predictions.utils.logging_setup import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/api/v1", tags=["historical-intelligence"])

SessionTypeFilter = Literal["ALL", "RACE", "SPRINT"]


# ── Pydantic v2 Response Contracts ────────────────────────────────────────────


class CircuitDnaResponse(BaseModel):
    """Circuit DNA response with coordinates and modern/all-time metrics."""

    round: int
    event_name: str
    race_date: str | None = None
    circuit_id: str
    circuit_name: str | None = None
    country: str | None = None
    locality: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    has_coordinates: bool = False
    all_time_races_held: int | None = None
    modern_races_held: int | None = None
    modern_pole_win_rate: float | None = None
    modern_dnf_rate: float | None = None
    modern_avg_positions_gained: float | None = None
    modern_top_winner_driver_id: str | None = None
    modern_top_winner_driver_name: str | None = None
    modern_top_winner_driver_wins: int | None = None
    modern_dna_signature: str | None = None
    has_history: bool = False


class DriverCircuitRecord(BaseModel):
    """Driver track record at a specific circuit (modern hybrid era)."""

    circuit_id: str
    driver_id: str
    driver_code: str
    driver_name: str
    starts: int = Field(ge=0)
    wins: int = Field(ge=0)
    podiums: int = Field(ge=0)
    poles: int = Field(ge=0)
    avg_finish: float | None = None
    avg_positions_gained: float | None = None
    dnf_rate: float | None = None
    total_points: float = 0.0
    sprint_starts: int = 0
    sprint_wins: int = 0
    sprint_points: float = 0.0
    last_season: int | None = None


class DriverSprintSplit(BaseModel):
    """Sprint vs Grand Prix performance split (2021+ Sprint era)."""

    race_starts: int = 0
    sprint_starts: int = 0
    race_points: float = 0.0
    sprint_points: float = 0.0
    total_points: float = 0.0
    sprint_points_share_pct: float = 0.0
    race_wins: int = 0
    sprint_wins: int = 0
    race_avg_finish: float | None = None
    sprint_avg_finish: float | None = None
    sprint_vs_race_finish_delta: float | None = None
    sprint_avg_positions_gained: float | None = None


class DriverCareerResponse(BaseModel):
    """Career & circuit-filtered driver historical intelligence payload."""

    driver_id: str
    driver_code: str
    driver_name: str
    session_type: SessionTypeFilter
    circuit_filter: str | None = None
    total_starts: int
    total_wins: int
    total_podiums: int
    total_poles: int
    sprint_split: DriverSprintSplit | None = None
    circuits: list[DriverCircuitRecord]


class ConstructorReliabilityResponse(BaseModel):
    """Constructor reliability, sprint efficiency, and regional profile."""

    constructor_id: str
    constructor_name: str
    nationality: str | None = None
    region: str = "Other"
    total_entries: int = 0
    seasons_raced: int = 0
    first_season: int | None = None
    last_season: int | None = None
    career_wins: int = 0
    career_podiums: int = 0
    career_poles: int = 0
    career_points: float = 0.0
    career_dnf_rate: float = 0.0
    modern_dnf_rate: float | None = None
    modern_entries: int = 0
    sprint_entries: int = 0
    sprint_wins: int = 0
    sprint_points: float = 0.0
    sprint_dnf_rate: float = 0.0


# ── Artifact Repository Adapter ───────────────────────────────────────────────


_ALLOWED_ARTIFACTS: Final[dict[str, str]] = {
    "circuit_dna": "circuit_dna",
    "driver_circuit_history": "driver_circuit_history",
    "sprint_vs_race": "sprint_vs_race",
    "constructor_reliability": "constructor_reliability",
}

_ALLOWED_SEASONS: Final[dict[int, str]] = {
    year: str(year) for year in range(2024, 2036)
}


def _resolve_reports_dir() -> Path:
    """Resolve the local reports directory from settings or environment override."""
    override = os.environ.get("F1_API_REPORTS_DIR")
    if override:
        return Path(override).resolve()
    return get_settings().reports_dir.resolve()


@lru_cache(maxsize=32)
def _load_gold_json(
    artifact_prefix: str,
    season: int,
    base_url: str,
    reports_dir: str,
) -> list[dict[str, Any]]:
    """Load a published Gold JSON list artifact from cloud storage or local disk.

    Args:
        artifact_prefix: Allowlisted filename prefix (e.g., ``circuit_dna``).
        season: Allowlisted season year (``2024``..``2035``).
        base_url: Optional HTTPS ``F1_DASHBOARD_DATA_BASE_URL`` for cloud reads.
        reports_dir: Local fallback reports directory path.

    Returns:
        List of JSON row dictionaries (empty list when artifact is unavailable).
    """
    safe_prefix = _ALLOWED_ARTIFACTS.get(artifact_prefix)
    safe_season = _ALLOWED_SEASONS.get(season)
    if safe_prefix is None or safe_season is None:
        return []

    filename = f"{safe_prefix}_{safe_season}.json"

    if base_url.startswith("https://"):
        url = f"{base_url.rstrip('/')}/{filename}"
        try:
            resp = httpx.get(
                url,
                headers={"Cache-Control": "no-cache"},
                timeout=10.0,
            )
            resp.raise_for_status()
            parsed = resp.json()
            if isinstance(parsed, list):
                return [row for row in parsed if isinstance(row, dict)]
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning(
                "Cloud Gold artifact fetch failed for %s: %s",
                safe_prefix,
                type(exc).__name__,
            )

    base_dir = Path(reports_dir).resolve()
    local_path = (base_dir / safe_season / filename).resolve()
    if not local_path.is_relative_to(base_dir) or not local_path.is_file():
        return []
    try:
        parsed = json.loads(local_path.read_text(encoding="utf-8"))
        if isinstance(parsed, list):
            return [row for row in parsed if isinstance(row, dict)]
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning(
            "Local Gold artifact read failed for %s: %s",
            safe_prefix,
            type(exc).__name__,
        )
    return []


def clear_history_cache() -> None:
    """Clear the in-memory LRU cache for Gold artifacts (used in tests/refresh)."""
    _load_gold_json.cache_clear()


def _get_gold_rows(artifact_prefix: str, season: int) -> list[dict[str, Any]]:
    """Load Gold rows using current runtime configuration."""
    base_url = os.environ.get("F1_DASHBOARD_DATA_BASE_URL", "").strip()
    reports_dir = str(_resolve_reports_dir())
    return _load_gold_json(artifact_prefix, season, base_url, reports_dir)


# ── REST Endpoints ────────────────────────────────────────────────────────────


@router.get("/circuits/{circuit_id}/dna", response_model=CircuitDnaResponse)
async def get_circuit_dna(
    circuit_id: str,
    season: Annotated[int, Query(ge=2024, le=2035)] = 2026,
) -> CircuitDnaResponse:
    """Return Circuit DNA metrics and geo coordinates for a circuit."""
    needle = circuit_id.strip().lower()
    rows = _get_gold_rows("circuit_dna", season)
    match = next(
        (r for r in rows if str(r.get("circuit_id", "")).strip().lower() == needle),
        None,
    )
    if match is None:
        raise HTTPException(
            status_code=404,
            detail=f"Circuit DNA not found for circuit_id='{circuit_id}' ({season}).",
        )
    return CircuitDnaResponse.model_validate(match)


@router.get("/drivers/{driver_id}/career", response_model=DriverCareerResponse)
async def get_driver_career(
    driver_id: str,
    circuit_id: Annotated[str | None, Query()] = None,
    session_type: Annotated[SessionTypeFilter, Query()] = "ALL",
    season: Annotated[int, Query(ge=2024, le=2035)] = 2026,
) -> DriverCareerResponse:
    """Return driver career track record (matchable by driver_id or 3-letter code)."""
    needle = driver_id.strip().lower()
    history_rows = _get_gold_rows("driver_circuit_history", season)
    driver_rows = [
        r
        for r in history_rows
        if str(r.get("driver_id", "")).strip().lower() == needle
        or str(r.get("driver_code", "")).strip().lower() == needle
    ]
    if not driver_rows:
        raise HTTPException(
            status_code=404,
            detail=f"No historical career data found for driver='{driver_id}'.",
        )

    canonical_id = str(driver_rows[0]["driver_id"])
    canonical_code = str(driver_rows[0]["driver_code"])
    canonical_name = str(driver_rows[0]["driver_name"])

    filtered = driver_rows
    if circuit_id:
        circuit_needle = circuit_id.strip().lower()
        filtered = [
            r
            for r in filtered
            if str(r.get("circuit_id", "")).strip().lower() == circuit_needle
        ]
    if session_type == "SPRINT":
        filtered = [r for r in filtered if int(r.get("sprint_starts") or 0) > 0]

    records = [DriverCircuitRecord.model_validate(r) for r in filtered]
    records.sort(key=lambda rec: (-rec.wins, -rec.podiums, -rec.starts, rec.circuit_id))

    if session_type == "SPRINT":
        total_starts = sum(r.sprint_starts for r in records)
        total_wins = sum(r.sprint_wins for r in records)
        total_podiums = 0
        total_poles = 0
    else:
        total_starts = sum(r.starts for r in records)
        total_wins = sum(r.wins for r in records)
        total_podiums = sum(r.podiums for r in records)
        total_poles = sum(r.poles for r in records)

    sprint_rows = _get_gold_rows("sprint_vs_race", season)
    sprint_match = next(
        (
            r
            for r in sprint_rows
            if str(r.get("entity_type", "")).lower() == "driver"
            and (
                str(r.get("entity_id", "")).strip().lower() == canonical_id.lower()
                or str(r.get("entity_code", "")).strip().lower()
                == canonical_code.lower()
            )
        ),
        None,
    )
    sprint_split = (
        DriverSprintSplit.model_validate(sprint_match)
        if sprint_match is not None
        else None
    )

    return DriverCareerResponse(
        driver_id=canonical_id,
        driver_code=canonical_code,
        driver_name=canonical_name,
        session_type=session_type,
        circuit_filter=circuit_id,
        total_starts=total_starts,
        total_wins=total_wins,
        total_podiums=total_podiums,
        total_poles=total_poles,
        sprint_split=sprint_split,
        circuits=records,
    )


@router.get(
    "/constructors/{constructor_id}/reliability",
    response_model=ConstructorReliabilityResponse,
)
async def get_constructor_reliability(
    constructor_id: str,
    season: Annotated[int, Query(ge=2024, le=2035)] = 2026,
) -> ConstructorReliabilityResponse:
    """Return constructor reliability, DNF rate, sprint points, and region."""
    needle = constructor_id.strip().lower()
    rows = _get_gold_rows("constructor_reliability", season)
    match = next(
        (
            r
            for r in rows
            if str(r.get("constructor_id", "")).strip().lower() == needle
            or str(r.get("constructor_name", "")).strip().lower() == needle
        ),
        None,
    )
    if match is None:
        raise HTTPException(
            status_code=404,
            detail=f"Constructor reliability not found for '{constructor_id}'.",
        )
    return ConstructorReliabilityResponse.model_validate(match)
