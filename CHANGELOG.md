# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

## [8.2.1] - 2026-12-24

### Security
- **`parse5` Override (`CVE-2026-133245`, HIGH CVSS 7.5, PR #192)**: Added `"parse5": "^8.1.1"` override in root `package.json` and updated `pnpm-lock.yaml`, resolving the `rehype-katex` transitive DoS advisory and restoring `pnpm audit --audit-level=high` to `0` vulnerabilities.
- **Eliminated `orjson` Transitive CVEs (`CVE-2026-120506` CRITICAL 9.8, `CVE-2026-111186` HIGH 8.4, `CVE-2026-111182` HIGH 8.2, `CVE-2026-111189` MEDIUM 6.8)**: Upgraded `kaleido` from `1.3.0` → `1.5.2` (raising the floor to `kaleido>=1.5.2` in `pyproject.toml`), dropping the unpatched `orjson` dependency completely from `uv.lock`.
- **`sqlparse` Upgrade (`CVE-2026-112307`, MEDIUM)**: Upgraded `sqlparse` `0.6.0 → 0.6.1` in `uv.lock`.
- **Unfixed Upstream SSVC Triage**: Verified zero untrusted reachability for `lightgbm` (`CVE-2026-92786`, `<= 4.7.0`, internally trained models only) and `pillow` (`CVE-2026-137940`, `<= 13.0.0`, `PIL.ImageMath` unused).

### Changed
- **Databricks Serverless v5 Ecosystem Parity (PR #192)**: Committed `databricks-connect~=18.2.0` (`dev` group) and `[tool.databricks.environment] environment_version = "5"` in `pyproject.toml` + `uv.lock` (leaving `Dockerfile` `--no-dev` production images untouched), and synced all 8 DABs Lakeflow jobs in `resources/jobs.yml` and `resources/manual_jobs.yml` from legacy `client: "2"` to `environment_version: "5"` (validated offline and live against `dev` and `prod`).

### Fixed
- **Local Spark Unit Test Compatibility with Databricks Connect**: Guarded `tests/unit/test_lap_features_spark.py` and `tests/unit/test_silver_dedupe.py` with `importlib.util.find_spec("databricks.connect")` so pytest skips local `SparkSession.builder.master("local[2]")` fixtures cleanly when `databricks-connect` is installed while preserving full execution with OSS `pyspark`.

## [8.2.0] - 2026-12-16

### Added
- **Stochastic CRN Monte Carlo Race Strategy Engine (`src/f1_predictions/simulation/strategy_mc.py`)**: Circuit-parameterized stochastic race strategy simulator grounded in `configs/config.yaml` and 2026 sustainable-fuel / Pirelli priors (`bayesian_tyre_model.py`). Uses **Common Random Numbers (CRN)** pre-drawn `EpisodeSchedule` (4-state Markov weather, wet-coupled SC/VSC neutralizations with dynamic pit-loss discounts, AR(1) lap pace noise, dirty air), coupled compound↔wetness aquaplaning/overheating physics (`WetnessPhysics`), strict 2026 fuel reserve (`92.5 kg` / `3.0 kg`) and FIA Art. 30.5 post-lap tyre-credit invariants, plus a 4-switch `run_sensitivity_audit()` harness.
- **Paired Bootstrap Confidence Intervals & Race-Regime Calibration (`src/f1_predictions/evaluation/bootstrap_metrics.py`, `accuracy_history.py`)**: Deterministic percentile bootstrap 95% CIs (`bootstrap_mean_ci`, `paired_bootstrap_delta`) and realized race-regime classification (`dry_green`, `safety_car`, `wet_mixed`) across all 23 completed 2026 rounds (`model_accuracy_history.json`).
- **Strategy Enrichment CLI & Pydantic v2 Contracts (`scripts/enrich_strategy_mc.py`, `artifact_schemas.py`)**: Added `MonteCarloStrategyOption`, `MonteCarloStrategyBlock`, and `TyreIntelligencePayload` validation before cloud publishing; enriched all 23 rounds of 2026 predicted tyre summaries and published to `f1-dashboard`.
- **Dashboard Strategy Distribution & Regime Calibration UI (`TyreIntelligence.tsx`, `ModelAccuracyChart.tsx`)**: Added **Stochastic Strategy Distribution** (win probabilities, paired 95% CI deltas vs optimal, SC pit-loss savings, FIA Art. 30.5 badge) and **Calibration by Race Regime (95% Bootstrap CI)** breakdown with Playwright E2E assertions.

### Changed
- **WorldCalendarMap Caption Hygiene (PR #188)**: Removed technical projection label from the public map footer caption while keeping all cartography, zoom/pan, and geodesic route logic intact.

## [8.1.0] - 2026-12-16

### Changed
- **World Championship Circuit Intelligence Map (`dashboard/src/components/WorldCalendarMap.tsx`, PR #186)**: Replaced hand-drawn equirectangular continent polygons with Natural Earth 110m vector cartography (`d3-geo` + `topojson-client` + `world-atlas`), `geoNaturalEarth1` projection, host-country illumination, chronologically sorted great-circle season flight arcs, regional quick-focus camera presets (`World`, `Europe`, `Americas`, `Middle East`, `Asia-Pacific`), interactive zoom/pan controls, round stepper, and WCAG 2.2 AA keyboard-focusable circuit pins. Synced `reports/2026/circuit_dna_2026.json` with circuit coordinates and expanded Playwright E2E coverage on `/`.

### Fixed
- **Mobile Navbar Spacing & Public-UI Hygiene (PR #184)**: Fixed mobile navbar brand/History link separation (`390px` viewport) and removed internal infrastructure terminology (`Unity Catalog`, `Star Schema`, `Gold Marts`, `main.f1_history`) from public-facing dashboard copy, guarded by Playwright E2E assertions.

## [8.0.0] - 2026-12-16

### Added
- **Stateful Incremental Control Plane & Monotonic Delta `MERGE` (PR #179)**:
  - Added `databricks/formula1_enrichment/07_control_batch_table.sql` (`main.f1_history.pipeline_batch_control` with single canonical `status`: `pending | in_progress | completed | failed`, `rows_processed`, `job_run_id`, `attempt_count`, `error_message`) and audit columns (`batch_id`, `created_at`, `updated_at`) across all 6 Silver tables (`01`–`06`).
  - Added `src/f1_predictions/databricks/incremental_merge.py` (strictly typed, allowlisted Delta `MERGE` builder, 0 Bandit/CodeQL issues) and unit tests (`tests/unit/test_incremental_merge.py`).
  - Wired `--incremental-season` in `databricks/formula1_enrichment/run.py`, `--run-mode {detect-batch, enrich-incremental, fail-batch}` in `databricks_entrypoint.py`, `table_update` trigger on `f1_2026_history_enrichment_job`, and `f1_2026_incremental_history_orchestrator_job` (`condition_task` + `AT_LEAST_ONE_FAILED`, `PAUSED` off-season) in `resources/manual_jobs.yml`.
  - Backfilled all **23 completed 2026 rounds** live from Jolpica-F1 (`Batch 2026_R23 COMPLETED`, `733` Silver rows → `26,902` rows in `gold_fact_session_results` spanning `1950–2026`).
- **FIA-Accurate Championship Standings & Era-Adjusted Dominance Marts (PR #180)**:
  - Added `19_gold_driver_standings.sql` (`3,131` rows), `20_gold_constructor_standings.sql` (`1,107` rows, official WCC titles gated to `season >= 1958`), `21_gold_driver_dominance.sql` (`137` drivers), and `22_gold_constructor_dominance.sql` (`58` constructors) with Liquid Clustering, Delta CDF, and DQ assertions.
  - Fixed Sprint-session inflation on Grand Prix `gp_starts`/`gp_wins`/`gp_podiums` while preserving FIA combined `total_points`, and added `era_adjusted_dominance_index`.
  - Added 4 Pydantic v2 export schemas in `src/f1_predictions/utils/artifact_schemas.py` and wired all 4 JSON marts into `_GOLD_HISTORY_EXPORTS` (`databricks_entrypoint.py`).
- **Causal Championship Momentum ML Features & Gemini Context (PR #181)**:
  - Added `CHAMPIONSHIP_MOMENTUM_FEATURES` (6 strictly causal `float32` features: `driver_prior_wdc_rank`, `constructor_prior_wcc_rank`, `driver_career_titles_prior`, `driver_era_dominance_prior`, `in_season_points_gap_to_leader`, `teammate_points_ratio_prior`) via `add_championship_momentum_features()` in `src/f1_predictions/features/historical_affinity.py` with temporal leakage firewall tests.
  - Enriched `build_gemini_affinity_context()` with active World Champions on the grid and live title-battle points gaps.
- **FastAPI v1 Standings/Dominance/Rivalries & Next.js `/history` Hub (PR #182)**:
  - Added `GET /api/v1/standings/drivers`, `GET /api/v1/standings/constructors`, `GET /api/v1/dominance`, and `GET /api/v1/rivalries` in `src/f1_predictions/api/history_router.py` with compile-time artifact allowlists and full unit tests.
  - Created interactive 3-tab SSG route `/history` (`dashboard/src/pages/history.tsx` + `HistoricalAnalyticsHub.tsx`: Season Standings 1950–2026, All-Time Hall of Fame Greatness vs Era-Adjusted Index, Head-to-Head Rivalry Explorer), top-navbar navigation link on `index.tsx`, `#back-to-main-page-button`, and Playwright E2E coverage.
- **DABs 5-Page Lakeview AI/BI Dashboard & Production Genie Space**:
  - Added version-controlled 5-page Lakeview dashboard `databricks/dashboards/f1_platform_intelligence.lvdash.json` managed via `resources/dashboards.yml` (`1` dashboard, `8` jobs, `1` pipeline, `3` volumes, `23` tasks).
  - Provisioned isolated Production Genie Space `F1 Predictive Intelligence & Lakehouse Analyst` (`01f1f99ef8c816f2aec1b17dcba5b82c`, 9 Unity Catalog tables, FIA glossary, live-verified) documented in `docs/GENIE_SPACE_PRODUCTION.md`.
- **Cross-OS Environment Hardening (PR #172)**:
  - Added `.gitattributes` and `src/f1_predictions/utils/env_doctor.py` + `scripts/check_env.py --fix` for deterministic Windows/macOS `.venv` resolution.

## [7.4.0] - 2026-12-14

### Added
- **OpenF1 Full Endpoint Expansion (`src/f1_predictions/ingestion/openf1_client.py`)**:
  - Added proactive monotonic rate limiting (`<= 2.5 req/s`, honoring OpenF1's
    `3 req/s` cap and `Retry-After` on HTTP `429`).
  - Added 6 new endpoint fetchers (+ `/v1/laps` window helper): `/v1/stints`,
    `/v1/weather`, `/v1/car_data`, `/v1/location`, `/v1/overtakes`, and
    `/v1/team_radio`.
  - Added post-race resilience fallbacks in `scripts/master_pipeline.py` for
    tyre stints (`/v1/stints`), measured weather (`/v1/weather`), and
    fastest-lap telemetry + GPS geometry (`/v1/laps` + `/v1/car_data` +
    `/v1/location` in `telemetry_track.py`, `track_source="openf1_location"`).
- **Racecraft & Pit-Wall Team Radio Dashboard (`dashboard/`)**:
  - Added `OvertakesRacecraft.tsx` (total overtakes, net balance diverging bars,
    and head-to-head duel chips) and `TeamRadioPanel.tsx` (driver-filtered
    pit-wall MP3 audio player with lazy `<audio preload="none">`) on
    `/race/[round]`.
  - Backfilled 2026 season artifacts (`22` overtakes rounds, `17` team radio
    rounds, OpenF1 weather fallbacks) and published **514 validated artifacts**
    to `f1-dashboard` via `scripts/backfill_openf1_enrichment.py`.
- **Causal 2027 Racecraft Features (`src/f1_predictions/features/racecraft.py`)**:
  - Added strictly causal (`race_date < target_race_date`) priors
    (`driver_overtake_rate_5r`, Bayesian-shrunk `driver_defensive_hold_rate_5r`,
    and `circuit_overtaking_index`) ready for 2027 retraining without altering
    frozen 2026 model weights.

### Security
- **Strict Team Radio URL & CSP Hardening**: Added Pydantic v2 contracts
  `OvertakesPayload` and `TeamRadioPayload` (`artifact_schemas.py`) enforcing
  `^https://livetiming\.formula1\.com/.+\.mp3$`, mirrored client-side in
  `TeamRadioPanel.tsx`, and added `media-src 'self' https://livetiming.formula1.com`
  to `Content-Security-Policy` in `dashboard/next.config.js` (asserted in
  Playwright E2E).

## [7.3.0] - 2026-12-13

### Security & Infrastructure
- **Dockerfile OS security hardening (`Dockerfile`)**: Added
  `DEBIAN_FRONTEND=noninteractive apt-get upgrade -y --no-install-recommends`,
  `apt-get autoremove -y`, and `apt-get clean` inside the single base-setup
  layer (patching the 16 Debian 12 `HIGH` OS CVEs detected by Trivy `v0.36.0`)
  and ordered `COPY --link` layers from least-frequently to most-frequently
  changing artifacts for optimal BuildKit cache reuse.
- **Automated Databricks Bundle Deploy (`deploy_databricks_bundle.yml`)**:
  Added manual `workflow_dispatch` GitHub Actions workflow authenticating via
  OAuth M2M Service Principal (`sp-f1-2026-cicd`) with offline + online bundle
  validation, optional `--force-lock`, non-canceling per-target concurrency, and
  automated post-deploy job verification in `$GITHUB_STEP_SUMMARY`.
- **Databricks `prod` synced & documented**: Verified all 5 MLflow jobs in
  Databricks `prod` updated to `mlflow>=3.18.0` (`PAUSED` for off-season) and
  documented the mandatory bundle deploy gate in `docs/RUNBOOK_RACE_WEEKEND.md`
  and `docs/SECURITY_AND_STORAGE_R2.md`.

## [7.2.0] - 2026-12-13

### Security & Dependencies
- **MLflow `3.15.1 → 3.18.1` & `cryptography 49.0.0 → 50.0.2` migration**:
  Raised floor to `mlflow>=3.18.0` across `pyproject.toml`, `resources/jobs.yml`,
  and `resources/manual_jobs.yml`, updated `uv.lock`, and closed the final two
  Dependabot advisories (superseding PR #130).
- **MLflow 3 LoggedModel API**: Updated `mlflow.sklearn.log_model` in
  `src/f1_predictions/databricks/mlflow_utils.py` from deprecated `artifact_path=`
  to `name="model"`, verified against SQLite MLflow 3.18.1 tracking in
  `tests/unit/test_databricks.py`.
- **`orjson 3.13.0` & CI `pip-audit --skip-editable`**: Upgraded `orjson` to
  `3.13.0` (`mlflow` and `cryptography` now have 0 CVEs in `pip-audit`; only
  unfixed upstream `orjson` advisories remain, kept advisory via
  `continue-on-error: true`).
- **Docker Trivy scan fix**: Updated `.github/workflows/docker.yml` to
  `aquasecurity/trivy-action@v0.36.0` (fixing the `@0.28.0` tag resolution
  failure on `v7.1.0`).
- **Documentation sync**: Updated `README.md`, `RELEASES.md`, `CHANGELOG.md`,
  `SECURITY.md`, `docs/ARCHITECTURE.md`, and `docs/SECURITY_AND_STORAGE_R2.md`.

## [7.1.0] - 2026-12-13

### Security
- **Zip Slip protection (`src/f1_predictions/utils/cloud_cache.py`)**: Replaced
  `ZipFile.extractall` with strict per-entry path-traversal, absolute-path, and
  symlink checks (`is_relative_to`), covered in `tests/unit/test_cloud_cache.py`.
- **FastAPI OWASP API Top 10 hardening (`src/f1_predictions/api/main.py`)**:
  Added scalar feature validation, batch (`256`) and row-width (`128`) bounds,
  correlation-ID error masking, HTTP security headers middleware, explicit
  `CORSMiddleware` allowlisting, and optional constant-time `X-API-Key` auth
  (`F1_API_KEY`), covered in `tests/unit/test_api_security.py`.
- **Frontend XSS & CSP hardening (`dashboard/`)**: Added `safeUrlTransform`
  protocol allowlist on `<ReactMarkdown>` (`RaceReport.tsx`), strengthened CSP
  in `next.config.js` (`object-src 'none'`, `base-uri 'self'`,
  `form-action 'self'`, `upgrade-insecure-requests`), and asserted CSP in
  Playwright E2E (`dashboard.spec.ts`).
- **CI/CD DevSecOps gates (`.github/workflows/ci.yml`)**: Expanded Bandit SAST
  to `src/ scripts/`, added Gitleaks secret scanning, and added blocking
  `pnpm audit --audit-level=high` in `e2e-dashboard`.

## [7.0.1] - 2026-12-13 (pre-v7.1.0 maintenance)

### Security
- **Dependabot advisories patched in `uv.lock`**: certifi (critical),
  aiohttp, tornado, mistune, pyasn1, filelock, soupsieve, notebook, nbconvert,
  graphql-core, virtualenv, GitPython and opentelemetry-api were upgraded to
  their first patched versions. `mlflow` (3.18 breaking changes on
  the model-registry path) is intentionally left for a dedicated migration PR.
  Verified with `uv sync --frozen` on Python 3.12: 621 passed, 2 skipped.
- **Second advisories block (`uv.lock`)**: Pillow 13.0.0 (five critical heap
  overflows and a Ghostscript argument-injection RCE), PyJWT, anyio, starlette,
  urllib3, cryptography, Mako, Werkzeug, idna, multidict and pydantic-settings.
  `mlflow` and the remaining `cryptography` Bleichenbacher high are the only
  Python advisories left: 3.18 is a breaking release on the model-registry
  path and the critical advisory requires an unauthenticated MLflow server,
  which this deployment does not expose; the PKCS#7 fix also needs that upgrade.
  CI on the PR: 627 passed, 7 skipped.
- **Zod 4 on the dashboard (`dashboard/package.json`)**: closes the high
  advisory for memory exhaustion on oversized constrained collections.
  `@t3-oss/env-nextjs` 0.13.11 already declares `zod ^3.24.0 || ^4.0.0`, and the
  only schema in the app (`src/env.js`) uses `z.enum`, so the major has no code
  impact. `tsc --noEmit` and `next build` pass with zod 4.6.7.
- **PostCSS overrides (`package.json`)**: Next.js pins `postcss@8.4.31`, below
  every 2026 fix, so a pnpm override moves the whole tree to `postcss@8.5.35`
  and `@tailwindcss/typography`'s parser to `postcss-selector-parser@6.1.6`.
  The dashboard typechecks and `next build` passes with the overridden compiler.
- **KaTeX aligned to 0.19.1 (`package.json`)**: the app imports `katex`'s CSS
  (0.19.1, `katex-base`-prefixed classes) but `rehype-katex` still rendered with
  its pinned 0.16.47 (`base`/`strut`/`sizing`), so race-report math was emitted
  with classes the shipped CSS no longer defines. A pnpm override resolves every
  consumer to 0.19.1, which fixes the styling and closes the prototype-pollution
  advisory. `tsc --noEmit` and `next build` pass.
- **msgpack and signalrcore (`uv.lock`)**: `msgpack` 1.1.2 → 1.2.4 and
  `signalrcore` 1.0.2 → 1.1.0, closing the two remaining high advisories
  (unbounded memory leak and out-of-bounds read). The signalr client's source is
  identical across 1.0.2, 1.0.4 and 1.1.0 — only its `msgpack==1.2.4` pin
  changed — so FastF1 live timing keeps the same code. The earlier Dependabot
  proposal was rejected because it downgraded `signalrcore` to 0.8.8.
  Full suite on Python 3.12: 637 passed, 2 skipped.

### Added
- **Security policy (`SECURITY.md`) and MIT `LICENSE`**: the policy was already
  referenced by README, ARCHITECTURE and ROADMAP but the file did not exist.
  It documents private vulnerability reporting, scope, response targets and the
  operational security posture. `pyproject.toml` already declared MIT, so the
  license text is now present and unambiguous.
- **GitHub security posture table (`docs/SECURITY_AND_STORAGE_R2.md` §4)**: maps
  every control (secret scanning, push protection, Dependabot alerts and security
  updates, CodeQL, Bandit/`pip-audit`, pnpm lockfile, `NEXT_PUBLIC_F1_` guard) to
  the workflow that enforces it, plus the manual checks that need the UI. The
  repository now has secret scanning with push protection, Dependabot alerts and
  security updates, topics, an accurate description and a detected MIT license;
  the two controls that need GitHub Secret Protection are marked unavailable
  rather than claimed.
- **Export-identifier guard and tests (`databricks_entrypoint.py`)**: the JSON
  export builds SQL around a table name, so the name is now validated against a
  strict Unity Catalog pattern and rejected before Spark is touched.
- **Publish-target canary (`databricks_entrypoint.py`)**: the export task now
  refuses to run when `F1_S3_BUCKET_NAME` is missing or equal to the private
  `SUPABASE_S3_BUCKET_NAME`. On 2026-12-07 the R23 export published 491 artifacts
  into the private FastF1 cache bucket while the job reported SUCCESS and the
  dashboard kept serving a stale bundle; that misconfiguration now fails the
  task loudly. Local runs with no storage configured keep the best-effort path.
- **Dependabot noise control (`.github/dependabot.yml`)**: minor/patch updates
  are grouped per ecosystem (pip, npm, github-actions) and semver-major bumps are
  ignored for version updates, so a 3→4 major no longer blocks the queue. The npm
  ecosystem now runs from the repo root (the pnpm workspace lockfile lives there);
  pointing it at `/dashboard` produced PRs with a stale `pnpm-lock.yaml` and every
  CI job failed with `ERR_PNPM_OUTDATED_LOCKFILE`.

### Fixed
- **NaN lap-number check in telemetry ingestion
  (`src/f1_predictions/ingestion/telemetry_track.py`)**: `lap_num_raw ==
  lap_num_raw` relied on the NaN inequality trick and was the only CodeQL
  warning in the repository. It is now `not math.isnan(lap_num_raw)`, which
  says what it means and behaves identically.
- **CI dependency drift (`.python-version`, sync workflows)**: CI and Actions ran
  on Python 3.14 while the production `Dockerfile`, `pyproject.toml`, Ruff
  (`py312`) and mypy (`python_version = 3.12`) target 3.12. The full suite passes
  on 3.12 (621 passed, 2 skipped), so development, CI and the deployed image now
  share one runtime instead of testing a version that is never shipped.
- **Runbook pointed the public manifest at a private bucket
  (`docs/RUNBOOK_RACE_WEEKEND.md`)**: the bundle row, the two verification
  snippets and the reference list now use the public `f1-dashboard` bucket and
  document `F1_S3_BUCKET_NAME`; the schedule table reflects the off-season
  `PAUSED` state and the real `0 0 6 ? * SUN-MON` cron.
- **Onboarding repeated the bucket mistake (`.env.example`)**: the setup steps
  now create `f1-cache` private and `f1-dashboard` public, and include
  `F1_S3_BUCKET_NAME`.
- **Stale "current state" in the Phase 22 plan
  (`docs/PLAN_CLOUD_NATIVE_SERVING.md`)**: added a historic-document banner so
  the October snapshot (194 artifacts, rounds 1–18) is not read as current.
- **Broken `requirements.txt` removed**: the committed file was UTF-16/CRLF and
  pip-unreadable while `pyproject.toml` forbids generating it; `uv.lock` is the
  single source of truth and the file is now gitignored.
- **Duplicate manual workflow removed** (`.github/workflows/update_f1_data.yml`):
  `scheduled_sync.yml` is the single manual fallback; Databricks owns scheduling.
- **Documentation drift**: README now names the real Gemini stack
  (`gemini-3.6-flash` primary, `gemini-3.5-flash` fallback) instead of the
  retired 3.1 Pro default; README, ARCHITECTURE and `scheduled_sync.yml` show the
  real `0 0 6 ? * SUN-MON` cron; the static coverage badge no longer claims a
  precise percentage that drifts every run.

### Changed
- **CI runs once per pull request (`.github/workflows/ci.yml`)**: `push` is
  limited to `master`. Branch pushes used to start the whole pipeline in
  parallel with the `pull_request` run of the same commit, doubling CI minutes
  and producing duplicate check entries on every PR.
- **Databricks CLI pinned (`ci.yml`)**: `databricks/setup-cli@main` is now
  `@v1.31.0`. A mutable branch let upstream change CI behaviour with no commit
  in this repository; Dependabot keeps the pin current.
- **Ruff covers the execution paths too (`pyproject.toml`, `ci.yml`)**:
  `scripts/` and `databricks_entrypoint.py` are linted now. The only exemptions
  are documented per-file ignores (ML `X` naming, the intentional `sys.path`
  import order) and three targeted `noqa` comments with reasons. Two accidental
  `try/except: pass` and partial-path `subprocess` calls were fixed instead of
  suppressed.

---

## [v7.0.0] - 2026-12-11

### Added
- **Isolated `main.f1_history` Medallion Star Schema (`databricks/formula1_enrichment/`, PR #117)**:
  Eliminates the `formula1.silver.*` schema collision with standalone course notebooks by reading read-only from `formula1.bronze.*` and materializing 15 Delta tables exclusively in `main.f1_history` with Liquid Clustering (`CLUSTER BY`), Delta Change Data Feed, and post-build DQ assertions (0 null PKs, 0 duplicate keys, `rows > 0`):
  - Silver: `silver_circuits` (78), `silver_drivers` (874), `silver_constructors` (214), `silver_races` (1,173), `silver_results` (25,784), `silver_sprints` (480) — filtering 18 corrupt null-PK bronze rows.
  - Gold Star Schema & Marts: `gold_circuit_dna` (109), `gold_circuit_dna_2026` (23, with `latitude`/`longitude` and clean display driver names), `gold_ref_nationality_region` (44), `gold_dim_races` (1,173, `LEFT JOIN`), `gold_dim_drivers` (874), `gold_dim_constructors` (214), unified RACE + SPRINT `gold_fact_session_results` (26,264 rows, strictly `is_classified`-gated, `driver_age_at_race_years`, `is_home_race`, `is_home_region`), `gold_driver_circuit_history` (1,390), and `gold_sprint_vs_race_summary` (47).
- **Lakeflow Ops & UC File Lineage (PR #117, PR #119)**:
  - Three new DABs-governed Lakeflow Jobs in `resources/manual_jobs.yml`: `f1_2026_history_enrichment_job` (`enrich` + `export`), `f1_2026_delta_maintenance_job` (monthly `OPTIMIZE` + `VACUUM` + `DESCRIBE HISTORY`), and event-driven `f1_2026_event_driven_ingest_job` (`file_arrival` trigger on `/Volumes/<catalog>/<schema>/raw_telemetry/`, `PAUSED` during off-season).
  - Added `_metadata.file_modification_time` (`_source_modified_at`) alongside `_metadata.file_path` in `f1_medallion_pipeline.py`.
  - Added Pydantic v2 validation schemas in `artifact_schemas.py` for `circuit_dna_*`, `driver_circuit_history_*`, `sprint_vs_race_*`, and `constructor_reliability_*`.
- **2027 Leakage-Free Historical Affinity ML Features (`src/f1_predictions/features/historical_affinity.py`, PR #118)**:
  11 strictly temporal (`race_date < target_race_date`) features covering Sprint specialization, Bayesian-shrunk rookie experience & age curve, 3-year rolling constructor DNF & driver overtaking affinity, and `is_home_race`/`is_home_region` context (`build_gemini_affinity_context`), verified by strict temporal leakage unit tests.
- **FastAPI v1 Historical Cloud Intelligence Endpoints (`src/f1_predictions/api/history_router.py`, PR #119)**:
  - `GET /api/v1/circuits/{circuit_id}/dna`
  - `GET /api/v1/drivers/{driver_id}/career?circuit_id=...&session_type=ALL|RACE|SPRINT`
  - `GET /api/v1/constructors/{constructor_id}/reliability`
  - Hardened with `httpx` (HTTPS-only) and compile-time allowlists (`0` Bandit / `0` CodeQL alerts).
- **2027 Flagship Dashboard Visuals (PR #113, PR #120, PR #121)**:
  - `2026 Season Complete` Championship Hero card on `/` (`23 ROUNDS`, `ANT WDC P1`, `442 PTS`, `23/23 SYNCED`).
  - Interactive **World Calendar Geo Map** (`WorldCalendarMap.tsx`) plotting all 23 circuits by `latitude`/`longitude` with DNA signature filter pills and direct race links.
  - **Sprint vs Grand Prix Efficiency** panel (`SprintVsRacePanel.tsx`) with Drivers / Constructors toggle (`McLaren` casing normalized).
  - **Driver Circuit Track-Record Badges** (`PredictionsTable.tsx`) showing hybrid-era circuit wins/podiums pills (`5W·7P`) with most-recent-season disambiguation on 3-letter FIA code collisions (e.g., 2025 Verstappen vs 2014 Vergne on `VER`).

### Changed
- **Off-Season 2026 Pause & Clean DABs Sync (`databricks.yml`, PR #116)**:
  Paused `prod` recurring schedules (`schedule_pause_status: PAUSED`) after all 23/23 rounds of 2026 completed, added `sync.exclude` patterns, and gated online CI bundle validation on both `DATABRICKS_HOST` and auth credentials (`sp-f1-2026-cicd` OAuth verified live).
- **Personal Workspace Host Guard (PR #112)**:
  Pinned personal workspace `https://dbc-10b40c30-2dab.cloud.databricks.com` in `databricks.yml` and enforced host validation in `databricks/formula1_enrichment/run.py`.
- **46/46 Real Gemini Narratives**:
  Regenerated Round 22 (Qatar pre-race) and Round 23 (Abu Dhabi) in Databricks `prod` — 100% genuine Gemini reports across all 23 rounds (0 fallbacks) published to Supabase `f1-dashboard` (504 artifacts).

### Fixed
- **Public vs Private Bucket Routing (`databricks_entrypoint.py`, `dashboard_publish.py`, PR #115)**:
  Loaded `F1_S3_BUCKET_NAME=f1-dashboard` from Databricks `f1_secrets` and made `download_dashboard_bundle` + `publish_dashboard_data` prefer `F1_S3_BUCKET_NAME` while keeping `cloud_cache.py` strictly isolated on private `f1-cache`.
- **Supabase CDN Edge Cache Bypass (`dashboard_publish.py`, `fetch-dashboard-data.mjs`, PR #114)**:
  Set `CacheControl="no-cache, max-age=0, must-revalidate"` on all S3 uploads and added `?t=`/`?v=<manifest.generated_at>` cache-busting + 3-attempt retries on Vercel `prebuild`.
- **CI & Workflows Hardening (PR #113)**:
  Fixed `Dashboard E2E (Playwright)` on `pnpm` (`pnpm-lock.yaml`, removed conflicting `version: 10`), added `concurrency`/`timeout-minutes`, and switched automated sync workflows (`sync_calendar.yml`, `update_f1_data.yml`) to branch-protection-safe PR creation (`gh pr create`) with FastF1 retries.
- **Chrome QA Visual Polish (PR #120)**:
  Clean full driver names in `CircuitDNA.tsx` (`Max Verstappen`), graceful notice in `GapToLeaderChart.tsx` when `< 2` interval laps exist, and `Sauber` → `Audi` + `Unknown` cleanup in `PitStopEfficiency.tsx`.
- **Serverless PyArrow ABI Pin (PR #119)**:
  Pinned `numpy>=1.26.0,<2.0` in new manual DABs jobs to preserve Databricks Serverless PyArrow compatibility.

---

## [v6.13.2] - 2026-12-07

### Changed
- Documented definitive Vercel production URL (`https://f1-2026-predictions-beta.vercel.app/`) and strict Supabase `f1-dashboard` (public) vs `f1-cache` (private) storage isolation (PR #111).
- Committed R22–R23 actual/predicted summaries and track telemetry snapshots (PR #110).

---

## [v6.13.1] - 2026-12-07

### Fixed
- Applied security response headers (`X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, CSP, HSTS) across localized i18n routes and linked the security & R2 rotation runbook (PR #109).

---

## [v6.13.0] - 2026-12-07

### Added
- ML calibration accuracy loop (`model_accuracy_history.json` + `ModelAccuracyChart.tsx`), Pandera/Pydantic v2 artifact schema contracts (`artifact_schemas.py`), Cloudflare R2 / `F1_S3_*` storage runbook (`SECURITY_AND_STORAGE_R2.md`), and Playwright E2E suite (PR #97).
- **Circuit DNA panel on every race page** and initial `databricks/formula1_enrichment/` SQL pipeline.

### Fixed
- Event-name fallback for round-drift sessions (`_load_by_event_name_fallback`), Gemini insight preservation guard (`proven_strategy_insight`), and section toggle reset on SPA navigation (PR #96).

---

## [v6.12.0] - 2026-12-07

### Added
- **Constructors' Battle** lap-by-lap points gap visualization (`ConstructorsBattle.tsx`) and homepage **2026 Championship Standings** (Drivers + Constructors) tables.

---

## [v6.11.5] - 2026-12-02

### Fixed
- **Notify read a stale report tree (`databricks_entrypoint.py`)**: the notify
  task resolved the round from the git-committed `reports/` tree, while the
  production artifacts are written to the Unity Catalog bundle Volume. A round
  produced in the cloud but not yet committed (Qatar R22) was invisible, so the
  briefing logged `Detected R22 … has no local predictions; using latest
  available R21` and emailed the wrong race. `_resolve_reports_root` now prefers
  the Volume bundle and falls back to the committed tree, matching the
  precedence `run_export` already documents.
- **Missing R22 predictions (`reports/2026/Qatar_Grand_Prix/results/predictions.csv`)**:
  synced byte-for-byte from the published bundle so the committed fallback is
  complete as well.
- **Positional-only verdicts in the briefing (`databricks_entrypoint.py`)**: the
  notify task never resolved `F1_USERNAME`/`F1_PASSWORD`, so FastF1 loaded
  results anonymously, every timing endpoint failed, and `session.laps` raised
  `DataNotLoadedError`. The email therefore reported "lap-time accuracy pending"
  even for races with full lap data. Notify now loads the F1 account pair from
  `f1_secrets` before touching a session, exactly like the ingest task.

---

## [v6.11.4] - 2026-12-01

### Fixed
- **Telemetry hover guide (`TelemetryAndTrackMap.tsx`)**: only the Speed Trace
  drew the vertical hover cursor. Throttle and Gear moved the shared readout but
  showed no guide. All three charts now render the same dashed guide plus a
  marker on each driver's line, so the charts stay synchronised and legible.
- **Race briefing email (`email_builder.py`, `race_briefing.html.j2`)**: the
  Gemini report was pasted into the HTML as raw Markdown, producing a wall of
  literal `###`, `**`, and multi-paragraph bullets. The email is now an
  executive dashboard: verdict headline, KPI cards, accuracy bars with the
  model's acceptance bands, a predicted-vs-actual podium table with hit/miss
  badges, key-miss chips, and the narrative digested into at most three ordered
  sections with two short bullets each. It also links to the live dashboard.
- **Podium context (`databricks_entrypoint.py`)**: `run_notify` passed neither
  the predicted nor the actual podium, so the email could not show the
  comparison. Both are now derived from the same inner join that computes the
  verdict.

---

## [v6.11.3] - 2026-12-01

### Fixed
- **Telemetry chart colours (`TelemetryAndTrackMap.tsx`)**: team-mates share the
  same team colour (both Mercedes cars are `#27F4D2`), so Driver A and Driver B
  were hard to tell apart. The comparison driver keeps its team colour only when
  it is perceptually distant from the primary; otherwise it gets the most
  contrasting palette entry. Speed, throttle and gear traces now share a legend
  (solid = A, dashed = B), the throttle trace uses the driver colour instead of
  a fixed green, and the gear chart also draws Driver B.
- **Gemini `404 NOT_FOUND` (`master_pipeline.py`)**: preview models were called
  on the `v1` endpoint, which rejects them. The client now pins `v1beta`, and
  permanent `404`/`NOT_FOUND` responses fail fast to the fallback model instead
  of burning the retry/backoff window. The default stack moved to free-tier
  Flash (`gemini-3.6-flash` primary, `gemini-3.5-flash` fallback); Pro models
  require billing and otherwise return `429 RESOURCE_EXHAUSTED`.

### Changed
- README, `.env.example` and the GitHub workflows document/use the Flash
  defaults. Runbook §4.12 explains how to distinguish a model/endpoint `404`
  from a quota `429`.

---

## [v6.11.2] - 2026-12-01

### Fixed
- **Telemetry track map (`telemetry_track.py`)**: the report pipeline loads
  sessions with `telemetry=False`, so `session.car_data` was unloaded and every
  fastest-lap `get_telemetry()` call was skipped. Published
  `telemetry_track_round_*.json` artifacts therefore had circuit geometry but
  `drivers: []`. Telemetry is now loaded on demand inside
  `build_telemetry_and_track` (5 drivers x 120 samples per round).
- **Track map circuit resolution (`telemetry_track.py`)**: the `"spa"` keyword
  swallowed `"Spanish Grand Prix"`, so R14 published Spa's geometry instead of
  Madrid. Removed the ambiguous keyword, added adjective forms
  (`chinese`, `canadian`, `hungarian`, `spanish`) and normalized accents so
  `São Paulo` resolves. Monaco 2026 race position data ends before the race, so
  its outline and sample coordinates now come from the qualifying session's
  complete GPS (`fastf1_qualifying_pos_data`) while speed/throttle/brake/gear
  still come from the race's fastest laps.
- **Predicted tyre roster (`master_pipeline.py`)**: the Predicted Tyre
  Intelligence chart fabricated the generic two-stint strategy for every
  entry-list driver, including DNS entries the model never scored (PIA/HUL on
  R01). Predicted stints now use the same deduplicated, mean-lap-time roster as
  the Predicted table and lap chart; the Actual tyre chart drops DNS entries
  with no stints.

### Added
- **`--skip-ai` rebuild mode**: regenerates deterministic artifacts (charts,
  telemetry, tyre data) without calling Gemini, preserving existing narratives
  and tyre strategy insights. Used by the `f1_2026_rebuild_actuals_job` job so a
  chart/telemetry refresh no longer burns the Gemini daily quota or waits on
  `429` retries.

### Changed
- **Tracked 2026 summaries re-synced** from the published Supabase bundle
  (62 files): deduplicated predicted lap charts, predicted tyre rosters, actual
  tyre data, weather timestamps and the new R22 Qatar artifacts. Narrative
  `.md` files were already identical and were not overwritten.

---

## [v6.11.1] - 2026-11-28

### Fixed
- **Predicted lap chart roster (`master_pipeline.py`)**: Rounds 1-4 store
  `predictions.csv` per lap, so `generate_predicted_lap_data` drew dozens of
  duplicate lines per driver and ranked them by first appearance instead of
  the Predicted table order. Predictions are now aggregated by mean predicted
  lap time, deduplicated and filtered to scored drivers, matching the table
  roster and finishing order exactly (R01: 20 lines, R02: 18, R03-R05: 22).
- Regenerated and republished the 2026 dashboard bundle from the Databricks
  `dashboard_bundle` Volume, including the previously missing R17/R18
  summaries.

---

## [v6.11.0] - 2026-11-28

### Added
- **FastF1 telemetry & TUM Racetrack DB track map (`TelemetryAndTrackMap.tsx`)**:
  fastest-lap speed/throttle/brake/gear traces for the top classified drivers,
  resampled onto a uniform distance grid, plus surveyed circuit geometry with
  interactive synchronized cursor. Includes `telemetry_track.py`, the
  `getTelemetryTrack` reader and pipeline wiring in `master_pipeline.py`.
- TUM geometry falls back to FastF1 GPS coordinates when a 2026 circuit is not
  present in the Racetrack Database.

---

## [v6.10.0] - 2026-11-28

### Added
- **OpenF1 + Jolpica data sources**: new ingestion clients and pipeline
  integration.
- **Three dashboard charts**: `GapToLeaderChart`, `PitStopEfficiency` and
  `ChampionshipProgression`.

---

## [v6.9.1] - 2026-11-28

### Fixed
- **Predicted lap chart DNS regression**: the chart looped over the full
  entry-list union instead of the model-scored roster, so DNS drivers (HUL and
  PIA on R01; ALB, BOR, NOR and PIA on R02) appeared as phantom entries. It now
  iterates the predicted order only.

---

## [v6.8.4] - 2026-11-22

### Added
- **Official F1 Broadcast Constructor Logos (`TeamLogo.tsx`)**:
  - Created standalone SVG component `<TeamLogo />` covering all 11 2026 Formula 1 constructors (McLaren, Ferrari, Mercedes, Red Bull Racing, Aston Martin, Alpine, Williams, Racing Bulls, Haas, Sauber/Audi, and Cadillac).
  - Designed clean, inline vector marks matching official F1 TV broadcast graphics tower aesthetics.
- **Finishing Order Table Integration (`PredictionsTable.tsx`)**:
  - Embedded constructor logos directly into the `Driver` column beside driver abbreviations/names.
  - Streamlined table presentation by removing redundant status dots in favor of authentic team emblems.

---

## [v6.8.3] - 2026-11-21

### Fixed
- **Race Timeline Visualization (`RaceTimeline.tsx`)**:
  - Differentiated teammates with solid line (1st driver) vs dashed line (2nd driver).
  - Integrated official 2026 team colors (`OFFICIAL_TEAM_COLORS` and `OFFICIAL_DRIVER_TEAMS`) so that lines and legend entries always render in team branding (McLaren Papaya, Ferrari Red, Mercedes Teal, Red Bull Navy, Aston Martin Racing Green, etc.) instead of generic gray (`#888888`).
- **Predicted Lap Positions Generator (`master_pipeline.py`)**:
  - Resolved bug where pre-race simulation defaulted team to `TBD`, color to `#888888`, and starting position to 20 for all drivers, causing a uniform staircase effect.
  - Implemented realistic race progression dynamics: distinct starting grid positions, opening-lap battles (laps 1-3), stint-1 steady pacing, pit stop window drops and out-lap recoveries, and sprint to predicted final positions.
  - Regenerated and synced `predicted_lap_positions` for Rounds 19, 20, and 21 to Supabase S3 cloud storage.

---

## [v6.8.2] - 2026-11-21

### Fixed
- **Season-Wide Dynamic Lap Count**: Dynamically resolved circuit lap counts on race page from telemetry/simulation instead of hardcoded fallbacks.

---

## [v6.8.1] - 2026-11-21

### Fixed
- **Dashboard Hero Card CTA**: Resolved bug where clicking "View AI Intelligence Report" in the Next Grand Prix card (Las Vegas GP) redirected to the previous race (São Paulo GP). The button and status line now dynamically link to `nextRace` whenever pre-race intelligence and predictions are available (`isNextRaceAvailable`), with clear fallback to `latestAvailableRace`.

### Added
- **Round 21 (Las Vegas Grand Prix) Pre-Race Intelligence**:
  - Full virtual race simulation executed with Quantile Regression (P05/P50/P95) and LightGBM pace models.
  - Pre-race weather fetched via Open-Meteo for Las Vegas (AirTemp 9.4°C, TrackTemp 21.4°C, 0% rain).
  - Generated `predictions.csv`, `standings.csv`, `predicted_report_round_21.md`, `predicted_lap_positions_round_21.json`, `predicted_tyre_intelligence_round_21.json`, and `weather_intelligence_round_21.json`.
  - Synced all 10 artifacts to Supabase S3 bucket (`f1-cache/dashboard/2026/`) and triggered production rebuild on Vercel (26 static pages generated).

---

## [v6.8.0] - 2026-11-21

### Added

#### Track Segmentation Engine (`src/f1_predictions/features/track_segmentation.py`)
Implements the methodology from [@formulasteele](https://github.com/j5t3313/f1-strategy-sim) (Jemima Steele — [f1strategysim.com](https://www.f1strategysim.com/)):

- **`TrackCenterline`**: Builds a GPS-based reference centerline `C(s)` from X/Y position data.
  Orthogonal projection using line-segment closest-point formula (`u = clamp(dot/|v|², 0, 1)`)
  for sub-millimetre accuracy vs nearest-vertex approaches.
- **`find_braking_points()`**: Detects physical segment boundaries from telemetry `Brake` + `Speed`
  channels, mirroring the boundary-detection approach in f1-strategy-sim.
- **`validate_lap_quality()`**: Three Steele quality gates before a lap enters analysis:
  - Distance error < 1 % (GPS arc vs integrated speed)
  - Median deviation from centerline < 20 m
  - Segment reconstitution error < 15 ms vs transponder lap time
- **`compute_segment_times()`**: Interpolates elapsed time per physical micro-sector using
  `Distance` and `Time_s` telemetry channels, enabling localized grip/rain detection
  (e.g., T1→T4 impact visible 2 laps before full-lap signal — as demonstrated in the
  2026 São Paulo GP rain analysis).

#### Bayesian Quadratic Tyre Model (`src/f1_predictions/features/bayesian_tyre_model.py`)

- **`TyreParameters`** dataclass: `alpha` (base pace), `beta` (linear deg), `gamma` (quadratic
  deg), `sigma` (lap noise), `rho` (AR(1) autocorrelation), `max_life`.
- **`COMPOUND_PRIORS`**: Calibrated priors for 2026 Pirelli compounds C1–C5.
- **`remove_fuel_effect()`**: Strips 2026 regulation fuel mass penalty
  (92.5 kg start, 0.03 s/kg/lap correction per lap).
- **`fit_quadratic_degradation()`**: OLS polyfit degree-2 regression on cleaned stint data.
- **`solve_closed_form_stint_cost()`**: Analytical closed-form `E[T]` pit-window optimizer —
  no Monte Carlo loop needed; exact for the quadratic degradation family.
- **`generate_ar1_noise()`**: Autocorrelated lap-to-lap pace variance
  `ε_t = ρε_{t-1} + σ√(1-ρ²)·N(0,1)` for realistic tyre simulation.

#### Race Reports — R19 & R20 Full Pipeline Runs

- **Round 19 — Mexico City Grand Prix**: complete ingestion → simulation → `master_pipeline`
  → report cycle. 11 artifacts generated under `reports/2026/Mexico_City_Grand_Prix/results/`.
- **Round 20 — São Paulo Grand Prix**: FastF1 F1TV auth required (2026 season telemetry now
  gated); 71 laps, 22 drivers ingested. 12 artifacts under `reports/2026/Sao_Paulo_Grand_Prix/results/`.
- Summary snapshots for both rounds in `reports/2026/summaries/` (18 JSON/MD files).
- **332 artifacts** published to Supabase S3 `f1-cache/dashboard/2026/`; Vercel rebuild
  triggered (Job `FR4RUJIVDeBhOW28ywPe`); 25 static pages generated (R01–R20).

#### Dashboard — pnpm Migration (Security Hardening)

- Migrated dashboard package management from `npm` to **`pnpm` v10.5.2** via `corepack enable pnpm`.
- Added `pnpm-lock.yaml` at repo root.
- Mitigation for the [TanStack npm supply-chain compromise](https://tanstack.com/blog/npm-supply-chain-compromise-postmortem);
  `npm` is now banned for all dashboard operations per project security policy.

#### Tests

- `tests/unit/test_track_segmentation.py` — 5 unit tests, 92 % line coverage
- `tests/unit/test_bayesian_tyre_model.py` — 4 unit tests, 91 % line coverage
- Combined module coverage: **91.57 %** (threshold: ≥ 80 %)

### Changed

- **`.gitignore`**: Added `f1-strategy-sim-main/` (external reference repo, not part of codebase)
  and Node/workspace artifact entries.
- **`.env.example`**: Documented `F1_USERNAME` and `F1_PASSWORD` variables required for
  FastF1 F1TV authentication (mandatory for 2026+ season telemetry download).

### Fixed

- **`fix(features)`** (merged from `fix/traffic-exposure-compact-positions`):
  Keep traffic exposure position arrays in-bounds after compact filtering;
  prevents `IndexError` when a filtered lap has fewer than 3 position samples.
- **R20 event name shell encoding**: Previous pipeline run corrupted the event name to
  `"SM-CM-#o Paulo"` due to shell UTF-8 expansion. Corrected to `"São Paulo Grand Prix"` →
  `event_slug()` now generates `Sao_Paulo_Grand_Prix/` correctly.
- **`TrackCenterline` projection**: Switched from nearest-vertex (O(N) point search, ~5 m error
  at midpoints) to nearest line-segment projection for sub-mm accuracy.
- **`.env`**: Removed duplicate `F1_USERNAME`/`F1_PASSWORD` credential block introduced during
  manual edit; consolidated to single entry.

### Code Quality

| Check | Result |
|---|---|
| `ruff check` | ✅ All checks passed (13 auto-fixed + D107, E501, I001, F401 manually resolved) |
| `ruff format --check` | ✅ All files formatted |
| `mypy --strict` | ✅ No issues found in 4 source files |
| `pytest` new modules | ✅ 9 passed, 91.57 % coverage |
| `pytest` Databricks suite | ✅ 48 passed, 1 skipped |
| `pnpm build` (dashboard) | ✅ 25 static pages, clean |

---

## [v6.7.0] - 2026-11-14

> See git log for prior release notes. CHANGELOG.md introduced in v6.8.0 retroactively.

---

## [v6.6.1] - 2026-11-10

> Patch release. See git log.

---

## [v6.6.0] - 2026-11-07

> See git log.

---

<!-- older releases available via `git tag --sort=-version:refname` -->
