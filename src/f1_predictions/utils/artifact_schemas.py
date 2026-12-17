"""Schema validation contracts for exported dashboard artifacts.

Combines **Pandera** (for tabular CSV files such as ``predictions.csv``) and
**Pydantic v2** (for nested JSON artifacts) to prevent malformed payloads from
being uploaded to object storage and breaking Next.js ``next build``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import pandera.pandas as pa
from pydantic import BaseModel, Field

from f1_predictions.utils.logging_setup import get_logger

logger = get_logger(__name__)

# ── Pandera tabular schema for predictions.csv ────────────────────────────────

PREDICTIONS_CSV_SCHEMA = pa.DataFrameSchema(
    columns={
        "Driver": pa.Column(str, pa.Check.str_length(min_value=2, max_value=5)),
        "Team": pa.Column(str, pa.Check.str_length(min_value=1), required=False),
        "predicted_laptime_xgb_s": pa.Column(
            float, pa.Check.greater_than(0.0), coerce=True, required=False
        ),
    },
    strict=False,
)


# ── Pydantic v2 contracts for published JSON artifacts ────────────────────────


class ActualResultRow(BaseModel):
    """Single classified driver row in ``actual_results_round_N.json``."""

    driver: str = Field(min_length=1)
    position: int | None = None
    team: str = ""


class ActualResultsPayload(BaseModel):
    """Contract for ``actual_results_round_N.json``."""

    results: list[ActualResultRow] = Field(min_length=1)


class GapDriverPayload(BaseModel):
    """Single driver gap series in ``gap_to_leader_round_N.json``."""

    driver: str = Field(min_length=1)
    gaps_s: dict[str, float]


class GapToLeaderPayload(BaseModel):
    """Contract for ``gap_to_leader_round_N.json``."""

    event: str
    year: int
    total_laps: int = Field(ge=0)
    drivers: list[GapDriverPayload]


class PitStopTeamPayload(BaseModel):
    """Team pit-stop summary in ``pit_stops_round_N.json``."""

    team: str
    stops: list[dict[str, Any]]


class PitStopsPayload(BaseModel):
    """Contract for ``pit_stops_round_N.json``."""

    event: str
    year: int
    teams: list[PitStopTeamPayload]


class ChampionshipStandingsPayload(BaseModel):
    """Contract for ``championship_standings_round_N.json``."""

    event: str
    year: int
    round: int = Field(ge=1)
    drivers: list[dict[str, Any]]
    constructors: list[dict[str, Any]]


class TelemetryTrackPayload(BaseModel):
    """Contract for ``telemetry_track_round_N.json``."""

    event: str
    year: int
    round: int = Field(ge=1)
    track_source: str
    track_points: list[dict[str, Any]]
    drivers: list[dict[str, Any]]


class AccuracyRoundRow(BaseModel):
    """Single round entry in ``model_accuracy_history.json``."""

    round: int = Field(ge=1)
    event: str
    regime: str | None = Field(
        default=None, pattern="^(dry_green|safety_car|wet_mixed)$"
    )
    spearman_rho: float = Field(ge=-1.0, le=1.0)
    podium_accuracy_pct: float = Field(ge=0.0, le=100.0)
    top10_accuracy_pct: float = Field(ge=0.0, le=100.0)
    winner_correct: bool


class ModelAccuracyHistoryPayload(BaseModel):
    """Contract for ``model_accuracy_history.json``."""

    year: int
    rounds: list[AccuracyRoundRow]
    summary: dict[str, Any] = Field(default_factory=dict)
    by_regime: dict[str, dict[str, Any]] = Field(default_factory=dict)


class MonteCarloStrategyOption(BaseModel):
    """Single candidate strategy evaluated under paired CRN Monte Carlo."""

    strategy_id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    win_probability_pct: float = Field(ge=0.0, le=100.0)
    mean_race_time_s: float = Field(gt=0.0)
    delta_vs_best_s: float
    ci95_vs_best_s: list[float] = Field(min_length=2, max_length=2)
    dnf_rate_pct: float = Field(ge=0.0, le=100.0)
    fia_compliance_pct: float = Field(ge=0.0, le=100.0)
    avg_pit_stops: float = Field(ge=0.0)
    sc_vsc_stop_share_pct: float = Field(ge=0.0, le=100.0)


class MonteCarloStrategyBlock(BaseModel):
    """Optional CRN stochastic strategy distribution embedded in tyre summaries."""

    n_simulations: int = Field(ge=1)
    optimal_strategy_id: str = Field(min_length=1)
    optimal_strategy_label: str = Field(min_length=1)
    pit_loss_green_s: float = Field(gt=0.0)
    pit_loss_sc_s: float = Field(gt=0.0)
    pit_loss_vsc_s: float = Field(gt=0.0)
    sc_pit_savings_s: float = Field(ge=0.0)
    best_vs_runner_up_ci95_s: list[float] = Field(min_length=2, max_length=2)
    regime_distribution_pct: dict[str, float] = Field(default_factory=dict)
    options: list[MonteCarloStrategyOption] = Field(min_length=1)


class TyreIntelligencePayload(BaseModel):
    """Contract for ``(predicted_)tyre_intelligence_round_N.json``."""

    gp: str = Field(min_length=1)
    year: int
    total_laps: int = Field(default=57, ge=1)
    winning_strategy: str
    avg_pit_stop: str
    proven_strategy_insight: str
    drivers: list[dict[str, Any]]
    monte_carlo: MonteCarloStrategyBlock | None = None


class CircuitDnaArtifactRow(BaseModel):
    """Single round entry in ``circuit_dna_<season>.json``."""

    round: int = Field(ge=1)
    event_name: str = Field(min_length=1)
    circuit_id: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    has_history: bool = False


class DriverCircuitHistoryRow(BaseModel):
    """Single track-record row in ``driver_circuit_history_<season>.json``."""

    circuit_id: str = Field(min_length=1)
    driver_id: str = Field(min_length=1)
    driver_code: str = Field(min_length=2, max_length=5)
    starts: int = Field(ge=0)
    wins: int = Field(ge=0)
    podiums: int = Field(ge=0)


class SprintVsRaceRow(BaseModel):
    """Single entity entry in ``sprint_vs_race_<season>.json``."""

    entity_type: str = Field(pattern="^(driver|constructor)$")
    entity_id: str = Field(min_length=1)
    entity_code: str = Field(min_length=2, max_length=5)
    sprint_starts: int = Field(ge=0)
    race_points: float = Field(ge=0.0)
    sprint_points: float = Field(ge=0.0)


class ConstructorReliabilityRow(BaseModel):
    """Single constructor entry in ``constructor_reliability_<season>.json``."""

    constructor_id: str = Field(min_length=1)
    constructor_name: str = Field(min_length=1)
    total_entries: int = Field(ge=0)
    career_dnf_rate: float = Field(ge=0.0, le=1.0)


class OvertakesDriverRow(BaseModel):
    """Per-driver overtaking summary in ``overtakes_round_N.json``."""

    driver: str = Field(min_length=1)
    team: str
    color: str
    overtakes_made: int = Field(ge=0)
    times_overtaken: int = Field(ge=0)
    net_overtakes: int


class OvertakeDuelRow(BaseModel):
    """Head-to-head overtaking duel in ``overtakes_round_N.json``."""

    attacker: str = Field(min_length=1)
    defender: str = Field(min_length=1)
    passes: int = Field(ge=1)


class OvertakesPayload(BaseModel):
    """Contract for ``overtakes_round_N.json``."""

    event: str
    year: int
    round: int = Field(ge=1)
    total_overtakes: int = Field(ge=0)
    drivers: list[OvertakesDriverRow]
    top_duels: list[OvertakeDuelRow] = Field(default_factory=list)


class TeamRadioClipRow(BaseModel):
    """Single pit-wall audio clip in ``team_radio_round_N.json``."""

    driver: str = Field(min_length=1)
    full_name: str = ""
    team: str
    color: str
    date: str = Field(min_length=1)
    lap: int | None = None
    recording_url: str = Field(pattern=r"^https://livetiming\.formula1\.com/.+\.mp3$")


class TeamRadioPayload(BaseModel):
    """Contract for ``team_radio_round_N.json``."""

    event: str
    year: int
    round: int = Field(ge=1)
    clip_count: int = Field(ge=0)
    clips: list[TeamRadioClipRow]


class DriverStandingRow(BaseModel):
    """Contract for one row in ``driver_standings_<season>.json``."""

    season: int = Field(ge=1950)
    standing: int = Field(ge=1)
    driver_id: str = Field(min_length=1)
    full_name: str = Field(min_length=1)
    nationality: str = ""
    driver_region: str = ""
    primary_constructor_id: str | None = None
    primary_constructor_name: str | None = None
    gp_starts: int = Field(ge=0)
    gp_wins: int = Field(ge=0)
    gp_podiums: int = Field(ge=0)
    gp_poles: int = Field(ge=0)
    sprint_starts: int = Field(ge=0)
    sprint_wins: int = Field(ge=0)
    sprint_podiums: int = Field(ge=0)
    total_points: float = Field(ge=0.0)
    points_share_pct: float = Field(ge=0.0)
    gap_to_champion: float = Field(ge=0.0)
    is_champion: bool


class ConstructorStandingRow(BaseModel):
    """Contract for one row in ``constructor_standings_<season>.json``."""

    season: int = Field(ge=1950)
    standing: int = Field(ge=1)
    constructor_id: str = Field(min_length=1)
    constructor_name: str = Field(min_length=1)
    nationality: str = ""
    constructor_region: str = ""
    gp_entries: int = Field(ge=0)
    gp_wins: int = Field(ge=0)
    gp_podiums: int = Field(ge=0)
    gp_poles: int = Field(ge=0)
    sprint_points: float = Field(ge=0.0)
    total_points: float = Field(ge=0.0)
    reliability_finish_rate_pct: float = Field(ge=0.0, le=100.0)
    points_share_pct: float = Field(ge=0.0)
    gap_to_champion: float = Field(ge=0.0)
    is_champion: bool


class DriverDominanceRow(BaseModel):
    """Contract for one row in ``driver_dominance_<season>.json``."""

    driver_id: str = Field(min_length=1)
    full_name: str = Field(min_length=1)
    nationality: str = ""
    driver_region: str = ""
    first_season: int = Field(ge=1950)
    last_season: int = Field(ge=1950)
    seasons_active: int = Field(ge=1)
    gp_starts: int = Field(ge=0)
    total_championships: int = Field(ge=0)
    gp_wins: int = Field(ge=0)
    gp_podiums: int = Field(ge=0)
    gp_poles: int = Field(ge=0)
    sprint_wins: int = Field(ge=0)
    career_points: float = Field(ge=0.0)
    win_rate_pct: float = Field(ge=0.0, le=100.0)
    podium_rate_pct: float = Field(ge=0.0, le=100.0)
    titles_per_season_pct: float = Field(ge=0.0, le=100.0)
    greatness_score: int = Field(ge=0)
    era_adjusted_dominance_index: float = Field(ge=0.0)


class ConstructorDominanceRow(BaseModel):
    """Contract for one row in ``constructor_dominance_<season>.json``."""

    constructor_id: str = Field(min_length=1)
    constructor_name: str = Field(min_length=1)
    nationality: str = ""
    constructor_region: str = ""
    first_season: int = Field(ge=1950)
    last_season: int = Field(ge=1950)
    seasons_active: int = Field(ge=1)
    gp_entries: int = Field(ge=0)
    total_championships: int = Field(ge=0)
    gp_wins: int = Field(ge=0)
    gp_podiums: int = Field(ge=0)
    gp_poles: int = Field(ge=0)
    career_points: float = Field(ge=0.0)
    reliability_finish_rate_pct: float = Field(ge=0.0, le=100.0)
    win_rate_pct: float = Field(ge=0.0, le=100.0)
    podium_rate_pct: float = Field(ge=0.0, le=100.0)
    greatness_score: int = Field(ge=0)
    era_adjusted_dominance_index: float = Field(ge=0.0)


def validate_artifact_file(path: Path) -> None:
    """Validate a dashboard artifact file before uploading to S3/R2.

    Args:
        path: Local path to the artifact file.

    Raises:
        ValueError: If the file fails JSON/CSV parsing or schema validation.
    """
    name = path.name
    if name == "predictions.csv":
        df = pd.read_csv(path)
        PREDICTIONS_CSV_SCHEMA.validate(df)
        return

    if not name.endswith(".json"):
        return

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        msg = f"Invalid JSON in {path}: {exc}"
        raise ValueError(msg) from exc

    if name.startswith("actual_results_round_"):
        normalized = {"results": payload} if isinstance(payload, list) else payload
        ActualResultsPayload.model_validate(normalized)
    elif name.startswith("gap_to_leader_round_"):
        GapToLeaderPayload.model_validate(payload)
    elif name.startswith("pit_stops_round_"):
        PitStopsPayload.model_validate(payload)
    elif name.startswith("championship_standings_round_"):
        ChampionshipStandingsPayload.model_validate(payload)
    elif name.startswith("telemetry_track_round_"):
        TelemetryTrackPayload.model_validate(payload)
    elif name.startswith("overtakes_round_"):
        OvertakesPayload.model_validate(payload)
    elif name.startswith("team_radio_round_"):
        TeamRadioPayload.model_validate(payload)
    elif name == "model_accuracy_history.json":
        ModelAccuracyHistoryPayload.model_validate(payload)
    elif name.startswith(
        ("tyre_intelligence_round_", "predicted_tyre_intelligence_round_")
    ):
        if isinstance(payload, dict) and payload:
            TyreIntelligencePayload.model_validate(payload)
    elif name.startswith("circuit_dna_"):
        if not isinstance(payload, list):
            raise ValueError(f"{path}: expected list for circuit_dna artifact")
        for row in payload:
            CircuitDnaArtifactRow.model_validate(row)
    elif name.startswith("driver_circuit_history_"):
        if not isinstance(payload, list):
            raise ValueError(
                f"{path}: expected list for driver_circuit_history artifact"
            )
        for row in payload:
            DriverCircuitHistoryRow.model_validate(row)
    elif name.startswith("sprint_vs_race_"):
        if not isinstance(payload, list):
            raise ValueError(f"{path}: expected list for sprint_vs_race artifact")
        for row in payload:
            SprintVsRaceRow.model_validate(row)
    elif name.startswith("constructor_reliability_"):
        if not isinstance(payload, list):
            raise ValueError(
                f"{path}: expected list for constructor_reliability artifact"
            )
        for row in payload:
            ConstructorReliabilityRow.model_validate(row)
    elif name.startswith("driver_standings_"):
        if not isinstance(payload, list):
            raise ValueError(f"{path}: expected list for driver_standings artifact")
        for row in payload:
            DriverStandingRow.model_validate(row)
    elif name.startswith("constructor_standings_"):
        if not isinstance(payload, list):
            raise ValueError(
                f"{path}: expected list for constructor_standings artifact"
            )
        for row in payload:
            ConstructorStandingRow.model_validate(row)
    elif name.startswith("driver_dominance_"):
        if not isinstance(payload, list):
            raise ValueError(f"{path}: expected list for driver_dominance artifact")
        for row in payload:
            DriverDominanceRow.model_validate(row)
    elif name.startswith("constructor_dominance_"):
        if not isinstance(payload, list):
            raise ValueError(
                f"{path}: expected list for constructor_dominance artifact"
            )
        for row in payload:
            ConstructorDominanceRow.model_validate(row)
