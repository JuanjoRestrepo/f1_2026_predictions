# F1 2026 Season Predictive Platform 🏎️📊🤖

[![Docker Build and Publish](https://github.com/JuanjoRestrepo/f1_2026_predictions/actions/workflows/docker.yml/badge.svg)](https://github.com/JuanjoRestrepo/f1_2026_predictions/actions/workflows/docker.yml)
[![Lint and Test](https://github.com/JuanjoRestrepo/f1_2026_predictions/actions/workflows/ci.yml/badge.svg)](https://github.com/JuanjoRestrepo/f1_2026_predictions/actions/workflows/ci.yml)
[![Latest Release](https://img.shields.io/badge/Release-v8.2.1-e10600.svg)](https://github.com/JuanjoRestrepo/f1_2026_predictions/releases/tag/v8.2.1)
[![Coverage](https://img.shields.io/badge/Coverage-%E2%89%A580%25-brightgreen.svg)](https://github.com/JuanjoRestrepo/f1_2026_predictions/actions/workflows/ci.yml)
[![Security Policy](https://img.shields.io/badge/Security-Policy-blue.svg)](SECURITY.md)

A production-grade, end-to-end MLOps platform designed to predict Formula 1 race dynamics across the 2026–2027 regulation era. Combines Databricks Lakehouse (Unity Catalog, Lakeflow Jobs, Medallion Star Schema, Liquid Clustering), XGBoost/LightGBM Stacking, FastAPI v1 historical endpoints, Google Gemini race narratives, and a Next.js (`pnpm`) F1 TV-inspired dashboard served 100% from cloud storage.

🌐 **Live Production Dashboard**: [https://f1-2026-predictions-beta.vercel.app/](https://f1-2026-predictions-beta.vercel.app/) · 📊 **1950–2026 Historical Hub**: [/history](https://f1-2026-predictions-beta.vercel.app/history)

📖 **Detailed System Architecture**: Databricks Lakehouse, Incremental Control Plane, DLT Medallion, `main.f1_history` Star Schema (19 tables), Quantile Regressors, FastAPI v1, DABs Lakeview Dashboard, Production Genie Space, and Next.js ISR architecture in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

🏛️ **Isolated Historical Star Schema (`main.f1_history`)**: 19 Silver/Gold Delta tables + stateful `pipeline_batch_control` ledger (1950–2026 FIA WDC/WCC Standings, All-Time Era-Adjusted Dominance, Circuit DNA, Sprint vs GP marts) with DQ assertions and Liquid Clustering in [databricks/formula1_enrichment/README.md](databricks/formula1_enrichment/README.md).

🤖 **Production Databricks AI/BI Genie Space**: `F1 Predictive Intelligence & Lakehouse Analyst` (`01f1f99ef8c816f2aec1b17dcba5b82c`) documented in [docs/GENIE_SPACE_PRODUCTION.md](docs/GENIE_SPACE_PRODUCTION.md).

🏷️ **Complete Version & Tag Trace (`v1.0.0` → `v8.2.1`)**: Every Git tag and release milestone from oldest to newest is preserved in [RELEASES.md](RELEASES.md) and [CHANGELOG.md](CHANGELOG.md).

📋 **Cloud-Native Serving Plan**: [docs/PLAN_CLOUD_NATIVE_SERVING.md](docs/PLAN_CLOUD_NATIVE_SERVING.md) · 🧭 **Race-Weekend Runbook**: [docs/RUNBOOK_RACE_WEEKEND.md](docs/RUNBOOK_RACE_WEEKEND.md) · 🔐 **Security & Storage Runbook (`gh-secure` + Supabase/R2)**: [docs/SECURITY_AND_STORAGE_R2.md](docs/SECURITY_AND_STORAGE_R2.md).

---

## 📸 Platform Interface Preview

### 1. Dashboard Header

![F1 Prediction Dashboard Header](images/dashboard/01_header_metrics.png)

### 2. Race Timeline & Global Standings

Interactive position chart with real-time "Predicted vs Actual" toggle.
![Race Timeline & Finishing Order](images/dashboard/02_timeline_order.png)

### 3. Tyre Strategy Intelligence

AI-driven stint analysis and business question engine for optimal pit-stop windows.
![Tyre Strategy Intelligence](images/dashboard/03_tyre_intelligence.png)

### 4. AI-Generated Race Narratives

Expert-level race reporting powered by configurable **`gemini-3.6-flash`** primary generation with **`gemini-3.5-flash`** fallback, analyzing telemetry residuals and strategic outcomes with professional engineering personas.
![AI Race Analysis](images/dashboard/04_ai_analysis.png)

---

## 🚀 Latest Release — [v8.2.1] (2026-12-24)

> For the complete chronological trace of all releases (`v1.0.0` → `v8.2.1`), see [RELEASES.md](RELEASES.md) and [CHANGELOG.md](CHANGELOG.md).

### 🛡️ Databricks Serverless v5 Parity & Security Remediation (`v8.2.1`)

- **Databricks Serverless v5 Ecosystem Sync (PR #192):** Locked `databricks-connect~=18.2.0` (`dev` group) + `[tool.databricks.environment] environment_version = "5"` in `pyproject.toml`/`uv.lock` (leaving `--no-dev` Docker containers untouched), upgraded all **8 DABs Lakeflow jobs** in `resources/jobs.yml` and `resources/manual_jobs.yml` from legacy `client: "2"` to `environment_version: "5"` (live-validated on `dev` & `prod`), and added `databricks.connect` skip guards to local-Spark unit tests (`test_lap_features_spark.py`, `test_silver_dedupe.py`).
- **6 Dependabot CVEs Eliminated (`0` Patchable Vulnerabilities):** Overrode **`parse5`** (`7.3.0 → ^8.1.1`, `CVE-2026-133245` HIGH 7.5) in root `package.json` (`pnpm audit --audit-level=high`: **0 vulnerabilities**), upgraded **`kaleido>=1.5.2`** (`1.3.0 → 1.5.2`, completely removing `orjson` and all 4 unpatched `orjson` CVEs including CRITICAL 9.8 `CVE-2026-120506`), and bumped **`sqlparse`** (`0.6.0 → 0.6.1`, `CVE-2026-112307`).

### 🎲 Previous Milestone — [v8.2.0] (2026-12-16) — CRN Monte Carlo Strategy Engine, Paired Bootstrap Regime Calibration & FIA Invariants

- **CRN Monte Carlo Race Strategy Engine (`src/f1_predictions/simulation/strategy_mc.py`):** Circuit-parameterized stochastic race simulator using **Common Random Numbers (CRN)** shared weather/SC/VSC schedules, Markov rain transitions, coupled compound↔wetness aquaplaning/overheating physics, 2026 sustainable-fuel budget enforcement (`92.5 kg` / `3.0 kg` reserve), FIA Art. 30.5 post-lap tyre crediting, and a 4-switch `run_sensitivity_audit()` harness.
- **Paired Bootstrap 95% CIs & Regime Calibration (`bootstrap_metrics.py`, `accuracy_history.py`):** Evaluates 2026 model calibration across realized race regimes (`Dry Green`, `Safety Car / VSC`, `Wet / Mixed`) with 95% percentile bootstrap confidence intervals surfaced in **`ModelAccuracyChart`**.
- **Dashboard Strategy Distribution & Cloud Sync (`TyreIntelligence.tsx`, `scripts/enrich_strategy_mc.py`):** Added Pydantic v2 `MonteCarloStrategyBlock` + `TyreIntelligencePayload` contracts, enriched all 23 rounds of 2026 predicted tyre summaries (win probabilities, paired 95% CI deltas vs optimal, SC pit-loss savings), published to `f1-dashboard`, and verified with Playwright E2E (`5/5` passing).

### 🌍 Previous Milestone — [v8.1.0] (2026-12-16) — Natural Earth Vector World Map, Geodesic Season Route & Public UI Polish

- **Natural Earth 110m Cartography (`WorldCalendarMap.tsx`, PR #186):** Upgraded the homepage World Championship Circuit Intelligence map from hand-drawn equirectangular polygons to bundled Natural Earth 110m vector cartography (`d3-geo` + `topojson-client` + `world-atlas`, zero external tile calls or CSP changes) with `geoNaturalEarth1` projection, dynamic host-country illumination, chronologically sorted great-circle season flight arcs, regional quick-focus presets (`World`, `Europe`, `Americas`, `Middle East`, `Asia-Pacific`), interactive zoom/pan, round stepper, and WCAG 2.2 AA keyboard-accessible circuit pins.
- **Mobile Navbar & Public-UI Hygiene (PR #184):** Fixed mobile navbar spacing (`390px`) and removed internal infrastructure identifiers from public-facing pages, guarded by Playwright E2E assertions (`5/5` passing).

### 🏛️ Previous Milestone — [v8.0.0] (2026-12-16) — Incremental Lakehouse Control Plane, FIA Historical Standings (1950–2026), `/history` Hub & DABs BI/Genie

- **Stateful Incremental Control Plane & Monotonic Delta `MERGE` (PR #179):** Added `main.f1_history.pipeline_batch_control` (`pending | in_progress | completed | failed`, `rows_processed`, `job_run_id`, `attempt_count`, `error_message`), idempotent Jolpica-F1 → Delta `MERGE` engine (`incremental_merge.py`), `f1_2026_incremental_history_orchestrator_job` (`condition_task` + `AT_LEAST_ONE_FAILED`), `table_update` trigger on `f1_2026_history_enrichment_job` (`PAUSED` off-season), and live backfill of all **23 completed 2026 rounds** (`Batch 2026_R23 COMPLETED`, `26,902` rows across `1950–2026`).
- **FIA-Accurate Standings & Era-Adjusted Dominance Gold Marts (PR #180):** Materialized `gold_driver_standings` (`3,131` rows), `gold_constructor_standings` (`1,107` rows, official WCC titles gated to `>= 1958`), `gold_driver_dominance` (`137` drivers), and `gold_constructor_dominance` (`58` constructors) fixing Sprint win/podium inflation and adding `era_adjusted_dominance_index` + Pydantic v2 artifact schemas.
- **Causal Championship Momentum ML Features & Gemini Context (PR #181):** Added 6 strictly causal (`race_date < target_race_date`) `float32` championship momentum features (`driver_prior_wdc_rank`, `constructor_prior_wcc_rank`, `driver_career_titles_prior`, `driver_era_dominance_prior`, `in_season_points_gap_to_leader`, `teammate_points_ratio_prior`) in `historical_affinity.py` and enriched Gemini pre-race context with active World Champions & title gaps.
- **FastAPI v1 Standings/Dominance/Rivalries & Next.js `/history` Hub (PR #182):** Added `GET /api/v1/standings/drivers`, `/standings/constructors`, `/dominance`, and `/rivalries`, plus the interactive 3-tab `/history` SSG page (Season Standings 1950–2026, All-Time Hall of Fame toggle, Head-to-Head Rivalry Explorer) with Playwright E2E coverage.
- **DABs 5-Page Lakeview AI/BI Dashboard & Production Genie Space:** Version-controlled `databricks/dashboards/f1_platform_intelligence.lvdash.json` via `resources/dashboards.yml` and provisioned live Production Genie Space `F1 Predictive Intelligence & Lakehouse Analyst` (`01f1f99ef8c816f2aec1b17dcba5b82c`, 9 isolated Unity Catalog tables).
- **Cross-OS DevEx Hardening (PR #172):** Added `.gitattributes` and `scripts/check_env.py --fix` (`env_doctor.py`) for deterministic Windows/macOS `.venv` & interpreter resolution.

### 📡 Previous Milestone — [v7.4.0] (2026-12-14) — OpenF1 6-Endpoint Expansion & Security Hardening

- **OpenF1 Fallbacks & Pit-Wall Intelligence (`v7.4.0`):** Expanded `openf1_client.py` with proactive `<= 2.5 req/s` pacing and 6 new endpoints (`/stints`, `/weather`, `/car_data`, `/location`, `/overtakes`, `/team_radio`), automatic FastF1 fallbacks in `master_pipeline.py` & `telemetry_track.py`, causal 2027 racecraft features (`features/racecraft.py`), interactive **`OvertakesRacecraft`** & **`TeamRadioPanel`** UI components (strict `livetiming.formula1.com` URL & `media-src` CSP allowlist), and **514 validated 2026 artifacts** published to `f1-dashboard`.

- **Zero-CVE Hardened Container (`v7.3.0`):** Consolidated single-layer `apt-get upgrade` + `autoremove`/`clean` and optimal `COPY --link` ordering in `Dockerfile`, verified by **Trivy `v0.36.0`** (`CRITICAL,HIGH`, `ignore-unfixed`) in `.github/workflows/docker.yml`.
- **Service-Principal DABs Deploy Workflow (`v7.3.0`):** Added `.github/workflows/deploy_databricks_bundle.yml` (`workflow_dispatch`, `staging`/`dev`/`prod`, optional `--force-lock`) using OAuth M2M Service Principal `sp-f1-2026-cicd` with offline + online validation and post-deploy job summary.
- **Zero Open Dependabot Alerts (`v7.2.0`):** Upgraded **`mlflow` (`3.15.1 → 3.18.1`)** across `pyproject.toml`, Databricks DABs jobs (deployed to `prod`), and `mlflow_utils.py` (`name="model"` LoggedModel API) plus **`cryptography` (`49.0.0 → 50.0.2`)** and **`orjson` (`3.13.0`)**.
- **OWASP Top 10 / API Top 10 Hardening (`v7.1.0`):** Zip Slip validation in `cloud_cache.py`, bounded batches/headers/CORS/error-masking/optional `X-API-Key` in FastAPI (`src/f1_predictions/api/main.py`), strict `urlTransform` on Markdown reports (`RaceReport.tsx`), hardened CSP, Bandit (`src/ scripts/`), Gitleaks, and blocking `pnpm audit --audit-level=high`.

### 🏁 Previous Milestone — [v7.0.0] (2026-12-11) — 2026 Season Finale (23/23 Synced) & 2027 Platform

- **2026 Season Complete (100% Cloud-Synced):** All **23/23 rounds** verified live on Vercel with **46/46 genuine Gemini narratives** (0 fallbacks), a new `2026 Season Complete` Championship Hero (`WDC: ANT · WCC: Mercedes`), and off-season `PAUSED` Databricks schedules ready for 2027 Round 1.
- **Isolated `main.f1_history` Medallion Star Schema:** 15 Delta tables (`silver_*`, `gold_dim_races`, `gold_dim_drivers`, `gold_dim_constructors`, unified Race+Sprint `gold_fact_session_results`, `gold_circuit_dna`, `gold_driver_circuit_history`, `gold_sprint_vs_race_summary`) with Liquid Clustering (`CLUSTER BY`), Delta CDF, DQ assertions (0 null PKs / 0 duplicates), `_metadata.file_modification_time` UC lineage, and 3 new DABs Lakeflow Jobs (`history_enrichment`, monthly `OPTIMIZE`/`VACUUM`, and event-driven `file_arrival`).
- **2027 Leakage-Free ML Features (`historical_affinity.py`):** 11 strictly causal (`race_date < target_race_date`) features covering Sprint specialization, Bayesian-shrunk rookie experience & age curve, 3-year circuit attrition/affinity, and `is_home_race`/`is_home_region` context.
- **FastAPI v1 Cloud Historical Endpoints (`history_router.py`):** `GET /api/v1/circuits/{circuit_id}/dna`, `GET /api/v1/drivers/{driver_id}/career`, and `GET /api/v1/constructors/{constructor_id}/reliability` — hardened with `httpx` + compile-time allowlists (0 Bandit / 0 CodeQL alerts).
- **2027 Flagship Dashboard Visuals (`pnpm`):** Interactive **World Calendar Geo Map**, **Sprint vs Grand Prix Efficiency** panel, **Driver Circuit Track-Record Badges** (`5W·7P`), and Chrome QA visual polish (`Max Verstappen` clean display names, graceful `GapToLeaderChart` empty state, `Sauber` → `Audi` normalization).
- **Cloud Storage Isolation & CI/CD Hardening (`gh-secure`):** Public `f1-dashboard` bucket (`F1_S3_BUCKET_NAME`, `Cache-Control: no-cache, max-age=0, must-revalidate`, 504 validated artifacts) cleanly isolated from private `f1-cache`; `pnpm` Playwright E2E green on every PR; live online DABs validation authenticated via personal Service Principal `sp-f1-2026-cicd`.

---

## 🌟 Key Features

- **Industrialized Inference API**: FastAPI microservice serving lap-time predictions from `/predict`, published as a container image. It is a manual, local surface: the deployed product is the dashboard (built by Vercel from source) and the scheduled pipeline runs on Databricks, so nothing consumes the image.
- **⚡ Databricks Lakehouse & DLT**: Production-grade Medallion architecture (Bronze/Silver/Gold) deployed via Databricks Asset Bundles (DABs) on Serverless compute.
- **🎯 Unity Catalog & MLflow 3**: Automated experiment tracking and `@champion` / `@challenger` model promotion in Unity Catalog.
- **🔄 Autonomous Workflow (Event-Driven)**: The system operates on a professional, autonomous cycle via GitHub Actions & Databricks Lakeflow Jobs:
  1. **Friday @ 18:00 UTC**: **Pre-Race Mode**. Runs ML simulations to generate the "Prediction Preview" briefing.
  2. **Monday @ 09:00 UTC**: **Post-Race Mode**. Syncs actual results, calculates MAE/Accuracy, and sends the "Race Verdict" audit.
  3. **Wednesday @ 09:00 UTC**: **Safety Sync**. Re-verifies data in case of official delays.
- **Multi-Channel Intelligence Dispatch**: Automated race briefings delivered via F1-branded HTML emails and Discord cards.
- **Multi-Platform Docker Infrastructure**: `amd64` and `arm64` images published to GHCR on version tags. The two platforms are built in parallel and cross-compiled — the dependency install runs on the native builder and selects wheels for the runtime architecture — then the resulting image is smoke-tested by digest (`/health` must return `200`) before the workflow finishes.
- **2026 Regulation Awareness**: Custom feature engineering including `Era Normalization` (adjusting historical times to 2026 rules) and `PU Strain Index`.
- **Track Evolution Intelligence**: Captures "rubbering-in" effects through rolling pace potential analysis.
- **Differentiated Analysis**: Unique AI narratives for both **Actual Results** (post-race debrief) and **Predicted ML Simulations** (pre-race forecasting).

### 🧠 Advanced Predictive Engine (v4.4.0+)

- **Meta-Learning (Stacking)**: Blends XGBoost and LightGBM base models using a Bayesian Ridge meta-regressor, achieving exceptional sub-0.150s MAE precision.
- **Leak-Free Validation**: Internal 5-fold cross-validation ensures meta-models train without data leakage.

### 🤖 Autonomous Orchestration (v4.3.0+)

Race-weekend orchestration is owned by a **single scheduler: Databricks Lakeflow Jobs** (`resources/jobs.yml` → `f1_2026_race_predictions_job`, Quartz cron `0 0 6 ? * SUN-MON` UTC). One orchestrator means one source of truth — no duplicate briefings and no racing git writes from competing schedulers.

The job chains serverless tasks:

1. **`ingest_race_telemetry`** — pulls the just-completed round's FastF1 laps into the Unity Catalog Volume `/Volumes/<catalog>/<schema>/raw_telemetry` (the real Bronze drop).
2. **`run_medallion_pipeline`** — Lakeflow Spark Declarative Pipeline: Bronze (Auto Loader over the Volume) → Silver (DLT quality expectations) → Gold (driver feature aggregates).
3. **`train_and_register_champion`** — trains the pace regressor and promotes `@champion` in Unity Catalog **only when the candidate beats the incumbent champion's CV RMSE**; otherwise it registers `@challenger`.
4. **`dispatch_notifications`** — sends the post-race Gmail/Discord verdict briefing.
5. **`export_dashboard_data`** — publishes the season's `reports/<season>` bundle to object storage so the web dashboard refreshes (runs in parallel with notifications; non-fatal).

The old GitHub Actions Friday/Monday/Wednesday cron and the Trigger.dev scheduled tasks have been retired; the GitHub Actions race workflow is kept as a **manual fallback** ("Run workflow" in the Actions UI) for replaying a run by hand.

### 📡 Databricks → Dashboard Serving Path

With orchestration owned by Databricks, the cloud job is also the **producer** for the web dashboard. The channel has two halves:

1. **Publish (Databricks)** — the `export_dashboard_data` task runs `databricks_entrypoint.py --run-mode export`, which collects `reports/<season>/**` (including Gold Star Schema JSON marts from `main.f1_history`) and uploads them to the public read-only bucket `f1-dashboard` (`F1_S3_BUCKET_NAME`, isolated from the private `f1-cache` FastF1 bucket) with `Cache-Control: no-cache, max-age=0, must-revalidate`:

   ```text
   dashboard/<season>/manifest.json                  ← written LAST: completeness signal (504 files)
   dashboard/<season>/circuit_dna_<season>.json      ← Circuit DNA + geo coordinates
   dashboard/<season>/driver_circuit_history_*.json  ← Hybrid-era driver track records
   dashboard/<season>/sprint_vs_race_<season>.json   ← Sprint vs GP efficiency split
   dashboard/<season>/constructor_reliability_*.json ← Constructor DNF & sprint stats
   dashboard/<season>/<relative path>                ← mirrors reports/<season>/ exactly
   ```

   Only Pydantic/Pandera-validated artifact types are published (`.json`, `.csv`, `.md`, `.png`, `.svg`, `.html`, `.txt`).

2. **Consume (dashboard — `pnpm`)** — the Next.js build pulls the bundle back into `reports/<season>/` before `next build`, via `dashboard/scripts/fetch-dashboard-data.mjs` (`prebuild`) with CDN cache-busting (`?t=` / `?v=manifest.generated_at`), `cache: "no-store"`, and 3-attempt exponential retry. All frontend dependency management strictly uses **`pnpm`** (`pnpm --filter dashboard run build`, never `npm`), aligned with `gh-secure` (CodeQL, Dependabot, Bandit, `SECURITY.md`).

Enable consumption by pointing the dashboard at the published bundle:

```bash
F1_DASHBOARD_DATA_BASE_URL=https://<project>.supabase.co/storage/v1/object/public/<bucket>/dashboard/2026
# F1_DASHBOARD_DATA_TOKEN=...        # optional, for private buckets
# F1_DASHBOARD_SEASON=2026           # default 2026
# F1_DASHBOARD_DATA_STRICT=1         # fail the build instead of falling back
```

Left unset, the sync is a no-op and the dashboard uses the committed `reports/` files — so local development and existing deployments are unaffected.

> **Current limitation / planned migration:** `export_dashboard_data` publishes the committed `reports/` tree; it does **not** generate a new prediction. The local Gold and `scripts/simulate_race.py` are still the producer. The Phase 22 plan in [docs/PLAN_CLOUD_NATIVE_SERVING.md](docs/PLAN_CLOUD_NATIVE_SERVING.md) tracks moving inference and export into Databricks, with the current 70-feature model preserved until a shadow comparison validates any replacement.

### 🧱 Databricks Lakehouse Deployment (DABs)

Three targets share one workspace and are isolated by Unity Catalog schema:

| Target | Unity Catalog location | Schedule | Purpose |
|---|---|---|---|
| `dev` | `main.race_pace` | paused | Developer iteration |
| `staging` | `main.f1_2026_staging` | paused | Shared integration check |
| `prod` | `main.f1_2026_prod` | Fri–Mon 06:00 UTC | Production run |

The workspace metastore has no default storage root, so standalone catalogs
cannot be created from the CLI. Each environment therefore uses a dedicated
schema inside the existing `main` catalog, with its own `raw_telemetry` Volume.

The Volume must contain the 12-column Bronze contract written by
`volume_ingest.build_bronze_laps` (or by the job's `ingest_race_telemetry`
task). Do not seed it with raw FastF1 frames: their `LapStartDate` is
`TIMESTAMP(NANOS)`, which Spark's Parquet reader rejects before the Bronze
select can project it away.

1. Validate and deploy a target:
   ```bash
   databricks bundle validate --target staging
   databricks bundle deploy --target staging
   ```
2. Run the race-weekend workflow:
   ```bash
   databricks bundle run --target staging f1_2026_race_predictions_job
   ```
3. Promote the same, validated commit to production:
   ```bash
   databricks bundle validate --target prod
   databricks bundle deploy --target prod
   ```

The production schedule is defined as `UNPAUSED` in `databricks.yml`. Do not
activate it until the target's first pipeline full refresh and job run have
succeeded; use `--var="schedule_pause_status=PAUSED"` for a controlled first
deploy, then redeploy without the override.

### 🛠️ Core Engine Setup

1. **Environment**: Ensure you have `uv` installed.
2. **Sync**: `uv sync`
3. **API Keys**: Add `F1_GEMINI_API_KEY` (and, for Databricks runs, your workspace credentials) to your `.env`.
4. **Gemini Models**: The default AI narrative stack is `F1_GEMINI_MODEL=gemini-3.6-flash` with `F1_GEMINI_FALLBACK_MODEL=gemini-3.5-flash` (both included in the free API tier). Preview/Pro models such as `gemini-3.1-pro-preview` are only served on the `v1beta` endpoint and require billing; without it they return `429 RESOURCE_EXHAUSTED`. To use Pro, enable billing and set `F1_GEMINI_MODEL=gemini-3.1-pro-preview`.

### 🛠️ Technical Retrospective & Lessons Learned

- **The "Headless" Dependency Trap**: Encountered a build failure where `kaleido` (the static chart engine) required Linux system libraries (`libnss3`, `libatk`, etc.) that were missing in the slim Docker image. Resolved by adding a dedicated graphics-dep layer to the `Dockerfile`.
- **CI Linting Granularity**: Discovered that `ruff check` passes don't guarantee `ruff format --check` passes. Standardized the local development workflow to always run `uv run ruff format` before pushing to avoid CI blocking.
- **Strategy Pattern Payoff**: The decision to use the Strategy Pattern for notifications allowed us to pivot from a simple print statement to a full Gmail/Discord integration in under an hour without touching core business logic.

---

### 🏗️ Platform Architecture

```text
├── .github/workflows/       # CI/CD Automation (Docker & CI)
├── databricks.yml           # Databricks Asset Bundle (DABs) Root Config
├── databricks_entrypoint.py  # Databricks Lakeflow Job Entrypoint
├── resources/               # DABs Resource Definitions (Jobs & Pipelines)
│   ├── jobs.yml             # 5-Task Lakeflow Orchestration Workflow
│   ├── pipelines.yml        # Delta Live Tables (DLT) Medallion Pipeline Spec
│   └── volumes.yml          # Unity Catalog Volume for raw FastF1 telemetry
├── src/f1_predictions/      # Core Python Package (ML, API, Databricks)
│   ├── api/                 # FastAPI Inference Service
│   ├── databricks/          # DLT Medallion Pipeline & MLflow 3 UC Integration
│   ├── features/            # Feature Engineering (Reliability, Evolution, Era)
│   ├── modeling/            # Optuna Tuning & Training Logic
│   └── models/              # Model Persistence & Base Classes
├── dashboard/               # Next.js 15 Web Application
├── Dockerfile               # Multi-stage Optimized Build
├── data/outputs/models/     # Production Model Artifacts (*.joblib)
├── scripts/                 # Master Pipeline (Orchestrator)
└── tests/                   # Pytest suite (>80% coverage)
```

---

## 🚀 Execution Workflow

### 1. Inference API (Docker)

Pull and run the service locally without installing the project:

```bash
docker pull ghcr.io/juanjorestrepo/f1_2026_predictions:latest
docker run -p 8000:8000 ghcr.io/juanjorestrepo/f1_2026_predictions:latest
```

Access the API docs at `http://localhost:8000/docs`.

Images are published **only on version tags**, so `latest` always corresponds to a
release (semver and short-SHA tags are published alongside it). `amd64` and `arm64`
manifests are both available and Docker selects the right one for your machine; to
force one, pass `--platform linux/arm64` (or `linux/amd64`) to `docker run`.

Two things are worth knowing about this artifact:

- **Nothing in the deployed stack consumes it.** The dashboard is built by Vercel
  from source and the scheduled pipeline runs on Databricks serverless compute, so
  the image exists for local and manual use.
- **It is smoke-tested as part of publishing.** Each platform's image is started by
  digest and must answer `GET /health` with `200` before the workflow is allowed to
  succeed. Build success alone is not evidence the image runs.

### 2. Local Development

```bash
uv sync
uv run uvicorn f1_predictions.api.main:app --reload
```

### 3. Update Race Data

To ingest and analyze any Grand Prix (e.g., Canada Round 5, Spain Round 6):

```bash
uv run scripts/master_pipeline.py --round [ROUND_NUM]
```

---

## 🛠️ Technical Stack

- **ML & Inference**: `FastAPI`, `XGBoost`, `LightGBM`, `Scikit-Learn`, `SHAP`, `Joblib`
- **AI**: `google-genai` (`gemini-3.1-pro-preview` primary, `gemini-3.5-flash` fallback)
- **Frontend**: `Next.js 15 (Pages)`, `TypeScript`, `Tailwind CSS`, `Recharts`, `pnpm` (Workspace & Package Management)
- **Security & Governance**: `gh-secure` (GitHub Security Lab: CodeQL SAST, Dependabot, PVR Security Policy, PR Rulesets)
- **DevOps & Cloud**: `Databricks DLT`, `Unity Catalog`, `Docker (Buildx)`, `GitHub Actions`, `uv`
- **Data Source**: `FastF1 API` & `Open-Meteo Weather API`

---

**Author**: Juan Jose Restrepo Rosero  
**Philosophy**: "Data is just noise without strategy." This platform focuses on converting complex ML residuals into actionable racing intelligence.

---

## 🔮 Future Vision: The "Invincible" Race Agent

The long-term vision for this platform is to move beyond scheduled reporting and into **Durable Agentic Orchestration**. Built on **Databricks Lakeflow Jobs** and Lakeflow Spark Declarative Pipelines, we aim to build a "Live Race Assistant" capable of:

- **Durable State**: Handling multi-hour race events with automatic retries and state persistence across API failures or system restarts.
- **Human-in-the-Loop**: Transitioning to a model where the AI proposes strategic shifts (e.g., "Box now for Intermediates") and waits for human validation before broadcasting briefings.
- **Multi-Agent Coordination**: Scaling to a swarm of specialized agents (Strategy, Weather, and Telemetry) that collaborate via a central durable execution bus.

---

Operational note (Databricks):

- `databricks_entrypoint.py` is the single entry point for every Lakeflow job task (`--run-mode {ingest,train,notify,export}`). It resolves `src/` onto `sys.path` relative to its own location, so it works regardless of the driver's working directory.
