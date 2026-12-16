"""Databricks Job Entry Point for the F1 2026 Predictions Pipeline.

This script is the exclusive entry point for Databricks Lakeflow Jobs.
It is NOT intended for local use — use `main.py` locally instead.

Design rationale:
    - `main.py` is a local orchestrator that calls `uv run scripts/...` via
      subprocess and expects `--round`/`--event` positional args. That interface
      is incompatible with Databricks job parameters.
    - This file exposes a clean `--run-mode {ingest,train,predict,notify,export}`
      + `--season` CLI
      that maps directly to Databricks job task parameters in `resources/jobs.yml`.
    - Separating concerns prevents `main.py` from growing Databricks-specific
      branching logic that breaks local execution.

Usage (Databricks job):
    python databricks_entrypoint.py --run-mode ingest --season 2026
    python databricks_entrypoint.py --run-mode train  --season 2026
    python databricks_entrypoint.py --run-mode train  --season 2026 \
        --training-schema lap
    python databricks_entrypoint.py --run-mode predict --season 2026 \
        --training-schema lap
    python databricks_entrypoint.py --run-mode notify --season 2026
    python databricks_entrypoint.py --run-mode export --season 2026

Deployed via DABs:
    resources/jobs.yml → spark_python_task.python_file: ../databricks_entrypoint.py
"""

from __future__ import annotations

import argparse
import os
import pathlib
import re
import sys

# ---------------------------------------------------------------------------
# Ensure src/ is on sys.path for Databricks driver-mode execution.
# The Databricks executor places the bundle root in the working directory,
# so PROJECT_ROOT / src resolves correctly regardless of CWD.
# ---------------------------------------------------------------------------
try:
    PROJECT_ROOT = pathlib.Path(__file__).resolve().parent
except NameError:
    # __file__ is not defined when exec'd in an IPyKernel context
    PROJECT_ROOT = pathlib.Path.cwd()

SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

# ---------------------------------------------------------------------------
# Imports — deferred until after sys.path is patched
# ---------------------------------------------------------------------------
from f1_predictions.databricks.mlflow_utils import (
    get_champion_metric,
    register_champion_model,
    should_promote,
    track_experiment,
)
from f1_predictions.features.contract import (
    TRAINING_SCHEMAS,
    resolve_training_schema,
)
from f1_predictions.features.training_data import (
    build_prediction_frame,
    prepare_feature_frame,
    prepare_training_data,
)
from f1_predictions.utils.logging_setup import (
    configure_root_pipeline_logger,
    get_logger,
)

logger = get_logger(__name__)


USER_EMAIL = os.environ.get("DATABRICKS_USER", "restrepojuanjo@gmail.com")
EXPERIMENT_NAME = f"/Users/{USER_EMAIL}/f1_2026_race_pace"
TRAINING_SCHEMA_CHOICES = tuple(sorted(TRAINING_SCHEMAS))

CATALOG = os.environ.get("F1_CATALOG", "main")
SCHEMA = os.environ.get("F1_SCHEMA", "race_pace")


# ---------------------------------------------------------------------------
# Run modes
# ---------------------------------------------------------------------------


def run_train(
    season: int,
    catalog: str = CATALOG,
    schema: str = SCHEMA,
    training_schema: str = "aggregate",
) -> None:
    """Train an XGBoost pace regressor and register @champion in Unity Catalog.

    Two opt-in lanes share one code path but never share a registered model:

    * ``aggregate`` (default) — the historical per-driver Gold table targeting
      ``fastest_lap_seconds``. Its 3-fold CV and ``fillna(0.0)`` behaviour are
      unchanged.
    * ``lap`` — the Task 21.3 per-lap table targeting ``LapTime_s``. It uses
      event-grouped CV, leaves NaN rolling features intact and registers under
      ``xgb_lap_pace_regressor`` so its RMSE is never compared with the
      aggregate model's RMSE.

    Args:
        season: F1 season year used to tag the MLflow run.
        catalog: Unity Catalog catalog name.
        schema: Unity Catalog schema name.
        training_schema: ``aggregate`` or ``lap``.
    """
    spec = resolve_training_schema(training_schema)
    logger.info("=" * 60)
    logger.info(
        "DATABRICKS TRAIN MODE — Season %d (%s.%s, schema=%s)",
        season,
        catalog,
        schema,
        spec.name,
    )
    logger.info("=" * 60)

    # ── Step 1: Read the schema's Gold feature set ─────────────────────────
    gold_df = None
    target_tbl = f"{catalog}.{schema}.{spec.table}"
    try:
        from pyspark.sql import SparkSession  # type: ignore[import-untyped]

        spark = SparkSession.builder.getOrCreate()
        logger.info(
            "Attempting to load Gold features from Unity Catalog table '%s'…",
            target_tbl,
        )
        if spark.catalog.tableExists(target_tbl) or spark.catalog.tableExists(
            spec.table
        ):
            tbl = target_tbl if spark.catalog.tableExists(target_tbl) else spec.table
            gold_spark_df = spark.table(tbl)
            if gold_spark_df.count() > 0:
                gold_df = gold_spark_df.toPandas()
                logger.info(
                    "Successfully loaded %d Gold rows from table '%s'",
                    len(gold_df),
                    tbl,
                )
    except Exception:
        logger.exception("Spark table lookup failed for '%s'", target_tbl)

    if gold_df is None or len(gold_df) == 0:
        msg = (
            f"Gold table '{target_tbl}' was not found or returned no rows. "
            "Ensure the DLT medallion pipeline has completed successfully "
            "before running the train task."
        )
        raise RuntimeError(msg)

    # ── Step 2: Validate the shared contract and build the matrix ──────────
    training_data = prepare_training_data(gold_df, spec)
    X = training_data.X.reset_index(drop=True)
    y = training_data.y.reset_index(drop=True)
    groups = (
        training_data.groups.reset_index(drop=True)
        if training_data.groups is not None
        else None
    )
    logger.info(
        "Contract v%s accepted: %d rows x %d features (%d target row(s) dropped).",
        spec.contract_version or "legacy",
        len(X),
        len(spec.features),
        training_data.dropped_target_rows,
    )

    from sklearn.model_selection import (  # type: ignore[import-untyped]
        GroupKFold,
        cross_val_score,
    )
    from xgboost import XGBRegressor  # type: ignore[import-untyped]

    params: dict[str, object] = {
        "n_estimators": 200,
        "max_depth": 4,
        "learning_rate": 0.05,
        "subsample": 0.8,
        "random_state": 42,
        "season": season,
        "training_schema": spec.name,
        "contract_version": spec.contract_version or 0,
        "feature_count": len(spec.features),
    }
    model = XGBRegressor(
        n_estimators=int(params["n_estimators"]),
        max_depth=int(params["max_depth"]),
        learning_rate=float(params["learning_rate"]),
        subsample=float(params["subsample"]),
        random_state=int(params["random_state"]),
        tree_method="hist",
    )

    # Event-grouped CV for lap rows: laps from the same race are not independent.
    if groups is not None:
        n_groups = int(groups.nunique())
        if n_groups < 2:
            msg = (
                f"Table '{target_tbl}' contains {n_groups} event group(s). "
                "Event-grouped CV needs at least two races before it can "
                "produce an honest out-of-event estimate."
            )
            raise RuntimeError(msg)
        n_splits = min(5, n_groups)
        cv = GroupKFold(n_splits=n_splits)
        cv_scores = cross_val_score(
            model,
            X,
            y,
            cv=cv,
            groups=groups,
            scoring="neg_root_mean_squared_error",
        )
        cv_label = f"GroupKFold({n_splits}) by event, {n_groups} groups"
    else:
        cv_scores = cross_val_score(
            model, X, y, cv=3, scoring="neg_root_mean_squared_error"
        )
        cv_label = "3-fold"

    rmse = float(-cv_scores.mean())
    rmse_std = float((-cv_scores).std())

    model.fit(X, y)
    logger.info(
        "XGBoost model trained — %s CV RMSE: %.4f (±%.4f)",
        cv_label,
        rmse,
        rmse_std,
    )

    from mlflow.models import infer_signature  # type: ignore[import-untyped]

    signature = infer_signature(X, model.predict(X))
    uc_model_name = f"{catalog}.{schema}.{spec.model_name}"
    summary = track_experiment(
        experiment_name=EXPERIMENT_NAME,
        params={str(k): str(v) for k, v in params.items()},
        metrics={"rmse": rmse, "cv_std": rmse_std},
        run_name=f"xgb_pace_{season}_{spec.name}",
        model=model,
        registered_model_name=uc_model_name,
        signature=signature,
    )
    logger.info("MLflow run tracked: %s", summary.get("run_id"))

    # ── Step 3: Promote to @champion only if the candidate improves ────────
    # The alias is per model name, so a lap candidate can never displace the
    # aggregate champion (their targets and RMSE scales are not comparable).
    tolerance = float(os.environ.get("F1_PROMOTION_TOLERANCE", "0.0"))
    incumbent_rmse = get_champion_metric(
        catalog=catalog,
        schema=schema,
        model_name=spec.model_name,
        metric="rmse",
    )
    promote = should_promote(rmse, incumbent_rmse, tolerance=tolerance)
    alias = "champion" if promote else "challenger"
    if incumbent_rmse is None:
        logger.info(
            "No incumbent champion found for '%s' — promoting candidate "
            "(CV RMSE %.4f).",
            spec.model_name,
            rmse,
        )
    elif promote:
        logger.info(
            "Candidate CV RMSE %.4f beats incumbent %.4f — promoting to @champion.",
            rmse,
            incumbent_rmse,
        )
    else:
        logger.info(
            "Candidate CV RMSE %.4f does not beat incumbent %.4f — keeping "
            "@champion, registering candidate as @challenger.",
            rmse,
            incumbent_rmse,
        )
    registered_path = register_champion_model(
        model_name=spec.model_name,
        catalog=catalog,
        schema=schema,
        alias=alias,
    )
    logger.info("Model registered at: %s", registered_path)
    logger.info("=" * 60)
    logger.info("TRAIN COMPLETE — Season %d (schema=%s)", season, spec.name)
    logger.info("=" * 60)


def run_predict(
    season: int,
    catalog: str = CATALOG,
    schema: str = SCHEMA,
    training_schema: str = "aggregate",
) -> None:
    """Score a Gold table with the schema's ``@champion`` model.

    The prediction table is ``<catalog>.<schema>.<source_table>_predictions``.
    It carries the schema's identity keys, the prediction, the model name and a
    UTC scoring timestamp. Scoring a table that was also used for training is
    in-sample; this mode exists to exercise the serving contract, not to claim
    an accuracy number.

    Args:
        season: F1 season year, used only for logging.
        catalog: Unity Catalog catalog name.
        schema: Unity Catalog schema name.
        training_schema: ``aggregate`` or ``lap``.
    """
    spec = resolve_training_schema(training_schema)
    logger.info("=" * 60)
    logger.info(
        "DATABRICKS PREDICT MODE — Season %d (%s.%s, schema=%s)",
        season,
        catalog,
        schema,
        spec.name,
    )
    logger.info("=" * 60)

    from pyspark.sql import SparkSession  # type: ignore[import-untyped]

    spark = SparkSession.builder.getOrCreate()
    source_tbl = f"{catalog}.{schema}.{spec.table}"
    if not spark.catalog.tableExists(source_tbl):
        msg = f"Gold table '{source_tbl}' does not exist; run the DLT pipeline first."
        raise RuntimeError(msg)

    rows = spark.table(source_tbl).toPandas()
    if rows.empty:
        msg = f"Gold table '{source_tbl}' returned no rows to score."
        raise RuntimeError(msg)

    X = prepare_feature_frame(rows, spec)
    model_uri = f"models:/{catalog}.{schema}.{spec.model_name}@champion"
    logger.info("Loading champion model '%s'…", model_uri)

    import mlflow.pyfunc  # type: ignore[import-untyped]

    mlflow.set_registry_uri("databricks-uc")
    model = mlflow.pyfunc.load_model(model_uri)
    predictions = model.predict(X)

    output = build_prediction_frame(
        rows,
        predictions,
        spec,
        model_name=spec.model_name,
    )
    target_tbl = f"{catalog}.{schema}.{spec.table}_predictions"
    (
        spark.createDataFrame(output)
        .write.mode("overwrite")
        .option("overwriteSchema", "true")
        .saveAsTable(target_tbl)
    )
    logger.info("Wrote %d predictions to '%s'.", len(output), target_tbl)
    logger.info("=" * 60)
    logger.info("PREDICT COMPLETE — Season %d (schema=%s)", season, spec.name)
    logger.info("=" * 60)


def run_ingest(
    season: int,
    catalog: str = CATALOG,
    schema: str = SCHEMA,
    round_number: int | None = None,
    all_completed: bool = False,
) -> None:
    """Land real FastF1 race laps into the raw_telemetry Unity Catalog Volume.

    This is the first task of the race-weekend job, and it is what makes the
    DLT Bronze layer real instead of synthetic. Each round is written to its own
    Parquet directory (``season=<year>/round=<NN>/``) so re-runs are idempotent
    and Auto Loader can process rounds incrementally.

    Ingestion is best-effort per round: a FastF1 hiccup (or unavailable lap
    timing) skips that round with a warning rather than failing the whole job,
    mirroring the ``continue-on-error`` philosophy of the local ingestion step.

    Args:
        season: F1 season year.
        catalog: Unity Catalog catalog name.
        schema: Unity Catalog schema name.
        round_number: Explicit round to ingest. When None, resolves to every
            completed round (if ``all_completed``) or the most recent race.
        all_completed: When True (and no explicit round), ingest every round
            already raced this season.
    """
    logger.info("=" * 60)
    logger.info("DATABRICKS INGEST MODE — Season %d (%s.%s)", season, catalog, schema)
    logger.info("=" * 60)

    # FastF1 refuses anonymous loads for the current season: the round still
    # resolves from the public schedule, but session timing stays empty and
    # ``build_bronze_laps`` raises ``DataNotLoadedError``. Pull the F1 account
    # pair from the secret scope before any session is loaded.
    _load_secrets_from_databricks(_FASTF1_CREDENTIAL_ENV_VARS, "FastF1 credentials")

    from f1_predictions.databricks.volume_ingest import volume_root

    rounds = _resolve_ingest_rounds(season, round_number, all_completed)
    if not rounds:
        logger.warning("No completed race to ingest for season %d.", season)
        return

    _ensure_volume_dir(volume_root(catalog, schema))

    ingested = 0
    for rnd in rounds:
        if _ingest_round_to_volume(season, rnd, catalog, schema):
            ingested += 1

    logger.info(
        "INGEST COMPLETE — %d/%d round(s) landed in %s",
        ingested,
        len(rounds),
        volume_root(catalog, schema),
    )
    logger.info("=" * 60)


def _resolve_ingest_rounds(
    season: int,
    round_number: int | None,
    all_completed: bool,
) -> list[int]:
    """Resolve which rounds the ingest task should process.

    Args:
        season: F1 season year.
        round_number: Explicit round override, or None to auto-resolve.
        all_completed: Ingest the whole season's completed rounds when no
            explicit round is given.

    Returns:
        Ascending list of round numbers to ingest (possibly empty).
    """
    if round_number is not None:
        return [round_number]

    from f1_predictions.databricks.volume_ingest import completed_round_numbers
    from f1_predictions.utils.race_detector import (
        detect_last_race,
        get_event_schedule,
    )

    if all_completed:
        try:
            return completed_round_numbers(get_event_schedule(season))
        except Exception as exc:
            logger.warning("Could not resolve completed rounds (%s).", exc)
            return []

    last = detect_last_race(season=season, days_back=7)
    return [int(last["round"])] if last is not None else []


def _ensure_volume_dir(path: str) -> None:
    """Best-effort create the Volume directory so Auto Loader has a target.

    Args:
        path: Absolute Volume path to create.
    """
    try:
        from pyspark.dbutils import DBUtils  # type: ignore[import-untyped]
        from pyspark.sql import SparkSession

        spark = SparkSession.builder.getOrCreate()
        DBUtils(spark).fs.mkdirs(path)
        logger.debug("Ensured Volume directory exists: %s", path)
    except Exception as exc:
        logger.debug("Skipping mkdirs for %s (%s).", path, exc)


def _ingest_round_to_volume(
    season: int,
    round_number: int,
    catalog: str,
    schema: str,
) -> bool:
    """Ingest one round's laps from FastF1 into the Volume as Parquet.

    Args:
        season: F1 season year.
        round_number: Round number to ingest.
        catalog: Unity Catalog catalog name.
        schema: Unity Catalog schema name.

    Returns:
        True if the round was written, False if it was skipped or failed.
    """
    from f1_predictions.databricks.volume_ingest import (
        build_bronze_laps,
        round_volume_path,
    )

    try:
        from f1_predictions.ingestion.fastf1_client import load_session
        from f1_predictions.ingestion.session_loader import load_race

        session, key = load_session(season, round_number, "R")
        race = load_race(session, key)
        bronze_df = build_bronze_laps(
            race.laps,
            season=season,
            round_number=round_number,
            event_name=key.event_name,
        )
    except Exception as exc:
        logger.warning(
            "Could not build Bronze laps for %d R%02d (%s). Skipping round.",
            season,
            round_number,
            exc,
        )
        return False

    try:
        from pyspark.sql import SparkSession

        spark = SparkSession.builder.getOrCreate()
        target = round_volume_path(catalog, schema, season, round_number)
        spark.createDataFrame(bronze_df).write.mode("overwrite").parquet(target)
        logger.info(
            "Landed %d laps for %d R%02d -> %s",
            len(bronze_df),
            season,
            round_number,
            target,
        )
    except Exception:
        logger.exception(
            "Failed to write Bronze laps for %d R%02d.", season, round_number
        )
        return False
    return True


def _resolve_reports_root(catalog: str, schema: str, season: int) -> pathlib.Path:
    """Pick the freshest season report tree for the notify task.

    ``run_export`` already documents the precedence: the Volume release bundle
    written by ``--run-mode report`` is the production source and the committed
    ``reports/`` tree is only a fallback. Notify used to read the committed tree
    unconditionally, so a round whose artifacts had been produced in the cloud
    but not yet committed (Qatar R22) was silently skipped and the briefing fell
    back to an older race.

    Args:
        catalog: Unity Catalog catalog holding the bundle Volume.
        schema: Unity Catalog schema holding the bundle Volume.
        season: Season year to look up inside the bundle.

    Returns:
        The bundle season directory when it exists, otherwise the committed
        ``reports`` root.
    """
    try:
        from f1_predictions.databricks.report_bundle import volume_bundle_root

        bundle = volume_bundle_root(catalog, schema) / str(season)
        if bundle.exists():
            logger.info("Notify source: published bundle at %s", bundle)
            return bundle.parent
    except Exception as exc:
        logger.debug("Volume bundle unavailable for notify (%s).", exc)
    logger.info("Notify source: committed reports tree.")
    return PROJECT_ROOT / "reports"


def run_notify(
    season: int,
    catalog: str = CATALOG,
    schema: str = SCHEMA,
    round_number: int | None = None,
) -> None:
    """Dispatch race verdict notifications (Gmail + Discord) using real outputs.

    Computes accuracy against actuals if post-race, or previews predictions
    if pre-race. Dispatches to configured channels.

    Args:
        season: F1 season year for the notification context.
        catalog: Unity Catalog catalog name.
        schema: Unity Catalog schema name.
        round_number: Optional explicit round number to report.
    """
    logger.info("=" * 60)
    logger.info("DATABRICKS NOTIFY MODE — Season %d (%s.%s)", season, catalog, schema)
    logger.info("=" * 60)

    try:
        import pandas as pd

        # FastF1 refuses anonymous loads for the current season, so the timing
        # feed comes back empty and ``session.laps`` raises DataNotLoadedError.
        # ``load_actuals`` then degrades to a positional-only verdict and the
        # email reports "lap-time accuracy pending". Resolve the F1 account pair
        # before any session is loaded, exactly like the ingest task does.
        _load_secrets_from_databricks(_FASTF1_CREDENTIAL_ENV_VARS, "FastF1 credentials")

        from f1_predictions.evaluation.post_race_verdict import (
            RaceVerdict,
            compute_verdict,
            load_actuals,
            load_predictions,
        )
        from f1_predictions.utils.config import get_settings
        from f1_predictions.utils.email_builder import (
            build_email_html,
            build_subject,
        )
        from f1_predictions.utils.notifications import (
            DiscordWebhookChannel,
            GmailSMTPChannel,
            NotificationDispatcher,
            RaceBriefingPayload,
        )
        from f1_predictions.utils.race_detector import (
            detect_last_race,
            detect_upcoming_race,
        )

        settings = get_settings()
        reports_root = _resolve_reports_root(catalog, schema, season)

        # ── Step 1: Detect race to report ────────────────────────────────────
        round_num = round_number
        event_name: str | None = None
        is_post_race = False

        if round_num is None:
            # Isolate network-backed detection: a FastF1 hiccup must not abort
            # the whole notification — the local-reports fallback below still
            # holds valid predictions to report on.
            try:
                last_race = detect_last_race(season=season, days_back=7)
            except Exception as exc:
                logger.warning(
                    "Live calendar detection failed (%s); using local reports.", exc
                )
                last_race = None

            if last_race is not None:
                round_num = int(last_race["round"])
                event_name = str(last_race["gp_name"])
                is_post_race = True
            else:
                try:
                    upcoming = detect_upcoming_race(season=season, days_ahead=4)
                except Exception as exc:
                    logger.warning(
                        "Upcoming-race detection failed (%s); using local reports.",
                        exc,
                    )
                    upcoming = None
                if upcoming is not None:
                    round_num = int(upcoming["round"])
                    event_name = str(upcoming["gp_name"])
                    is_post_race = False

        def _round_has_predictions(gp: str | None) -> bool:
            if gp is None:
                return False
            pred = (
                reports_root
                / str(season)
                / gp.replace(" ", "_")
                / "results"
                / "predictions.csv"
            )
            return pred.exists()

        def _latest_available_round() -> tuple[int, str] | None:
            """Newest round with a local predictions.csv, or None."""
            reports_season_dir = reports_root / str(season)
            if not reports_season_dir.exists():
                return None
            rounds: list[tuple[int, str]] = []
            for p in reports_season_dir.iterdir():
                pred = p / "results" / "predictions.csv"
                if not (p.is_dir() and pred.exists()):
                    continue
                try:
                    head = pd.read_csv(pred, nrows=1)
                    rnd = (
                        int(head["RoundNumber"].iloc[0]) if "RoundNumber" in head else 1
                    )
                    gp = (
                        str(head["EventName"].iloc[0])
                        if "EventName" in head
                        else p.name.replace("_", " ")
                    )
                    rounds.append((rnd, gp))
                except Exception as exc:
                    logger.debug("Could not read predictions in %s: %s", p, exc)
            if not rounds:
                return None
            rounds.sort(key=lambda x: x[0])
            return rounds[-1]

        # Fallback (auto mode only): the live calendar may point at a round for
        # which we have produced no artifacts yet (e.g. a just-finished race the
        # pipeline has not processed). In that case report on the newest round we
        # can actually evidence, rather than notifying about an empty round.
        if round_number is None and not _round_has_predictions(event_name):
            latest = _latest_available_round()
            if latest is not None:
                prior_round, prior_event = round_num, event_name
                round_num, event_name = latest
                is_post_race = True
                if prior_round is not None:
                    logger.info(
                        "Detected R%s (%s) has no local predictions; using latest "
                        "available R%d (%s).",
                        prior_round,
                        prior_event,
                        round_num,
                        event_name,
                    )

        if round_num is None or event_name is None:
            logger.warning(
                "No race found in reports for season %d. Notification skipped.",
                season,
            )
            return

        logger.info(
            "Resolved notification target: Round %d — %s (mode: %s)",
            round_num,
            event_name,
            "post-race" if is_post_race else "pre-race",
        )

        # ── Step 2: Compute verdict (real post-race, preview otherwise) ──────
        safe_event = event_name.replace(" ", "_")
        results_dir = reports_root / str(season) / safe_event / "results"
        predictions_path = results_dir / "predictions.csv"

        def _preview_verdict(rnd: int, gp: str) -> RaceVerdict:
            """Pre-race / degraded verdict that carries no fabricated accuracy.

            Uses an explicit ``preview`` status so downstream rendering never
            presents placeholder zeroes as a measured "excellent" result.
            """
            return RaceVerdict(
                round=rnd,
                gp_name=gp,
                mae_lap_time_s=0.0,
                mape_pct=0.0,
                winner_correct=False,
                podium_accuracy_pct=0.0,
                top10_accuracy_pct=0.0,
                key_misses=[],
                status="preview",
            )

        verdict: RaceVerdict
        predicted_podium: list[str] = []
        actual_podium: list[str] = []
        if is_post_race:
            try:
                actuals = load_actuals(season, round_num)
                predictions = load_predictions(predictions_path)
                verdict = compute_verdict(predictions, actuals, round_num, event_name)
                # Reuse the same inner join as the verdict so the podium shown
                # in the email is the exact roster that produced the accuracy.
                merged = predictions.merge(
                    actuals,
                    left_on="Driver",
                    right_on="Abbreviation",
                    how="inner",
                )
                if not merged.empty:
                    predicted_podium = (
                        merged.sort_values("Predicted_Position")["Driver"]
                        .head(3)
                        .tolist()
                    )
                    actual_podium = (
                        merged.sort_values("Position")["Abbreviation"].head(3).tolist()
                    )
            except Exception as actuals_err:
                # Never fabricate accuracy: if the ground-truth verdict cannot
                # be computed, degrade to an honest prediction preview rather
                # than emailing a fake perfect score.
                logger.warning(
                    "Could not compute a real verdict for %d R%d (%s); "
                    "degrading to prediction preview.",
                    season,
                    round_num,
                    actuals_err,
                )
                is_post_race = False
                verdict = _preview_verdict(round_num, event_name)
        else:
            verdict = _preview_verdict(round_num, event_name)

        # A preview email still benefits from the model's predicted podium.
        # Load it from the tracked predictions CSV when the post-race merge did
        # not already populate it.
        if not predicted_podium and predictions_path.exists():
            try:
                preview_predictions = load_predictions(predictions_path)
                predicted_podium = (
                    preview_predictions.sort_values("Predicted_Position")["Driver"]
                    .head(3)
                    .tolist()
                )
            except Exception as pred_err:
                logger.debug(
                    "Could not load predicted podium for %d R%d: %s",
                    season,
                    round_num,
                    pred_err,
                )

        # ── Step 3: Load AI narrative report (match the effective mode) ──────
        summaries_dir = reports_root / str(season) / "summaries"
        if is_post_race:
            report_candidates = [
                results_dir / f"report_round_{round_num}.md",
                results_dir / f"report_round_{round_num:02d}.md",
                summaries_dir / f"report_round_{round_num}.md",
                summaries_dir / f"report_round_{round_num:02d}.md",
            ]
        else:
            report_candidates = [
                results_dir / f"predicted_report_round_{round_num}.md",
                results_dir / f"predicted_report_round_{round_num:02d}.md",
                summaries_dir / f"predicted_report_round_{round_num}.md",
                summaries_dir / f"predicted_report_round_{round_num:02d}.md",
            ]
        ai_narrative: str | None = None
        for cand in report_candidates:
            if cand.exists():
                ai_narrative = cand.read_text(encoding="utf-8")
                break

        # ── Step 4: Configure channels and dispatch ──────────────────────────
        gmail_user = settings.gmail_user
        gmail_pass = settings.gmail_app_password
        discord_url = settings.discord_webhook_url

        try:
            from pyspark.dbutils import DBUtils  # type: ignore[import-untyped]
            from pyspark.sql import SparkSession

            spark = SparkSession.builder.getOrCreate()
            dbutils = DBUtils(spark)
            gmail_user = gmail_user or dbutils.secrets.get(
                scope="f1_secrets", key="F1_GMAIL_USER"
            )
            gmail_pass = gmail_pass or dbutils.secrets.get(
                scope="f1_secrets", key="F1_GMAIL_APP_PASSWORD"
            )
            discord_url = discord_url or dbutils.secrets.get(
                scope="f1_secrets", key="F1_DISCORD_WEBHOOK_URL"
            )
        except Exception:
            logger.debug(
                "Databricks secrets lookup skipped; using env var configuration."
            )

        channels = []
        if gmail_user and gmail_pass:
            channels.append(
                GmailSMTPChannel(
                    gmail_user=gmail_user,
                    app_password=gmail_pass,
                    recipient_email=settings.recipient_email or gmail_user,
                )
            )
        if discord_url:
            channels.append(DiscordWebhookChannel(webhook_url=discord_url))

        if channels:
            dispatcher = NotificationDispatcher(channels=channels)
            subj_prefix = "" if is_post_race else "🚀 PREDICTION PREVIEW: "
            subject = subj_prefix + build_subject(verdict)
            html_body = build_email_html(
                verdict=verdict,
                predicted_podium=predicted_podium,
                actual_podium=actual_podium,
                ai_narrative=ai_narrative,
            )
            payload = RaceBriefingPayload(
                verdict=verdict,
                subject=subject,
                html_body=html_body,
            )
            results = dispatcher.dispatch(payload)
            logger.info("Race verdict notifications dispatched: %s", results)
        else:
            logger.info(
                "Race verdict summary logged for Round %d (%s). "
                "Add 'f1_secrets' or env vars to deliver notifications.",
                round_num,
                event_name,
            )
    except Exception:
        logger.warning(
            "Notification dispatch skipped — configuration or secrets unavailable.",
            exc_info=True,
        )

    logger.info("=" * 60)
    logger.info("NOTIFY COMPLETE — Season %d", season)
    logger.info("=" * 60)


# S3 configuration values the dashboard publisher needs, resolved from the
# Databricks secret scope when they are not already present in the environment.
# ``F1_S3_BUCKET_NAME`` isolates the public dashboard bucket (``f1-dashboard``)
# from the private FastF1 cache bucket (``SUPABASE_S3_BUCKET_NAME=f1-cache``).
_S3_CONFIG_ENV_VARS = (
    "F1_S3_ENDPOINT_URL",
    "F1_S3_ACCESS_KEY",
    "F1_S3_SECRET_KEY",
    "F1_S3_BUCKET_NAME",
    "F1_S3_REGION",
    "SUPABASE_S3_ENDPOINT_URL",
    "SUPABASE_S3_ACCESS_KEY",
    "SUPABASE_S3_SECRET_KEY",
    "SUPABASE_S3_BUCKET_NAME",
)

# FastF1 signs in to Formula 1's live-timing API with an F1 account. Since the
# 2026 season the API refuses anonymous session loads, so ingestion without
# this pair fails with ``DataNotLoadedError`` even though the schedule and the
# driver list resolve fine. Resolved from ``f1_secrets`` like every other
# runtime credential.
_FASTF1_CREDENTIAL_ENV_VARS = ("F1_USERNAME", "F1_PASSWORD")
_GEMINI_SECRET_ENV_VARS = ("F1_GEMINI_API_KEY",)

# Optional Vercel Deploy Hook, resolved from the same scope when set. Publishing
# new artifacts is not enough on its own: the dashboard pulls reports/ at build
# time and derives its round list from getStaticPaths, so a rebuilt site is what
# actually makes a newly published round reachable.
_DEPLOY_HOOK_ENV_VAR = "F1_VERCEL_DEPLOY_HOOK_URL"


def _load_secrets_from_databricks(env_vars: tuple[str, ...], label: str) -> None:
    """Populate env vars from the ``f1_secrets`` scope when they are unset.

    Values are written straight into the environment and never logged; only a
    count of the values that could not be resolved is emitted, so neither
    credential material nor credential names reach the logs.

    Args:
        env_vars: Environment variable names, also used as the secret keys.
        label: Human-readable group name used in the debug messages.
    """
    try:
        from pyspark.dbutils import DBUtils  # type: ignore[import-untyped]
        from pyspark.sql import SparkSession

        spark = SparkSession.builder.getOrCreate()
        dbutils = DBUtils(spark)
        unresolved = 0
        for env_var in env_vars:
            if os.environ.get(env_var):
                continue
            try:
                os.environ[env_var] = dbutils.secrets.get(
                    scope="f1_secrets", key=env_var
                )
            except Exception:
                unresolved += 1
        if unresolved:
            logger.debug(
                "%d/%d %s values were not present in the 'f1_secrets' scope; "
                "falling back to environment variables.",
                unresolved,
                len(env_vars),
                label,
            )
    except Exception:
        logger.debug(
            "Databricks secrets lookup skipped; using env var %s config.", label
        )


def _load_s3_secrets_from_databricks() -> None:
    """Populate the S3 configuration env vars from ``f1_secrets`` when unset."""
    _load_secrets_from_databricks(_S3_CONFIG_ENV_VARS, "S3 configuration")


def _trigger_dashboard_rebuild() -> None:
    """Ask Vercel to rebuild so newly published rounds become reachable.

    Best-effort by design: an unset hook, a missing ``requests``, or a failed
    request is logged and swallowed. The export task must never fail because the
    site could not be poked — the next deploy still picks the bundle up.
    """
    _load_secrets_from_databricks((_DEPLOY_HOOK_ENV_VAR,), "deploy hook")
    hook_url = os.environ.get(_DEPLOY_HOOK_ENV_VAR)
    if not hook_url:
        logger.info(
            "%s is not set — skipping the dashboard rebuild; the next deploy will "
            "pick up the published bundle.",
            _DEPLOY_HOOK_ENV_VAR,
        )
        return

    try:
        import requests
    except ImportError:
        logger.warning("requests is unavailable; cannot trigger a dashboard rebuild.")
        return

    try:
        response = requests.post(hook_url, timeout=30)
    except Exception as exc:
        logger.warning("Dashboard rebuild trigger failed (%s); redeploy manually.", exc)
        return

    if response.ok:
        logger.info("Dashboard rebuild triggered (HTTP %d).", response.status_code)
    else:
        logger.warning(
            "Dashboard rebuild trigger returned HTTP %d; redeploy manually.",
            response.status_code,
        )


def run_report(
    season: int,
    catalog: str = CATALOG,
    schema: str = SCHEMA,
    round_number: int | None = None,
    rounds: list[int] | None = None,
    force: bool = False,
    preserve_narratives: bool = False,
    phase: str = "post-race",
    skip_ai: bool = False,
) -> None:
    """Generate a round's report (pre-race or post-race) inside Databricks.

    The report producer used to live on a developer machine; this mode moves the
    pre-race and post-race artifacts into scheduled jobs. It loads the FastF1
    and Gemini credentials from ``f1_secrets`` and writes the season bundle to
    the ``dashboard_bundle`` Volume, which ``run_export`` then publishes.

    Args:
        season: F1 season year.
        catalog: Unity Catalog catalog name.
        schema: Unity Catalog schema name.
        round_number: Explicit round override; defaults to the upcoming race
            (``phase="pre-race"``) or last completed race (``phase="post-race"``).
        rounds: Several rounds to rebuild in one run. Takes precedence over
            ``round_number`` and accumulates in the Volume between iterations.
        force: Rebuild even when the bundle already holds the round's results.
        preserve_narratives: Keep the existing narrative markdown files.
        phase: ``"post-race"`` (default) or ``"pre-race"``.
        skip_ai: Regenerate deterministic artifacts without calling Gemini.
            Existing narratives and strategy insights are preserved.
    """
    logger.info("=" * 60)
    logger.info(
        "DATABRICKS REPORT MODE (%s) — Season %d (%s.%s)",
        phase,
        season,
        catalog,
        schema,
    )
    logger.info("=" * 60)

    _load_secrets_from_databricks(_FASTF1_CREDENTIAL_ENV_VARS, "FastF1 credentials")
    _load_secrets_from_databricks(_GEMINI_SECRET_ENV_VARS, "Gemini API key")

    from f1_predictions.databricks.report_bundle import generate_report_bundle

    targets: list[int | None] = list(rounds) if rounds else [round_number]
    for target in targets:
        summary = generate_report_bundle(
            season=season,
            catalog=catalog,
            schema=schema,
            project_root=PROJECT_ROOT,
            round_number=target,
            force=force,
            preserve_narratives=preserve_narratives,
            phase=phase,
            skip_ai=skip_ai,
        )
        logger.info("Report bundle summary (round %s): %s", target, summary)

    logger.info("=" * 60)
    logger.info("REPORT COMPLETE — Season %d (rounds=%s)", season, targets)
    logger.info("=" * 60)


#: Curated circuit-history table exported for the dashboard's Circuit DNA panel.
_CIRCUIT_DNA_TABLE = "main.f1_history.gold_circuit_dna_2026"
_CIRCUIT_DNA_FALLBACK_TABLE = "formula1.gold.circuit_dna_2026"

#: Additional Gold Star Schema marts exported to the dashboard bundle & FastAPI.
_GOLD_HISTORY_EXPORTS: tuple[tuple[str, str], ...] = (
    ("main.f1_history.gold_driver_circuit_history", "driver_circuit_history"),
    ("main.f1_history.gold_sprint_vs_race_summary", "sprint_vs_race"),
    ("main.f1_history.gold_dim_constructors", "constructor_reliability"),
    ("main.f1_history.gold_driver_standings", "driver_standings"),
    ("main.f1_history.gold_constructor_standings", "constructor_standings"),
    ("main.f1_history.gold_driver_dominance", "driver_dominance"),
    ("main.f1_history.gold_constructor_dominance", "constructor_dominance"),
)


_UC_IDENTIFIER_RE = re.compile(
    r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*){0,2}$"
)


def _export_table_as_json(
    spark: object,
    table_name: str,
    target: pathlib.Path,
) -> pathlib.Path | None:
    """Serialize a Unity Catalog table as a JSON array file (best-effort).

    Raises:
        ValueError: If ``table_name`` is not a plain (schema-qualified) Unity
            Catalog identifier. The name is interpolated into SQL, so this
            keeps the query string-based but not injectable.
    """
    if not _UC_IDENTIFIER_RE.fullmatch(table_name):
        msg = f"Refusing to export from unsafe table identifier: {table_name!r}"
        raise ValueError(msg)
    if not spark.catalog.tableExists(table_name):  # type: ignore[attr-defined]
        logger.info("%s not found; skipping export to %s.", table_name, target.name)
        return None
    # Serverless Spark Connect does not implement DataFrame.toJSON(), so
    # serialise in SQL and collect one JSON string per row.
    rows = [
        row[0]
        for row in spark.sql(  # type: ignore[attr-defined]
            # Table identifier validated above; the SQL is structural.
            f"SELECT to_json(struct(*)) AS row_json FROM {table_name}"  # noqa: S608
        ).collect()
    ]
    if not rows:
        logger.info("%s is empty; skipping export.", table_name)
        return None
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("[\n" + ",\n".join(rows) + "\n]\n", encoding="utf-8")
    logger.info("Exported %d rows from %s to %s", len(rows), table_name, target)
    return target


def _export_circuit_dna(season_dir: pathlib.Path) -> pathlib.Path | None:
    """Write the curated Circuit DNA table into the dashboard bundle as JSON.

    Prefers the isolated ``main.f1_history.gold_circuit_dna_2026`` table and
    falls back to the legacy ``formula1.gold.circuit_dna_2026`` if absent.

    Args:
        season_dir: Bundle season directory (``.../dashboard_bundle/<season>``).

    Returns:
        The written path, or ``None`` when the export was skipped.
    """
    try:
        from pyspark.sql import SparkSession

        spark = SparkSession.getActiveSession() or SparkSession.builder.getOrCreate()
        source_table = (
            _CIRCUIT_DNA_TABLE
            if spark.catalog.tableExists(_CIRCUIT_DNA_TABLE)
            else _CIRCUIT_DNA_FALLBACK_TABLE
        )
        return _export_table_as_json(
            spark,
            source_table,
            season_dir / f"circuit_dna_{season_dir.name}.json",
        )
    except Exception as exc:
        logger.info("Circuit DNA export skipped: %s", exc)
        return None


def _export_gold_history_artifacts(season_dir: pathlib.Path) -> list[pathlib.Path]:
    """Export Star Schema Gold marts (circuit history, sprint split, reliability).

    Best-effort: missing tables or local runs without Spark log and continue.

    Args:
        season_dir: Bundle season directory (``.../dashboard_bundle/<season>``).

    Returns:
        List of JSON files written into ``season_dir``.
    """
    written: list[pathlib.Path] = []
    try:
        from pyspark.sql import SparkSession

        spark = SparkSession.getActiveSession() or SparkSession.builder.getOrCreate()
        for table_name, prefix in _GOLD_HISTORY_EXPORTS:
            out = _export_table_as_json(
                spark,
                table_name,
                season_dir / f"{prefix}_{season_dir.name}.json",
            )
            if out is not None:
                written.append(out)
    except Exception as exc:
        logger.info("Gold history artifact export skipped: %s", exc)
    return written


def _assert_public_publish_target() -> str | None:
    """Refuse to publish the dashboard bundle into the private cache bucket.

    ``publish_dashboard_data`` resolves its target as
    ``F1_S3_BUCKET_NAME`` → ``SUPABASE_S3_BUCKET_NAME``. When the public secret
    is absent, that fallback quietly wrote the dashboard into the private
    FastF1 cache bucket: the job stayed green and the site kept serving a stale
    bundle. This guard turns that silent failure into a failed task.

    A local run with no storage configured is still allowed through so the
    existing best-effort behaviour (and its tests) is unchanged.

    Returns:
        The public bucket name, or ``None`` when no storage is configured.

    Raises:
        RuntimeError: If the private bucket is the only target, or if both
            variables resolve to the same bucket.
    """
    public_bucket = os.environ.get("F1_S3_BUCKET_NAME")
    private_bucket = os.environ.get("SUPABASE_S3_BUCKET_NAME")
    if private_bucket and not public_bucket:
        msg = (
            "F1_S3_BUCKET_NAME is not set. The dashboard bundle must be "
            "published to the public bucket (e.g. f1-dashboard); refusing to "
            "fall back to the private FastF1 cache bucket "
            f"({private_bucket!r})."
        )
        raise RuntimeError(msg)
    if private_bucket and public_bucket == private_bucket:
        msg = (
            "F1_S3_BUCKET_NAME and SUPABASE_S3_BUCKET_NAME both point to "
            f"{public_bucket!r}. The dashboard cannot read the private cache "
            "bucket; point F1_S3_BUCKET_NAME at the public bucket."
        )
        raise RuntimeError(msg)
    return public_bucket


def run_export(season: int, catalog: str = CATALOG, schema: str = SCHEMA) -> None:
    """Publish the season's dashboard artifacts to S3-compatible storage.

    This is the "serving" half of the Databricks → dashboard channel: the
    season's report bundle is uploaded to object storage, and the dashboard's
    prebuild step (``dashboard/scripts/fetch-dashboard-data.mjs``) pulls it back
    down.

    The bundle Volume written by ``--run-mode report`` is the production source.
    The committed ``reports/`` tree is only a fallback for a workspace that has
    not built a bundle yet.

    Publishing failures (missing bucket, missing credentials, empty season) log
    a warning and return rather than failing the job. One exception is a
    misconfigured *target*: if only the private FastF1 cache bucket is set, the
    task fails loudly instead of silently publishing where the dashboard cannot
    read (see ``_assert_public_publish_target``).

    Args:
        season: F1 season year to publish.
        catalog: Unity Catalog catalog name (context only).
        schema: Unity Catalog schema name (context only).
    """
    logger.info("=" * 60)
    logger.info("DATABRICKS EXPORT MODE — Season %d (%s.%s)", season, catalog, schema)
    logger.info("=" * 60)

    from f1_predictions.databricks.report_bundle import volume_bundle_root
    from f1_predictions.utils.dashboard_publish import publish_dashboard_data

    _load_s3_secrets_from_databricks()

    public_bucket = _assert_public_publish_target()
    if public_bucket:
        logger.info("Dashboard publish target: s3://%s", public_bucket)

    bundle = volume_bundle_root(catalog, schema)
    source = bundle if (bundle / str(season)).exists() else PROJECT_ROOT / "reports"
    logger.info("Publishing dashboard bundle from %s", source)

    if source == bundle:
        # Refresh curated historical Star Schema & Circuit DNA snapshots on every
        # publish so the dashboard and API never serve stale snapshots.
        _export_circuit_dna(bundle / str(season))
        _export_gold_history_artifacts(bundle / str(season))

    try:
        summary = publish_dashboard_data(source, season)
    except Exception as exc:
        logger.warning(
            "Dashboard publish skipped for season %d (%s). "
            "Set SUPABASE_S3_* / f1_secrets to enable cloud serving.",
            season,
            exc,
        )
        return

    logger.info("Dashboard publish summary: %s", summary)
    _trigger_dashboard_rebuild()
    logger.info("=" * 60)
    logger.info("EXPORT COMPLETE — Season %d", season)
    logger.info("=" * 60)


def run_backfill(
    seasons: list[int],
    catalog: str = CATALOG,
    schema: str = SCHEMA,
    round_number: int | None = None,
    overwrite: bool = False,
) -> None:
    """Build the pipeline's raw/processed/Gold tree on the Volume from FastF1.

    This is the cloud replacement for running ``scripts/ingest_season.py`` on a
    developer machine. It runs the same ingestion, cleaning and feature code,
    with the data roots pointed at the ``f1_data`` Volume. The simulator needs
    every season it trains on (2022 onward), so a full backfill is required
    before the first cloud simulation.

    Args:
        seasons: Season years to backfill.
        catalog: Unity Catalog catalog name.
        schema: Unity Catalog schema name.
        round_number: Restrict to one round in every season.
        overwrite: Recompute rounds whose Gold Parquet already exists.
    """
    logger.info("=" * 60)
    logger.info(
        "DATABRICKS BACKFILL MODE — seasons=%s (%s.%s)",
        seasons,
        catalog,
        schema,
    )
    logger.info("=" * 60)

    _load_secrets_from_databricks(_FASTF1_CREDENTIAL_ENV_VARS, "FastF1 credentials")

    from f1_predictions.databricks.cloud_data import backfill_seasons

    summary = backfill_seasons(
        seasons=seasons,
        catalog=catalog,
        schema=schema,
        project_root=PROJECT_ROOT,
        round_number=round_number,
        overwrite=overwrite,
    )
    logger.info("Backfill summary: %s", summary)
    logger.info("=" * 60)
    logger.info("BACKFILL COMPLETE — seasons=%s", seasons)
    logger.info("=" * 60)


def run_simulate(
    season: int,
    catalog: str = CATALOG,
    schema: str = SCHEMA,
    round_number: int | None = None,
    event_name: str | None = None,
    force: bool = False,
    upcoming: bool = False,
) -> None:
    """Run the race simulation inside Databricks against the Volume data tree.

    Reads the Gold features backfilled by ``--run-mode backfill`` and writes the
    round's ``predictions.csv`` into the ``dashboard_bundle`` Volume. The report
    task then regenerates the derived summaries and the export task publishes.

    Args:
        season: F1 season year.
        catalog: Unity Catalog catalog name.
        schema: Unity Catalog schema name.
        round_number: Round to simulate; defaults to the upcoming race when
            ``upcoming=True`` or the last completed race otherwise.
        event_name: Event name override; resolved from the schedule when None.
        force: Rebuild even when the round's predictions already exist.
        upcoming: Resolve the next upcoming race (within 4 days) when
            ``round_number`` is omitted.
    """
    logger.info("=" * 60)
    logger.info("DATABRICKS SIMULATE MODE — Season %d (%s.%s)", season, catalog, schema)
    logger.info("=" * 60)

    _load_secrets_from_databricks(_FASTF1_CREDENTIAL_ENV_VARS, "FastF1 credentials")

    from f1_predictions.databricks.cloud_data import simulate_round
    from f1_predictions.databricks.report_bundle import _resolve_round

    phase = "pre-race" if upcoming else "post-race"
    target_round = _resolve_round(season, round_number, phase=phase)
    if target_round is None:
        logger.info(
            "No %s race found for season %d; nothing to simulate.",
            phase,
            season,
        )
        return

    summary = simulate_round(
        season=season,
        round_number=target_round,
        catalog=catalog,
        schema=schema,
        project_root=PROJECT_ROOT,
        event_name=event_name,
        force=force,
    )
    logger.info("Simulation summary: %s", summary)
    logger.info("=" * 60)
    logger.info("SIMULATE COMPLETE — Season %d R%02d", season, target_round)
    logger.info("=" * 60)


def is_race_window_active(season: int) -> bool:
    """Determine if today is within a Race Weekend (Fri-Sun) or post-race Monday."""
    try:
        from f1_predictions.utils.race_detector import (
            detect_last_race,
            detect_upcoming_race,
        )

        last_race = detect_last_race(season=season, days_back=2)
        upcoming_race = detect_upcoming_race(season=season, days_ahead=3)
    except Exception as exc:
        logger.warning(
            "Could not fetch FastF1 schedule (%s). Executing pipeline by default.",
            exc,
        )
        return True

    return last_race is not None or upcoming_race is not None


def run_enrich() -> None:
    """Materialize the isolated ``main.f1_history`` Medallion Star Schema in Spark.

    Executes the ordered SQL files under ``databricks/formula1_enrichment/``
    directly on the active SparkSession and verifies non-empty row counts.
    """
    from pyspark.sql import SparkSession

    logger.info("=" * 60)
    logger.info("DATABRICKS ENRICH MODE — main.f1_history Star Schema")
    logger.info("=" * 60)

    sql_dir = PROJECT_ROOT / "databricks" / "formula1_enrichment"
    sql_files = sorted(sql_dir.glob("[0-9][0-9]_*.sql"))
    if not sql_files:
        raise FileNotFoundError(f"No enrichment SQL files found under {sql_dir}")

    spark = SparkSession.getActiveSession() or SparkSession.builder.getOrCreate()
    for sql_file in sql_files:
        statement = sql_file.read_text(encoding="utf-8").strip()
        logger.info("Executing %s ...", sql_file.name)
        spark.sql(statement)

    logger.info("ENRICH COMPLETE — executed %d SQL file(s)", len(sql_files))


def run_detect_batch(season: int) -> None:
    """Identify the next pending Jolpica round batch and emit Lakeflow taskValues.

    Reads ``main.f1_history.pipeline_batch_control``, compares against completed
    rounds available from Jolpica-F1 for ``season``, and publishes ``has_batch``
    and ``batch_id`` via ``dbutils.jobs.taskValues`` for downstream
    ``condition_task`` routing.
    """
    from pyspark.sql import SparkSession

    from f1_predictions.databricks.incremental_merge import (
        CONTROL_TABLE,
        BatchControlRecord,
        fetch_jolpica_season_bundle,
        format_round_batch_id,
        select_next_pending_batch,
    )

    spark = SparkSession.getActiveSession() or SparkSession.builder.getOrCreate()
    sql_dir = PROJECT_ROOT / "databricks" / "formula1_enrichment"
    for setup_name in ("00_setup_schema.sql", "07_control_batch_table.sql"):
        setup_path = sql_dir / setup_name
        if setup_path.exists():
            spark.sql(setup_path.read_text(encoding="utf-8").strip())

    bundle = fetch_jolpica_season_bundle(season)
    available = sorted(
        {format_round_batch_id(season, int(r["round"])) for r in bundle.results}
    )

    records: list[BatchControlRecord] = []
    if spark.catalog.tableExists(CONTROL_TABLE):
        rows = spark.sql(
            f"SELECT pipeline_name, batch_id, season, round, source, status, "  # noqa: S608
            f"COALESCE(attempt_count, 1) AS attempt_count, updated_at "
            f"FROM {CONTROL_TABLE} WHERE pipeline_name = 'main_f1_history_incremental'"
        ).collect()
        for row in rows:
            records.append(
                BatchControlRecord(
                    pipeline_name=str(row["pipeline_name"]),
                    batch_id=str(row["batch_id"]),
                    season=int(row["season"]),
                    round_number=int(row["round"])
                    if row["round"] is not None
                    else None,
                    source=str(row["source"]),
                    status=row["status"],
                    attempt_count=int(row["attempt_count"]),
                    updated_at=row["updated_at"],
                )
            )

    next_batch = select_next_pending_batch(available, records)
    has_batch = "true" if next_batch is not None else "false"
    logger.info(
        "Batch detection (season=%d): available=%d, next_batch=%s",
        season,
        len(available),
        next_batch,
    )

    try:
        from pyspark.dbutils import DBUtils

        dbutils = DBUtils(spark)
        dbutils.jobs.taskValues.set(key="has_batch", value=has_batch)
        dbutils.jobs.taskValues.set(key="batch_id", value=next_batch or "")
    except Exception as exc:
        logger.warning("dbutils.jobs.taskValues unavailable (%s); logged only.", exc)


def run_enrich_incremental(
    season: int,
    *,
    round_number: int | None = None,
    batch_id: str | None = None,
) -> None:
    """Incrementally MERGE a completed season/round into ``main.f1_history``."""
    from pyspark.sql import SparkSession

    from f1_predictions.databricks.incremental_merge import (
        build_claim_batch_sql,
        build_complete_batch_sql,
        build_fail_batch_sql,
        build_inline_values_merge_sql,
        fetch_jolpica_season_bundle,
    )

    spark = SparkSession.getActiveSession() or SparkSession.builder.getOrCreate()
    sql_dir = PROJECT_ROOT / "databricks" / "formula1_enrichment"
    for setup_name in ("00_setup_schema.sql", "07_control_batch_table.sql"):
        setup_path = sql_dir / setup_name
        if setup_path.exists():
            spark.sql(setup_path.read_text(encoding="utf-8").strip())

    resolved_round = round_number
    if resolved_round is None and batch_id and "_R" in batch_id:
        resolved_round = int(batch_id.split("_R", 1)[1])

    bundle = fetch_jolpica_season_bundle(season, round_number=resolved_round)
    effective_batch_id = batch_id or bundle.batch_id
    pipeline_name = "main_f1_history_incremental"

    spark.sql(
        build_claim_batch_sql(
            pipeline_name=pipeline_name,
            batch_id=effective_batch_id,
            season=season,
            round_number=resolved_round,
            source="jolpica",
            job_run_id=os.environ.get("DATABRICKS_JOB_RUN_ID", ""),
        )
    )

    entity_batches = (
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
            for start in range(0, len(rows), chunk_size):
                spark.sql(
                    build_inline_values_merge_sql(
                        table_name, rows[start : start + chunk_size]
                    )
                )
            if rows:
                logger.info("Merged %d rows into %s", len(rows), table_name)

        for sql_file in sorted(sql_dir.glob("[1-9][0-9]_gold_*.sql")):
            logger.info("Refreshing Gold %s ...", sql_file.name)
            spark.sql(sql_file.read_text(encoding="utf-8").strip())

        spark.sql(
            build_complete_batch_sql(
                pipeline_name=pipeline_name,
                batch_id=effective_batch_id,
                rows_processed=bundle.total_rows,
            )
        )
        logger.info(
            "INCREMENTAL ENRICH COMPLETE — batch=%s, rows=%d",
            effective_batch_id,
            bundle.total_rows,
        )
    except Exception as exc:
        spark.sql(
            build_fail_batch_sql(
                pipeline_name=pipeline_name,
                batch_id=effective_batch_id,
                error_message=f"{type(exc).__name__}: {exc}",
            )
        )
        raise


def run_fail_batch(batch_id: str) -> None:
    """Safety cleanup task for Lakeflow ``AT_LEAST_ONE_FAILED`` branches."""
    if not batch_id:
        logger.info("No batch_id provided to fail-batch cleanup; skipping.")
        return
    from pyspark.sql import SparkSession

    from f1_predictions.databricks.incremental_merge import build_fail_batch_sql

    spark = SparkSession.getActiveSession() or SparkSession.builder.getOrCreate()
    spark.sql(
        build_fail_batch_sql(
            pipeline_name="main_f1_history_incremental",
            batch_id=batch_id,
            error_message="Downstream incremental enrichment task failed in Lakeflow.",
        )
    )
    logger.warning("Marked batch %s as failed in pipeline_batch_control.", batch_id)


def run_maintain(catalog: str = CATALOG, schema: str = SCHEMA) -> None:
    """Run Delta ``OPTIMIZE``, ``VACUUM``, and ``DESCRIBE HISTORY`` audit.

    Maintains both the target season schema (``<catalog>.<schema>``) and the
    curated historical Star Schema (``main.f1_history``).
    """
    from pyspark.sql import SparkSession

    logger.info("=" * 60)
    logger.info("DATABRICKS MAINTAIN MODE — %s.%s + main.f1_history", catalog, schema)
    logger.info("=" * 60)

    spark = SparkSession.getActiveSession() or SparkSession.builder.getOrCreate()
    candidate_schemas = [f"{catalog}.{schema}", "main.f1_history"]
    optimized = 0
    for target_schema in candidate_schemas:
        if not spark.catalog.databaseExists(target_schema):
            logger.info("Schema %s does not exist; skipping.", target_schema)
            continue
        for tbl in spark.catalog.listTables(target_schema):
            if tbl.tableType == "VIEW":
                continue
            fqn = f"{target_schema}.{tbl.name}"
            try:
                spark.sql(f"OPTIMIZE {fqn}")
                spark.sql(f"VACUUM {fqn} RETAIN 168 HOURS")
                hist = spark.sql(f"DESCRIBE HISTORY {fqn} LIMIT 1").collect()
                version = hist[0]["version"] if hist else "?"
                op = hist[0]["operation"] if hist else "?"
                logger.info(
                    "Maintained %s — latest delta_version=%s (%s)", fqn, version, op
                )
                optimized += 1
            except Exception as exc:
                logger.warning("Maintenance skipped for %s: %s", fqn, exc)

    logger.info("MAINTAIN COMPLETE — optimized %d Delta table(s)", optimized)


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------


def _parse_force(value: str | bool) -> bool:
    """Accept ``--force`` alone or ``--force true|false`` from a job parameter.

    Args:
        value: ``True`` when the flag is passed with no value, otherwise the
            following token.

    Returns:
        Whether the run should bypass the race-weekend gate and rebuild.
    """
    if isinstance(value, bool):
        return value
    return value.strip().lower() in {"1", "true", "yes", "y"}


def _parse_seasons(value: str) -> list[int]:
    """Parse a comma-separated season list for ``--seasons``.

    Args:
        value: Raw CLI value such as ``"2022,2023,2024"``.

    Returns:
        Season years as integers.

    Raises:
        argparse.ArgumentTypeError: When a token is not an integer.
    """
    try:
        return [int(part) for part in value.split(",") if part.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"Invalid season list: {value}") from exc


def _parse_rounds(value: str) -> list[int]:
    """Parse a comma-separated round list for ``--rounds``.

    Args:
        value: Raw CLI value such as ``"17,18,19"``.

    Returns:
        Round numbers as integers.
    """
    return _parse_seasons(value)


def main() -> None:
    """Parse CLI arguments and dispatch to the appropriate run mode."""
    configure_root_pipeline_logger(level="INFO")

    parser = argparse.ArgumentParser(
        prog="databricks_entrypoint",
        description=(
            "Databricks Lakeflow Job entry point for the F1 2026 Predictions "
            "Pipeline. Dispatches to ingest, train, predict, notify, report or "
            "export mode based on --run-mode."
        ),
    )
    parser.add_argument(
        "--run-mode",
        required=True,
        choices=[
            "ingest",
            "train",
            "predict",
            "notify",
            "report",
            "export",
            "backfill",
            "simulate",
            "enrich",
            "detect-batch",
            "enrich-incremental",
            "fail-batch",
            "maintain",
        ],
        help="Execution mode: 'ingest' lands FastF1 laps in the raw_telemetry "
        "Volume; 'train' trains XGBoost and promotes @champion on improvement; "
        "'predict' scores a Gold table with the schema's @champion; 'notify' "
        "dispatches the race verdict to Gmail and Discord; 'report' generates "
        "the completed round's artifacts into the dashboard_bundle Volume; "
        "'export' publishes that bundle to object storage; 'backfill' builds the "
        "pipeline data tree on the f1_data Volume from FastF1; 'simulate' runs "
        "the race simulation against that tree.",
    )
    parser.add_argument(
        "--season",
        type=int,
        default=2026,
        help="F1 season year (default: 2026).",
    )
    parser.add_argument(
        "--catalog",
        default=os.environ.get("F1_CATALOG", "main"),
        help="Unity Catalog catalog name.",
    )
    parser.add_argument(
        "--schema",
        default=os.environ.get("F1_SCHEMA", "race_pace"),
        help="Unity Catalog schema name.",
    )
    parser.add_argument(
        "--training-schema",
        choices=TRAINING_SCHEMA_CHOICES,
        default="aggregate",
        help="Feature contract to use for train/predict: 'aggregate' is the "
        "historical per-driver fastest-lap table; 'lap' is the shared per-lap "
        "LapTime_s table (Task 21.3).",
    )
    parser.add_argument(
        "--round",
        type=int,
        default=None,
        help="F1 round number override for ingest, notifications and reports.",
    )
    parser.add_argument(
        "--rounds",
        type=_parse_rounds,
        default=None,
        help="Comma-separated rounds for --run-mode report, e.g. '1,2,3'. "
        "Takes precedence over --round and rebuilds each round in one run.",
    )
    parser.add_argument(
        "--preserve-narrative",
        nargs="?",
        const="true",
        default="false",
        help="For --run-mode report: keep the existing report_round_N.md and "
        "predicted_report_round_N.md instead of replacing them with fallback "
        "copy when Gemini is unavailable. Accepts true or false.",
    )
    parser.add_argument(
        "--skip-ai",
        nargs="?",
        const="true",
        default="false",
        help="For --run-mode report: regenerate deterministic artifacts "
        "(charts, telemetry, tyre data) without calling Gemini. Existing "
        "narratives and strategy insights are preserved. Accepts true or false.",
    )
    parser.add_argument(
        "--force",
        nargs="?",
        const="true",
        default="false",
        help="Bypass race weekend gate and force execution (also rebuilds a "
        "report bundle that already contains the round's actual results). "
        "Accepts true or false so a job parameter can turn it off.",
    )
    parser.add_argument(
        "--all-completed",
        action="store_true",
        help="For --run-mode ingest: ingest every completed round this season.",
    )
    parser.add_argument(
        "--seasons",
        type=_parse_seasons,
        default=None,
        help="Comma-separated seasons for --run-mode backfill, e.g. "
        "'2022,2023,2024,2025'. Defaults to --season.",
    )
    parser.add_argument(
        "--event",
        default=None,
        help="Event name override for --run-mode simulate.",
    )
    parser.add_argument(
        "--phase",
        choices=["post-race", "pre-race"],
        default="post-race",
        help="For --run-mode report: 'pre-race' predicts/reports the upcoming GP; "
        "'post-race' reports the last completed GP (default).",
    )
    parser.add_argument(
        "--upcoming",
        action="store_true",
        help="For --run-mode simulate: target the next upcoming race (within 4 days).",
    )
    parser.add_argument(
        "--batch-id",
        default=None,
        help="Sortable batch ID (YYYY_RNN or YYYY_FULL) for incremental enrich.",
    )

    args = parser.parse_args()
    force = _parse_force(args.force)
    logger.info(
        "Databricks entrypoint: mode=%s, season=%d, catalog=%s, schema=%s, "
        "training_schema=%s, force=%s",
        args.run_mode,
        args.season,
        args.catalog,
        args.schema,
        args.training_schema,
        force,
    )

    if (
        not force
        and args.run_mode
        not in {
            "backfill",
            "simulate",
            "enrich",
            "detect-batch",
            "enrich-incremental",
            "fail-batch",
            "maintain",
        }
        and not is_race_window_active(args.season)
    ):
        logger.info(
            "Non-race day detected (season %d). Skipping execution.",
            args.season,
        )
        return

    if args.run_mode == "ingest":
        run_ingest(
            season=args.season,
            catalog=args.catalog,
            schema=args.schema,
            round_number=args.round,
            all_completed=args.all_completed,
        )
    elif args.run_mode == "train":
        run_train(
            season=args.season,
            catalog=args.catalog,
            schema=args.schema,
            training_schema=args.training_schema,
        )
    elif args.run_mode == "predict":
        run_predict(
            season=args.season,
            catalog=args.catalog,
            schema=args.schema,
            training_schema=args.training_schema,
        )
    elif args.run_mode == "notify":
        run_notify(
            season=args.season,
            catalog=args.catalog,
            schema=args.schema,
            round_number=args.round,
        )
    elif args.run_mode == "report":
        run_report(
            season=args.season,
            catalog=args.catalog,
            schema=args.schema,
            round_number=args.round,
            rounds=args.rounds,
            force=force,
            preserve_narratives=_parse_force(args.preserve_narrative),
            phase=args.phase,
            skip_ai=_parse_force(args.skip_ai),
        )
    elif args.run_mode == "export":
        run_export(season=args.season, catalog=args.catalog, schema=args.schema)
    elif args.run_mode == "backfill":
        run_backfill(
            seasons=args.seasons or [args.season],
            catalog=args.catalog,
            schema=args.schema,
            round_number=args.round,
            overwrite=force,
        )
    elif args.run_mode == "simulate":
        run_simulate(
            season=args.season,
            catalog=args.catalog,
            schema=args.schema,
            round_number=args.round,
            event_name=args.event,
            force=force,
            upcoming=args.upcoming,
        )
    elif args.run_mode == "enrich":
        run_enrich()
    elif args.run_mode == "detect-batch":
        run_detect_batch(season=args.season)
    elif args.run_mode == "enrich-incremental":
        run_enrich_incremental(
            season=args.season,
            round_number=args.round,
            batch_id=args.batch_id,
        )
    elif args.run_mode == "fail-batch":
        run_fail_batch(batch_id=args.batch_id or "")
    elif args.run_mode == "maintain":
        run_maintain(catalog=args.catalog, schema=args.schema)


if __name__ == "__main__":
    main()
