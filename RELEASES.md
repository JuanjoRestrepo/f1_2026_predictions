# F1 2026/2027 Predictions — Release Notes & Complete Tag Trace

## 🏷️ Complete Chronological Tag Index (Oldest → Newest)

| Tag | Date | Commit | Milestone |
|---|---|---|---|
| `v1.0.0` | 2026-05-03 | `72747b3` | Initial FastF1 pipeline & XGBoost prototype |
| `v2.0.0` | 2026-05-03 | `accedca` | Modular cleaning, feature pipeline & Next.js dashboard |
| `v2.1.0` | 2026-05-03 | `cca7631` | Race timeline & tyre intelligence visualizations |
| `v2.2.2` | 2026-05-03 | `a68b3ec` | Dashboard routing & summary loader fixes |
| `v3.0.0` | 2026-05-05 | `956ae62` | LightGBM quantile ensemble & Gemini AI narratives |
| `v4.0.0` | 2026-05-05 | `501414a` | Industrialization, FastAPI serving & Docker multi-arch |
| `v4.1.0` | 2026-05-05 | `e2e9d44` | Autonomous Friday Pre-Race & Monday Post-Race cycles |
| `v4.1.1` | 2026-05-05 | `50cb0f1` | Pre-race fallback & workflow stability fix |
| `v4.2.0` | 2026-05-05 | `a57c08f` | High-Fidelity UI typography & readability overhaul |
| `v4.3.0` | 2026-05-08 | `5cfb28b` | Automated multi-channel briefings (Gmail + Discord) |
| `v4.4.0` | 2026-05-12 | `f1f035a` | Bayesian Ridge stacking meta-regressor |
| `v4.4.1` | 2026-05-12 | `430e565` | Stacking artifact & report alignment fix |
| `v4.4.2` | 2026-05-20 | `722dd23` | Era normalization & track evolution refinements |
| `v4.4.3` | 2026-05-25 | `b44f386` | Automated Fastest Lap & KaTeX LaTeX rendering |
| `v4.4.4` | 2026-05-28 | `5d87751` | Strict pre-commit (`ruff`, `mypy`, `pytest`) & security fixes |
| `v4.4.5` | 2026-06-03 | `1b1aaa5` | Dependency hygiene & mid-season sync |
| `v4.5.0` | 2026-06-03 | `efb1577` | Enhanced weather & reliability features |
| `v5.0.0` | 2026-06-05 | `d322b34` | Cloud-first pipeline architecture & `pnpm` migration |
| `v5.1.0` | 2026-06-05 | `d4c8c6e` | Back-to-Main navigation & calendar auto-sync |
| `v6.1.0` | 2026-08-23 | `46cb8f5` | Databricks Lakehouse DABs, DLT Medallion & Race-Weekend gate |
| `v6.2.0` | 2026-08-23 | `1c3dc68` | Structured Gemini reports & Barcelona/Spanish alias resolution |
| `v6.2.1` | 2026-08-23 | `bdf2943` | Dutch GP (R12) pre-race simulation artifacts |
| `v6.3.0` | 2026-10-04 | `c082be1` | Madrid GP, dynamic EWMA priors, UC `@champion` & `gh-secure` |
| `v6.4.0` | 2026-10-17 | `4c87975` | Single Databricks orchestrator & S3 → Vercel serving path |
| `v6.4.1` | 2026-10-17 | `d97bdd4` | Per-circuit pace normalization, offline DABs validator & key rotation |
| `v6.5.0` | 2026-10-17 | `cda1848` | Dispersion tripwire & runnable multi-arch GHCR container |
| `v6.6.0` | 2026-10-17 | `402116b` | Measured traffic exposure (`traffic_ahead_s`, `traffic_nearest_s`) |
| `v6.6.1` | 2026-10-18 | `07016cc` | Model lifecycle gaps closed & serving artifact sidecar |
| `v6.7.0` | 2026-10-18 | `20bb094` | Versioned lap-level DLT/Pandas contract v1 (`lap_features_gold`) |
| `v6.8.0` | 2026-11-21 | `41a1974` | Full cloud-native simulation & report generation on Databricks |
| `v6.8.1` | 2026-11-21 | `734fc6a` | Cloud report bundle Volume seeding & fallback hardening |
| `v6.8.2` | 2026-11-21 | `b590210` | Pre-race workflow & Las Vegas (R21) roster alignment |
| `v6.8.3` | 2026-11-21 | `e2afbaf` | FastF1 authenticated session loading via Databricks `f1_secrets` |
| `v6.8.4` | 2026-11-22 | `b466bab` | Post-race rebuild workflow & actual chart fidelity |
| `v6.9.0` | 2026-11-24 | `02aef23` | OpenF1 Gap-to-Leader & Pit Stop Efficiency visualizations |
| `v6.9.1` | 2026-11-27 | `4e4b530` | Gap-to-Leader & Pit Stop resilience fixes |
| `v6.10.0` | 2026-11-27 | `4830e03` | Jolpica Championship Standings progression |
| `v6.11.0` | 2026-11-28 | `d0f9a26` | Phase 2B: Telemetry & Interactive Track Map (`TelemetryAndTrackMap`) |
| `v6.11.1` | 2026-11-29 | `88febc0` | Track map rendering & driver selector refinements |
| `v6.11.2` | 2026-12-01 | `08330f7` | Qatar (R22) pre-race predictions & telemetry alignment |
| `v6.11.3` | 2026-12-01 | `8f8b8f6` | Perceptual teammate colors & Gemini `v1beta` Flash stack |
| `v6.11.4` | 2026-12-01 | `0f34508` | Synchronized telemetry hover guide & HTML executive email briefing |
| `v6.11.5` | 2026-12-01 | `ab455b1` | Volume-first notify root & authenticated FastF1 verdict timing |
| `v6.12.0` | 2026-12-06 | `7829c57` | Constructors' Battle lap-by-lap gap & Homepage Championship Standings |
| `v6.13.0` | 2026-12-06 | `a8de6a5` | ML calibration loop, Pydantic/Pandera schemas, Circuit DNA & Playwright E2E |
| `v6.13.1` | 2026-12-06 | `1266f71` | Security headers across i18n routes & R2/security runbook |
| `v6.13.2` | 2026-12-06 | `ec5bd26` | Definitive Vercel production URL & public/private bucket isolation docs |
| `v7.0.0` | 2026-12-11 | `bbed78d` | 2026 Season Finale (23/23, 46/46 Gemini) & 2027 Lakehouse / ML / API / Dashboard Platform |
| `v7.1.0` | 2026-12-13 | `4279e10` | OWASP Top 10 / API Top 10 hardening (Zip Slip, FastAPI bounds/auth, Markdown XSS, CSP, Gitleaks & pnpm audit) |
| `v7.2.0` | 2026-12-13 | `659615f` | MLflow 3.18.1 + Cryptography 50.0.2 Migration (0 Dependabot Alerts), Trivy v0.36.0 & Docs Sync |
| `v7.3.0` | 2026-12-13 | `2f5b73a` | Dockerfile OS Hardening (0 Trivy HIGH/CRITICAL) & Manual Service-Principal DABs Deploy Workflow |
| `v7.4.0` | 2026-12-14 | `daf9203` | OpenF1 Full Endpoint Expansion (`/stints`, `/weather`, `/car_data`, `/location`, `/overtakes`, `/team_radio`) + Racecraft & Team Radio UI |
| `v8.0.0` | 2026-12-16 | `f48a334` | Incremental Control Plane & Monotonic `MERGE`, FIA 1950–2026 Standings/Dominance Marts, Causal Momentum Features, FastAPI v1 + `/history` Hub, DABs Lakeview Dashboard & Production Genie Space |
| `v8.1.0` | 2026-12-16 | `a1df7b9` | Natural Earth 110m Vector Cartography World Map (`d3-geo` + `world-atlas`), Geodesic Season Route, Regional Camera Zoom, Mobile Navbar Polish & Zero Internal-Infra Disclosure |
| `v8.2.0` | 2026-12-16 | `70e183f` | CRN Monte Carlo Stochastic Race Strategy Engine (`strategy_mc.py`), Paired Bootstrap 95% CIs & Regime Calibration (`dry_green`/`safety_car`/`wet_mixed`), FIA Art. 30.5 / 2026 Fuel Sensitivity Audit & Dashboard UI |
| **`v8.2.1`** | **2026-12-24** | _HEAD_ | **Databricks Serverless v5 Ecosystem Sync (8 DABs jobs + `databricks-connect~=18.2.0`), Local Spark Test Guards & 6 Dependabot CVE Patches (`parse5@^8.1.1`, `kaleido>=1.5.2` removing `orjson`, `sqlparse 0.6.1`)** |

---

## [v8.2.1] - 2026-12-24
### 🛡️ Databricks Serverless v5 Parity & Security Remediation (PR #192)
- **Databricks Serverless v5 Ecosystem Sync:** Committed `databricks-connect~=18.2.0` (`dev` group) + `[tool.databricks.environment] environment_version = "5"` in `pyproject.toml` / `uv.lock` (zero impact on `--no-dev` Docker builds) and upgraded all 8 DABs Lakeflow jobs across `resources/jobs.yml` and `resources/manual_jobs.yml` from legacy `client: "2"` to `environment_version: "5"`, verified live via `databricks bundle validate` on both `dev` and `prod`.
- **Dependabot CVE Remediation (6/8 Alerts Closed):**
  - Patched **`parse5`** (`7.3.0 → ^8.1.1`, `CVE-2026-133245` HIGH 7.5) via `pnpm.overrides` in root `package.json`, restoring `pnpm audit --audit-level=high` to **0 vulnerabilities** and unblocking `CI/Dashboard E2E` (29/29 static pages built).
  - Upgraded **`kaleido`** (`1.3.0 → 1.5.2`, floor pinned at `kaleido>=1.5.2`), removing `orjson` completely from `uv.lock` and eliminating all 4 unpatched `orjson` CVEs (`CVE-2026-120506` CRITICAL 9.8, `CVE-2026-111186` HIGH 8.4, `CVE-2026-111182` HIGH 8.2, `CVE-2026-111189` MEDIUM 6.8).
  - Upgraded **`sqlparse`** (`0.6.0 → 0.6.1`, `CVE-2026-112307` MEDIUM).
  - Triaged the 2 remaining unfixed upstream advisories (`lightgbm <= 4.7.0` and `pillow <= 13.0.0`) as SSVC `Track*` with zero untrusted reachability in this codebase.
- **Local Spark Test Resilience:** Added `importlib.util.find_spec("databricks.connect")` skip guards to `tests/unit/test_lap_features_spark.py` and `tests/unit/test_silver_dedupe.py` so pytest runs cleanly in both `setup-local` and CI environments.

---

## [v8.2.0] - 2026-12-16
### 🎲 CRN Monte Carlo Stochastic Strategy Engine, Bootstrap Regime Calibration & FIA Invariants
- **CRN Monte Carlo Strategy Simulator (`src/f1_predictions/simulation/strategy_mc.py`):** Pre-draws shared exogenous race schedules (Markov weather chain, wet-coupled SC/VSC neutralizations, AR(1) lap noise, dirty air) per seed so candidate strategies (`1-Stop M→H`, `1-Stop S→H`, `2-Stop S→M→H`, `2-Stop M→H→M`, `Adaptive Forecast`) are compared via paired Common Random Numbers grounded in `configs/config.yaml`.
- **Strict Physical & Regulatory Invariants + Sensitivity Audit:** Enforces 2026 sustainable fuel reserve (`92.5 kg` start / `3.0 kg` reserve), coupled compound↔wetness aquaplaning & overheating physics, and FIA Sporting Regulations Art. 30.5 post-lap tyre crediting, verified by `run_sensitivity_audit()` and 11 unit/invariant tests (`tests/unit/test_strategy_mc.py`, `test_bootstrap_metrics.py`).
- **Paired Bootstrap 95% CIs & Regime Calibration (`bootstrap_metrics.py`, `accuracy_history.py`):** Evaluates all 23 completed 2026 rounds with 95% percentile bootstrap confidence intervals and realized regime breakdown (`dry_green` 14 races, `safety_car` 5 races, `wet_mixed` 4 races).
- **Dashboard & Cloud Serving (`TyreIntelligence.tsx`, `ModelAccuracyChart.tsx`, `scripts/enrich_strategy_mc.py`):** Added Pydantic v2 `TyreIntelligencePayload` + `MonteCarloStrategyBlock` contracts, enriched all 23 rounds of 2026 predicted tyre summaries, published to `f1-dashboard`, and rendered interactive Strategy Distribution & Regime Calibration cards (5/5 Playwright E2E passing).
- **World Map Caption Hygiene (PR #188):** Cleaned technical projection text from `WorldCalendarMap.tsx` footer.

---

## [v8.1.0] - 2026-12-16
### 🌍 Natural Earth Vector World Map, Geodesic Season Route & Public UI Polish
- **Natural Earth 110m Cartography (`WorldCalendarMap.tsx`, PR #186):** Replaced hardcoded equirectangular continent polygons with bundled Natural Earth 110m TopoJSON (`d3-geo` + `topojson-client` + `world-atlas`, zero external tile servers or CSP changes), using `geoNaturalEarth1` projection, Antarctica cropping, dark ocean radial gradient, and crisp coastline/border meshes.
- **Host-Country Illumination & Geodesic Route:** Sorted circuits chronologically (`R01 → R23`) to draw true spherical great-circle flight arcs across the antimeridian, highlighting the active arrival leg in F1 red and illuminating the host country polygon in the active circuit's DNA color.
- **Regional Quick-Focus Presets & Accessibility:** Added one-click camera views (**World · Europe · Americas · Middle East · Asia-Pacific**), `+/−/Reset` zoom and drag-pan, inverse-scaled markers/strokes, viewport-clamped active callout pills, directional label separation for co-located Spanish rounds (`R07`/`R14`), `Prev / Next` round stepping, and WCAG 2.2 AA keyboard navigation. Synced `reports/2026/circuit_dna_2026.json` with coordinates and extended Playwright E2E coverage on `/`.
- **Mobile Navbar & Public-UI Hygiene (PR #184):** Prevented mobile brand/History overlap at `390px` and removed internal infrastructure naming from public dashboard surfaces, enforced by Playwright E2E guards.

---

## [v8.0.0] - 2026-12-16
### 🏛️ Incremental Lakehouse Control Plane, FIA Historical Standings (1950–2026), `/history` Hub & DABs AI/BI
- **Incremental Control Plane & 2026 Backfill (PR #179):** Added `main.f1_history.pipeline_batch_control` (`pending | in_progress | completed | failed`), idempotent Jolpica-F1 → Delta `MERGE` (`incremental_merge.py`), `f1_2026_incremental_history_orchestrator_job` (`condition_task` + `AT_LEAST_ONE_FAILED`), `table_update` trigger on `f1_2026_history_enrichment_job` (`PAUSED` off-season), and live 23-round 2026 backfill (`26,902` rows spanning `1950–2026`).
- **FIA Standings & Era-Adjusted Dominance Gold Marts (PR #180):** Materialized `gold_driver_standings` (`3,131` rows), `gold_constructor_standings` (`1,107` rows, official WCC titles `>= 1958`), `gold_driver_dominance` (`137` drivers), and `gold_constructor_dominance` (`58` constructors) with Pydantic v2 artifact schemas and DQ assertions.
- **Causal Championship Momentum ML Features (PR #181):** Added 6 strictly causal (`race_date < target_race_date`) `float32` championship momentum features in `historical_affinity.py` + enriched Gemini pre-race World Champion & title-gap context.
- **FastAPI v1 & Next.js `/history` Hub (PR #182):** Added `GET /api/v1/standings/drivers`, `/standings/constructors`, `/dominance`, and `/rivalries`, plus interactive 3-tab `/history` SSG page (Season Standings 1950–2026, All-Time Hall of Fame, Head-to-Head Rivalries) with Playwright E2E coverage.
- **DABs 5-Page Lakeview Dashboard & Production Genie Space:** Added `resources/dashboards.yml` + `databricks/dashboards/f1_platform_intelligence.lvdash.json` and provisioned live Production Genie Space `F1 Predictive Intelligence & Lakehouse Analyst` (`01f1f99ef8c816f2aec1b17dcba5b82c`, documented in `docs/GENIE_SPACE_PRODUCTION.md`).
- **Cross-OS DevEx Hardening (PR #172):** Added `.gitattributes` and `scripts/check_env.py --fix` (`env_doctor.py`).

---

## [v7.4.0] - 2026-12-14
### 📡 OpenF1 6-Endpoint Expansion, Telemetry Fallbacks, Racecraft & Pit-Wall Radio
- **OpenF1 Client (`openf1_client.py`):** Added monotonic `<= 2.5 req/s` rate limiting + `Retry-After` backoff and 6 new endpoints (`/stints`, `/weather`, `/car_data`, `/location`, `/overtakes`, `/team_radio`) plus `/laps` time-windowing.
- **FastF1 Resilience Fallbacks:** Automatic OpenF1 fallbacks for tyre stints (`build_stints_tyre_fallback`), measured post-race weather (`build_weather_fallback`), and fastest-lap telemetry + GPS outline (`telemetry_track.py`, `track_source="openf1_location"`).
- **Dashboard Racecraft & Pit-Wall Radio:** Added `OvertakesRacecraft.tsx` (net balance leaderboard + top duels) and `TeamRadioPanel.tsx` (official F1 MP3 audio clips with driver filters) on `/race/[round]`, backed by `media-src 'self' https://livetiming.formula1.com` CSP and strict Pydantic v2 URL validation.
- **Causal 2027 Racecraft Features & 2026 Backfill:** Added `src/f1_predictions/features/racecraft.py` (leakage-free 2027 priors without retraining 2026 weights) and backfilled 2026 (`22` overtakes rounds, `17` team radio rounds, `514` validated artifacts published to `f1-dashboard`).

---

## [v7.3.0] - 2026-12-13
### 🐳 Container Security Patching & Automated Service-Principal DABs Deploy
- **Dockerfile OS Hardening (`Dockerfile`):** Consolidated `apt-get update && apt-get upgrade -y --no-install-recommends && apt-get install ... && apt-get autoremove -y && apt-get clean` in a single runner layer to patch all 16 Debian Bookworm `HIGH` CVEs flagged by Trivy `v0.36.0`, and ordered `COPY --link` layers for optimal BuildKit caching.
- **Manual DABs Deploy Workflow (`.github/workflows/deploy_databricks_bundle.yml`):** Added `workflow_dispatch` deployment (`staging`/`dev`/`prod`, default `staging`, optional `--force-lock`) using OAuth M2M Service Principal `sp-f1-2026-cicd` with offline + online validation and post-deploy job summary table.
- **Production Sync Verified:** All 5 MLflow jobs in Databricks `prod` deployed and confirmed on `mlflow>=3.18.0` (`PAUSED` off-season); mandatory bundle deploy gate documented in `docs/RUNBOOK_RACE_WEEKEND.md §1.1`.

---

## [v7.2.0] - 2026-12-13
### 🔐 MLflow 3.18.1 + Cryptography 50.0.2 Migration, Trivy Fix & Full Documentation Sync
- **MLflow `3.15.1 → 3.18.1` & `cryptography 49.0.0 → 50.0.2`:** Raised `mlflow>=3.18.0` in `pyproject.toml`, `resources/jobs.yml`, and `resources/manual_jobs.yml`; migrated `mlflow.sklearn.log_model` in `mlflow_utils.py` from `artifact_path=` to MLflow 3's `name="model"` LoggedModel parameter; verified end-to-end against SQLite MLflow 3.18.1 tracking (`tests/unit/test_databricks.py`). Closes the last 2 open Dependabot alerts (superseding PR #130).
- **Trivy Container Scan Fixed:** Pinned `aquasecurity/trivy-action@v0.36.0` in `.github/workflows/docker.yml` (`CRITICAL,HIGH`, `ignore-unfixed: true`) after `@0.28.0` failed tag resolution on `v7.1.0`.
- **SCA Hygiene (`pip-audit --skip-editable`):** Upgraded `orjson` to `3.13.0`; `mlflow` and `cryptography` report **0 CVEs**. Kept `continue-on-error: true` strictly for unfixed upstream `orjson` advisories (`PYSEC-2026-4403..4406`).

---

## [v7.1.0] - 2026-12-13
### 🛡️ OWASP Top 10 / API Top 10 Security Hardening
- **Zip Slip Protection (`cloud_cache.py`):** Per-entry traversal, absolute path, and symlink validation before extraction (+3 tests in `tests/unit/test_cloud_cache.py`).
- **FastAPI Hardening (`src/f1_predictions/api/main.py`):** Scalar feature schemas, bounded batches (`256`) and row width (`128`), correlation-ID error masking, security headers middleware, explicit CORS allowlist, and optional constant-time `X-API-Key` auth (+5 tests in `tests/unit/test_api_security.py`).
- **Dashboard XSS & CSP:** `safeUrlTransform` protocol allowlist on `<ReactMarkdown>` (`RaceReport.tsx`) and `object-src 'none'`, `base-uri 'self'`, `form-action 'self'`, `upgrade-insecure-requests` in `next.config.js` (asserted in `dashboard.spec.ts`).
- **CI Gates:** Expanded Bandit to `src/ scripts/`, added Gitleaks secret scanning, and added blocking `pnpm audit --audit-level=high` (`0` high/critical CVEs).

---

## [v7.0.0] - 2026-12-11
### 🏁 2026 Season Finale (23/23 Synced) & 2027 Lakehouse, ML, FastAPI & Dashboard Platform

#### ☁️ 2026 Season Completion & Cloud Storage Hardening (PRs #112–#116)
- **23/23 Rounds & 46/46 Real Gemini Narratives:** Regenerated Qatar GP (R22 pre-race) and Abu Dhabi GP (R23) directly in Databricks `prod` (`46/46` full Gemini narratives, `0` fallbacks).
- **Public vs Private Bucket Fix (PR #115):** Added `F1_S3_BUCKET_NAME=f1-dashboard` to Databricks `f1_secrets` and updated `_S3_CONFIG_ENV_VARS` + `download_dashboard_bundle()` so Databricks publishes all **504 validated artifacts** straight to public `f1-dashboard` while `cloud_cache.py` stays strictly isolated on private `f1-cache`.
- **CDN Edge Cache-Busting (PR #114):** Added `CacheControl="no-cache, max-age=0, must-revalidate"` to every S3 upload and `?t=`/`?v=<manifest.generated_at>` + `cache: "no-store"` + 3-attempt retries to `dashboard/scripts/fetch-dashboard-data.mjs`.
- **CI/CD & Off-Season Governance (PRs #112, #113, #116):** Fixed `Dashboard E2E (Playwright)` on `pnpm`, hardened `sync_calendar.yml`/`update_f1_data.yml` with branch-protection-safe PR creation, pinned personal workspace `dbc-10b40c30-2dab.cloud.databricks.com`, paused 2026 `prod` schedules (`PAUSED`) for off-season, and activated live online DABs validation in CI via Service Principal `sp-f1-2026-cicd`.

#### 🏛️ 2027 Phase 1 — Isolated `main.f1_history` Medallion Star Schema & Lakeflow Ops (PR #117)
- Eliminated the `formula1.silver.*` schema collision by isolating all 15 curated Silver & Gold Delta tables inside **`main.f1_history`** (read-only from `formula1.bronze.*`) with Liquid Clustering (`CLUSTER BY`), Delta Change Data Feed, Silver DQ filters (18 corrupt null-PK bronze rows removed), and post-build DQ assertions (`0` null PKs, `0` duplicates, `rows > 0`).
- Materialized Star Schema & analytical marts: `gold_ref_nationality_region` (44), `gold_dim_races` (1,173 with `latitude`/`longitude`), `gold_dim_drivers` (874), `gold_dim_constructors` (214), unified RACE+SPRINT `gold_fact_session_results` (26,264 rows), `gold_circuit_dna` (109), `gold_circuit_dna_2026` (23), `gold_driver_circuit_history` (1,390), and `gold_sprint_vs_race_summary` (47).
- Added `_metadata.file_modification_time` UC lineage in `f1_medallion_pipeline.py`, Pydantic v2 schemas for all new Gold JSON marts in `artifact_schemas.py`, and 3 new DABs Lakeflow Jobs (`f1_2026_history_enrichment_job`, monthly `f1_2026_delta_maintenance_job`, and event-driven `file_arrival` `f1_2026_event_driven_ingest_job`).

#### 🧠 2027 Phase 2 — Leakage-Free Historical Affinity & Sprint ML Features (PR #118)
- Added `src/f1_predictions/features/historical_affinity.py` computing 11 temporally causal (`race_date < target_race_date`) features: Sprint specialization (`driver_sprint_avg_pos_gained`, `driver_sprint_to_race_delta`, `constructor_sprint_points_rate`), Bayesian-shrunk rookie experience & age curve (`driver_age_at_race_years`, `career_starts_prior`, `circuit_starts_prior`, `circuit_podium_rate_prior`), 3-year rolling circuit attrition & affinity (`constructor_circuit_dnf_rate_3yr`, `driver_circuit_pos_gained_3yr`), and `is_home_race`/`is_home_region` + Gemini prompt context helper (`build_gemini_affinity_context`).

#### ⚡ 2027 Phase 3 — FastAPI v1 Cloud Historical Endpoints (PR #119)
- Added `src/f1_predictions/api/history_router.py` mounted on `src/f1_predictions/api/main.py`: `GET /api/v1/circuits/{circuit_id}/dna`, `GET /api/v1/drivers/{driver_id}/career?circuit_id=...&session_type=ALL|RACE|SPRINT`, and `GET /api/v1/constructors/{constructor_id}/reliability`.
- Hardened with `httpx` (HTTPS-only) and compile-time allowlists (`0` Bandit / `0` CodeQL alerts) + pinned `numpy>=1.26.0,<2.0` in manual DABs jobs for Databricks Serverless PyArrow compatibility.

#### 🎨 2027 Phase 4 — Flagship Dashboard Visuals & Chrome QA Verification (PRs #120–#121)
- **Interactive World Calendar Geo Map (`WorldCalendarMap.tsx`):** Plots all 23 circuits using `latitude`/`longitude` from `main.f1_history`, color-coded by DNA signature with interactive filters and direct `/race/[round]` links.
- **Sprint vs Grand Prix Efficiency (`SprintVsRacePanel.tsx`):** Drivers & Constructors toggle showing Sprint points share %, Sprint Wins badges, and Sprint Δ positions gained (`McLaren` casing normalized).
- **Driver Circuit Track-Record Badges (`PredictionsTable.tsx`):** Hybrid-era circuit wins/podiums pills (`5W·7P`) next to each driver with most-recent-season disambiguation on 3-letter FIA code collisions (2025 Verstappen vs 2014 Vergne on `VER`).
- **Visual Polish:** Clean full driver names in `CircuitDNA.tsx`, graceful empty-telemetry notice in `GapToLeaderChart.tsx`, and `Sauber` → `Audi` + `Unknown` cleanup in `PitStopEfficiency.tsx`. Live Chrome Visual QA confirmed **0 console errors and 0 failed HTTP requests**.

---

## [v6.8.0 – v6.13.2] - 2026-11-21 to 2026-12-07
### 🛰️ Cloud-Native Serving, Telemetry & Track Maps, Constructors' Battle, Circuit DNA & Security Hardening
- **`v6.8.0`–`v6.8.4`:** Moved race simulation and report generation fully into Databricks Serverless with authenticated FastF1 session loading (`f1_secrets`) and UC Volume bundle seeding.
- **`v6.9.0`–`v6.10.0`:** Added OpenF1 Gap-to-Leader & Pit Stop Efficiency charts and Jolpica Championship Standings progression.
- **`v6.11.0`–`v6.11.5`:** Shipped Phase 2B Telemetry & Track Map (`TelemetryAndTrackMap.tsx`), perceptual teammate colors, synchronized hover cursor, executive HTML email briefings, Gemini `v1beta` Flash stack, and Volume-first notification resolution.
- **`v6.12.0`:** Shipped `ConstructorsBattle.tsx` lap-by-lap points gap and homepage Championship Standings.
- **`v6.13.0`–`v6.13.2`:** Shipped ML calibration history (`ModelAccuracyChart.tsx`), Pandera/Pydantic v2 artifact contracts, initial Circuit DNA enrichment, Playwright E2E suite, security response headers across i18n routes, R2/security runbook (`SECURITY_AND_STORAGE_R2.md`), and definitive Vercel URL + bucket isolation docs.

---

## [v6.7.0] - 2026-10-18
### 🌉 A Versioned Lap-Level Bridge Between DLT and Local Features (Task 21.3)
- **Feature**: `features/contract.py` defines a shared, versioned, pre-lap-safe feature set (v1, 13 columns) plus two training presets: the existing per-driver `aggregate` lane and a new `lap` lane targeting `LapTime_s`. The contract is the same object used by the DLT table and the local validation test — not a second copy of the feature names.
- **Feature**: The DLT pipeline now emits `lap_features_gold` (per lap, race sessions only). `databricks/pipelines/lap_features.py` mirrors the local causal semantics with Spark windows: 3/5-lap rolling means ending at the previous lap, a 3-lap sample standard deviation with a two-prior-lap minimum, `delta_roll_pace`, a cumulative prior-best `delta_to_fastest_s`, and five compound indicators. The local Spark 4.2 test compares it row for row with the Pandas reference across two synthetic events, including first-lap NaNs and cross-event isolation.
- **Feature**: `run_train --training-schema lap` trains `xgb_lap_pace_regressor` with event-grouped `GroupKFold`, leaves missing rolling features as NaN for XGBoost's native missing branch, and keeps its `@champion` alias separate from `xgb_race_pace_regressor`. The aggregate lane keeps its historical 3-fold CV and `fillna(0.0)` behaviour.
- **Feature**: `run_predict --training-schema lap` scores a Gold table with the schema's `@champion` and writes `<table>_predictions` (keys, prediction, model name, UTC timestamp). It is a manual mode; the scheduled job still exports rather than predicts.
- **Data**: Bronze/Silver now carry `Stint`, `Team` and `Position`, and Silver exposes `RoundNumber` (previously dropped before Gold). Both DLT Gold tables filter to `SessionType == "Race"` so sprint/qualifying laps cannot enter driver aggregates.
- **Deliberately excluded**: `Position` (FastF1 assigns it after the lap is complete), `tyre_deg_slope` and `tyre_life_norm` (both fit the whole stint, including future laps), and sector/speed/pit/traffic/form/team/event columns that are post-lap or local-only. The local 70-feature model is unchanged; this contract does not endorse those columns as pre-lap features.
- **Validated locally**: 485 tests pass, including the Spark/Pandas parity test; `ruff check`, `ruff format --check` and `mypy src/ --strict` are clean. The local Gold snapshot still predates the 21.2 causal fix; the parity test validates the Spark transform against the Pandas reference, not a rebuilt local file.
- **Validated in the cloud (dev, staging, and production)**: All three full refreshes materialised 93,381 Bronze laps, 93,364 Silver laps, 1,679 driver rows (25 events, 2022–2026; 1,671 non-null `tyre_degradation_slope`) and 92,807 rows in `lap_features_gold` at contract v1. The production refresh (`64357528-0889-4814-b792-29427c011930`) matched dev and staging exactly. This confirms the new table and the refreshed aggregate schema; the opt-in lap model is not trained or registered, and no published R18 report was regenerated.
- **Cloud deployment fixes**: The production and staging targets now use dedicated schemas (`main.f1_2026_staging`, `main.f1_2026_prod`) because the workspace metastore has no default storage root for standalone catalogs. Unity Catalog rejected `input_file_name()` in the Bronze stream, so the pipeline now uses `_metadata.file_path`. The seeded Volume contained 35-column raw FastF1 frames with `TIMESTAMP(NANOS)` columns Spark cannot read; it was rebuilt onto the 12-column Bronze contract, and stale dev materialisations were dropped so Bronze could be recreated as a streaming table.
- **Production job verified**: Manual run `1044964739853858` passed all five tasks (ingest, DLT, train, notify, export). The aggregate lane trained on 1,679 rows × 4 features with 3-fold CV RMSE **1.6566 ± 0.3404** (MLflow run `4729a835c2c74a64bfdac65490aa9c47`) and registered `main.f1_2026_prod.xgb_race_pace_regressor` v1 as `@champion` — the first version in the previously empty production registry, so no existing champion was displaced. `xgb_lap_pace_regressor` was **not** trained. Export published 194 dashboard artifacts plus `manifest.json` and triggered the dashboard rebuild (HTTP 201). The production schedule is now active (Fri–Mon 06:00 UTC).
- **Known issue — production notifications**: The notify task completed, but Gmail SMTP failed (`0/1 channels succeeded`), so no production notification email was delivered; Discord is not configured. The job remains green because notification is best-effort, but the channel needs fixing before production alerts can be relied on.
- **Old alert, already fixed**: The forwarded `23e4377c` failure at 01:06 UTC was the legacy Volume schema error (`TIMESTAMP(NANOS)` in 35-column raw files). It is superseded by the 12-column Volume repair and the successful dev refresh `dd2f294b`; it was not a regression from this deployment.

---

## [v6.6.1] - 2026-10-18
### 🔧 Model-Lifecycle Gaps Closed — and a Rebuild Measured Rather Than Assumed
- **Fix**: The registry champion no longer silently trains on three of its four named features. The DLT Gold table now emits `tyre_degradation_slope` (`regr_slope(LapTimeSeconds, LapNumber)`), and `run_train` raises when a named feature is absent instead of filtering the survivors and proceeding.
- **Fix**: The FastAPI serving artifact is refreshed from the current Gold layer (2022–2025, 77,696 laps, 70 features including both traffic margins) and now ships with `xgb_pace_model.metadata.json`; `tests/unit/test_serving_artifact.py` keeps the sidecar and the binary in agreement. It remains a snapshot, and it is still not the model behind any published prediction.
- **Fix**: The stale `metrics.json` files now carry the `stacking` entry alongside `xgboost` and `lightgbm` — 2026 season (stacking MAE 0.201 s), 2026 Japanese GP and 2024 Miami.
- **Measured, not adopted**: A full local Gold rebuild now recovers real event names (circuit profiles), results-derived form and weather, adding 22 columns and dropping 3,022 safety-car/VSC laps. A paired 5-seed ablation on the 74,601 common laps found no robust gain: removing the four state columns *lowered* held-out MAE by 0.021/0.018/0.025 s across 2024–2026, and removing the seven circuit columns by 0.067/0.014/0.048 s; weather and form changed sign by season, and the old frame beat the rebuilt one in 2024, lost in 2025 and tied in 2026. The published Gold stays at its original schema; the corrected `scripts/rebuild_data.py` is kept for a future, feature-by-feature adoption.
- **Recorded, not fixed**: The simulator's scenario rows were all-NaN across every encoded compound/team/event column. Correcting that skew was neutral in a controlled replay of 2025 R22 (rank correlation 0.709 → 0.728, centred MAE 0.322 → 0.320 s), so the change was reverted rather than shipped on single-round evidence.
- **Recorded, not fixed**: `roll_laptime_3/5`, `delta_to_fastest_s`, `tyre_deg_slope` and the sector/speed columns are derived from the current lap, the whole stint or the session minimum, so the ~0.2 s MAE is a reconstruction error, not an out-of-sample race-prediction error. §2.4 and §3.4 now say so explicitly.
- **Fix**: The simulator's backtest window now excludes the round being predicted (`_gold_files_before_round`), so a walk-forward replay cannot read the answer; a unit test pins the boundary.

---

## [v6.6.0] - 2026-10-17
### 🌬️ Traffic Exposure Measured from Every Race Lap
- **Feature**: Every Gold lap now carries measured traffic-exposure labels — `traffic_ahead_s`, `traffic_nearest_s` and `in_clean_air` — reconstructed from all cars' on-track intervals (`features/traffic_exposure.py`, feature-pipeline step 7b) and backfilled across all 86 rounds. 77,659 of 77,696 laps (99.95%) are labelled, 44.0% of them clean. The two margins are model features; the flag stays in Gold as a measurement label and is excluded from every feature matrix.
- **Feature**: The simulator serves its unraced lap as a clean-air lap, using the measured clean-air medians (5.0 s ahead, 3.0 s nearest), so scenario rows sit inside the region the trees were trained on instead of on their missing-value branch.
- **Validated**: The estimator reproduces the dirty-air penalty it claims to measure, independently of the label definition: +0.571 s under 0.5 s behind, +0.291 s at 0.5–1.0 s, +0.092 s at 1.0–1.5 s, +0.013 s beyond 1.5 s (paired within driver-stint, tyre age matched). The penalty decays monotonically to the noise floor at the 2.0 s threshold, which is where clean air was set — measured, not assumed. A fixed 101 s reference would have misclassified 4,272 laps (5.5%), with 39 of 86 rounds above 5%; the session median moves labels by at most 0.0054 s against an independent estimator.
- **Measured**: Ablated on three held-out seasons, paired across 10 seeds against a within-round placebo, the two margins reduce lap-time MAE in every season (2024 −0.0092 s, 2025 −0.0164 s, 2026 −0.0095 s; on clean-air laps −0.0059/−0.0121/−0.0058 s) while the placebo stays at zero. The gain is modest and concentrated on traffic-affected laps (−0.0120/−0.0195/−0.0116 s), the mechanism the labels encode. Walking the simulator forward over five completed rounds, rank agreement improved in all five against the pre-change model (mean Spearman +0.047) and centred error in four of five (+0.008 s).
- **Refuted**: Measuring driver pace from clean-air laps only improved the average delta error (0.596 s vs 0.624 s) but degraded the ordering the product publishes (rank correlation 0.554 → 0.500, worse in 8 of 10 rounds).
- **Why the flag is not a feature**: `in_clean_air` is exactly the two thresholds applied to the two margins, so it adds no information; ablated alongside them it made every season worse (2025: −0.0117 s with it vs −0.0164 s without).
- **Changed**: Round 18 is regenerated with the shipped model: published spread 5.093 s against a lap-measured 4.897 s (1.04×, inside the 1.25 tripwire). The P50 path improves against both the all-lap and the clean-air references; the xgb path is unchanged against the clean-air reference (0.8859 → 0.8858) and slips slightly against the all-lap one, which is the mismatched benchmark for a clean-air lap.
- **Verified**: Regenerating Gold through the new pipeline step reproduces the backfilled labels exactly (0 differing labels across rounds spanning 2022–2026), and the served feature set matches the trained one.
- **Docs**: `ARCHITECTURE.md` §2.3 documents the labels, their validation and the ablation; chronological validation moves to §2.4.

---

## [v6.5.0] - 2026-10-17
### 📐 Model Dispersion Measured from Laps, and a Container That Actually Runs
- **Fix**: The model no longer publishes a field spread its own laps contradict. `Sector1Time_s`–`Sector3Time_s` and `SpeedI1`–`SpeedST` reached the model as per-driver season medians pooled across a window that mixes circuits 13s apart, so their cross-driver spread mostly measured *which* circuits each driver had laps at — 12.0× the per-circuit spread for `Sector2Time_s` and 16.4× for `Sector3Time_s`, against 2.8× for lap time. Every driver-specific deviation is now re-measured per circuit, exactly as the lap-time path already does. Round 18: field spread 6.465s → 4.920s against a lap-measured 4.897s, correlation with measured pace 0.946 → 0.988, residual std 0.502s → 0.215s. Runs remain byte-for-byte reproducible.
- **Fix**: The published container image could not start. `COPY` layers materialise their destination directories as root, so `/app` was root-owned, `f1user` could not create `/app/.cache`, and uvicorn died with `PermissionError` before binding a port — and nothing ran the image, so it went unnoticed. Runtime directories are now scaffolded and owned after every `COPY`.
- **Fix**: Removed `clean_air_pace_delta_s` and `clean_air_confidence` from the simulation scenario. They existed in none of the 77,696 training rows, so no tree could split on them; zeroing them left predictions byte-identical. That is train/serve skew, not signal — the curated prior keeps its real job in the clean-air pace module.
- **Added**: `check_published_dispersion()` compares the spread about to be published against the lap-measured one and warns above 1.25× (it reads 1.32× on the old behaviour, 1.00× after). The Docker workflow now smoke-tests each platform's image by digest, requiring `GET /health` to answer `200` with the model loaded.
- **Changed**: Container images publish on version tags only. A push to `master` fired a build that the tag then duplicated — identical bytes twice per release for ~7 minutes of runner time. The dependency stage is now cross-built with `uv sync --python-platform`, taking the `arm64` leg from 528s to 232s with no emulation.
- **Docs**: `ARCHITECTURE.md` §2.2 now states the normalisation actually implemented — the pooled-median formula it described had been superseded — with the measured inflation table, and §5.4 records what the container artifact is and that nothing automated consumes it.

---

## [v6.4.1] - 2026-10-17
### 🎯 Pace-Normalisation Correctness, an Honest CI Gate & Credential Hygiene
- **Fix**: Driver pace is now measured per circuit (`scripts/simulate_race.py`). The simulator subtracted a season median pooled across every circuit in the window, which mostly measured *which* tracks a driver had laps at — the window mixes circuits 13s apart, so 52–54% of some drivers' laps came from a short circuit and inflated them by 6–8s. Each lap is now referenced to its own round's baseline, reduced to one observation per round, and sector times follow the window-to-track ratio. Driver delta spread for round 18: 13.554s → 4.897s.
- **Fix**: `Validate DABs Bundle` now validates. It exited 0 whenever `DATABRICKS_HOST` was unset, and since the secret was never configured it had validated nothing since it was added, leaving the bundle checked only at `bundle deploy` time. `scripts/validate_bundle.py` now decides everything that needs no workspace (YAML validity, include targets, in-bundle file references, `environment_key`/`depends_on` integrity, `${var.*}` / `${resources.*}` substitutions, `resources:` typos) on every pull request, and `databricks bundle validate` activates by itself once credentials exist.
- **Fix**: The manual `scheduled_sync.yml` fallback asked for `secrets.F1_GEMINI_API_KEY` while the repository secret is `GEMINI_API_KEY`; because a present-but-empty env var beats the config's alias, every manual run silently produced non-AI narratives. It also built zero notification channels and exited 0 — a green run that briefed nobody. The name is corrected, the missing secrets are set, and a credential check now annotates the run page with `::warning::` for anything still absent.
- **Fix**: The next-race availability guard (`scripts/check_next_race_coverage.py`) fails loudly in the weekly `sync_calendar.yml` workflow when the upcoming race cannot be rendered, instead of the dashboard quietly greying it out.
- **Changed**: `scripts/rotate_supabase_s3_keys.py` rotates the Supabase S3 pair across `.env` and the Databricks `f1_secrets` scope, with the runbook in `CONTRIBUTING.md` recording that the pair lives in exactly two places.
- **Security**: Rotated the Supabase S3 key pair (the retired pair now returns HTTP 403, verified against the bucket), documented the rotation runbook and the fact that the pair lives in exactly two places, and removed the retired keys, the five stale GitHub Actions secrets and the local `.env.bak.*` backups that held them.
- **Docs**: `ARCHITECTURE.md` §4.1/§4.2 corrected to the serving path actually in use, and §3.3 now records that the Actions fallback keeps its own credential store; `CONTRIBUTING.md` distinguishes the two bundle checks.

---

## [v6.4.0] - 2026-10-17
### Single-Orchestrator Consolidation, Databricks → Dashboard Serving & Supply-Chain Hardening

#### ☁️ Databricks → Dashboard Serving Path
- **`--run-mode export`**: `run_export()` collects the season's `reports/<season>/**` artifacts, discovers the completed rounds, and publishes them to S3-compatible storage under `dashboard/<season>/`, writing `manifest.json` **last** as the completeness signal (`src/f1_predictions/utils/dashboard_publish.py`).
- **`export_dashboard_data` Lakeflow task**: runs in parallel with `dispatch_notifications` after training, so the dashboard refreshes straight from the lakehouse with no GitHub Actions race cron.
- **`dashboard/scripts/fetch-dashboard-data.mjs`**: new dashboard `prebuild` puller. Opt-in via `F1_DASHBOARD_DATA_BASE_URL`; it never breaks the build unless `F1_DASHBOARD_DATA_STRICT=1`, and it refuses path traversal. The committed `reports/**` tree remains the fallback.
- **`get_s3_client()`**: promoted to a public accessor in `cloud_cache.py` and reused by the publisher (`SUPABASE_S3_*` configuration).

#### 🔄 Real Telemetry: FastF1 → Unity Catalog Volume → DLT Bronze
- **`run_ingest()` / `volume_ingest.py`**: completed-round FastF1 laps are landed in the Unity Catalog `raw_telemetry` Volume through a pure, unit-testable transform.
- **`telemetry_bronze` Auto Loader**: the medallion pipeline now tails the Volume with Auto Loader instead of sample data, so real laps flow Bronze → Silver → Gold.
- **Missing lap timing is non-fatal**: when a timing environment cannot supply lap data the round is skipped and post-race verdicts degrade to a positional-only `partial` status instead of fabricating accuracy.

#### 🏆 Champion Promotion Gate
- **`should_promote()` / `get_champion_metric()`**: `@champion` is only re-tagged when the candidate improves the incumbent's cross-validated RMSE. `F1_PROMOTION_TOLERANCE` provides an escape hatch.

#### 🗓️ Single Scheduler (Trigger.dev Retired)
- **Trigger.dev decommissioned**: removed the sources, configuration, CI job and SDK dependencies — the Databricks Lakeflow job is now the single scheduler.
- **GitHub Actions race cron removed**: `scheduled_sync.yml` remains as a manual `workflow_dispatch` fallback while `sync_calendar.yml` keeps its calendar cron.
- **Job graph**: `ingest_race_telemetry` → `run_medallion_pipeline` → `train_and_register_champion` → (`dispatch_notifications` ∥ `export_dashboard_data`).

#### 🔒 Security & Supply-Chain Hardening
- **CodeQL clean**: every open alert cleared rather than suppressed — clear-text logging of API keys and coordinates, unused globals/imports, `Protocol` bodies, and a latent `NameError` in `scripts/master_pipeline.py`.
- **GitHub Actions on Node 24**: `upload-artifact` v4 → v7, `download-artifact` v4 → v8, `setup-buildx-action` v3 → v4, plus the Dependabot batch (`checkout` v7, `setup-python` v7, `cache` v6, `codeql-action` v4, `setup-qemu-action` v4, `login-action` v4, `metadata-action` v6, `build-push-action` v7). `astral-sh/setup-uv` is pinned to `v10.3.0` because upstream no longer publishes floating major tags past `v7`.
- **`CONTRIBUTING.md`**: documents the trunk-based branch model, the `master` protections, the PR flow, the pre-push checklist, the secrets rule and the action-pinning convention.

#### 🔧 Fixes
- **Honest verdicts**: post-race accuracy is only reported when it is actually measured; otherwise the report emits explicit `preview` / `partial` / `unavailable` statuses.
- **Uncertainty bounds**: consolidated into a shared `ensure_uncertainty_bounds` helper so predicted/actual bounds synthesis cannot drift between code paths.

---

## [v6.3.0] - 2026-10-04
### Madrid GP External Integration, Dynamic Priors, Unity Catalog Model Registry & GitHub Security (`gh-secure`)

#### 🇪🇸 Madrid GP & FastF1 Standalone Prediction Pipeline
- **`scripts/madrid_prediction_external.py`**: Completed, syntax-error-free executable implementation of Madrid GP predictions integrating FastF1 ETL, clean-air lap filtering, Bayesian shrinkage, and Stacking ML inference (`XGBRegressor` + `Ridge`).
- **Telemetry Data Ingestion**: FastF1 ingestion across Rounds 1–13 (286 driver-race instances) cached to `data/fastf1_2026_pre_madrid.csv`.

#### ⚡ Databricks Unity Catalog Model Registry (`@champion`) & Secrets Scope
- **Unity Catalog Model Registration**: Verified full model lifecycle in `main.race_pace.xgb_race_pace_regressor` logged with `infer_signature(X, y_pred)` and `mlflow.set_registry_uri("databricks-uc")`. Version 1 successfully tagged with **`@champion`** alias.
- **Databricks Secrets Integration**: Secret scope `f1_secrets` created with key `gmail_app_password` set via Databricks SDK.
- **Live Email Verification**: Verified end-to-end briefing dispatch to `restrepojuanjo@gmail.com` with MAE 0.178s accuracy and P1 Antonelli winner prediction.

#### 📊 Dynamic Priors & Circuit Transfer Learning
- **Dynamic Form Priors (`compute_dynamic_form_priors()`)**: Replaced static pre-season assumptions with auto-updating EWMA driver form deltas computed dynamically from actual race summaries (`reports/2026/summaries/actual_results_round_*.json`).
- **Circuit Similarity Engine (`compute_circuit_similarity()`)**: Added normalized multi-dimensional layout similarity index (`streetness`, `speed_bias`, `overtaking_ease`, `tyre_stress`, `overtake_difficulty`, `safety_car_probability`) for transfer learning on new/semi-street venues.
- **Wet-Race Penalty (`add_wet_race_pace_penalty()`)**: Engineered `rain_intensity_index` and `wet_pace_penalty_s` for mixed/wet condition modeling (relocated Round 16 Sepang GP).
- **Ensemble Stacking Refinement**: Added `ExtraTreesRegressor` (and optional `CatBoostRegressor` dynamic loading) as 3rd base learner in `StackingPaceRegressor`.
- **Rounds 15 & 16 Actual Results**: Created `actual_results_round_15.json` (Baku: RUS winner) and `actual_results_round_16.json` (Sepang: VER winner wet-dry race), with `HAD` (Hadjar) driver support.

#### 🔒 GitHub Security Lab Governance (`gh-secure`)
- **`SECURITY.md`**: Added Private Vulnerability Reporting policy and security advisory instructions.
- **`dependabot.yml`**: Enabled weekly automated dependency scanning for Python (`pip`/`uv`) and GitHub Actions.
- **`codeql.yml`**: Added CodeQL static security analysis workflow for python and actions code scanning.

---

## [v6.2.1] - 2026-08-23

### Dutch GP (Round 12) Pre-Race Simulation & Intelligence Release

#### 🇳🇱 Dutch GP Predictive Coverage
- **Simulated Pace Hierarchy**: Generated LightGBM quantile regression predictions for Round 12 (`Dutch_Grand_Prix/results/predictions.csv`).
- **Predicted AI Report**: Generated `predicted_report_round_12.md` featuring Executive Summary, Top 10 Pace Table, and 1-stop Medium → Hard strategy window.
- **Race Timeline & Tyre Intelligence**: Created `predicted_lap_positions_round_12.json` and `predicted_tyre_intelligence_round_12.json`.

---

## [v6.2.0] - 2026-08-23
### Complete Dashboard Telemetry & AI Intelligence Upgrade

#### 🤖 Upgraded AI Intelligence Reports
- **Structured AI Reports**: Enhanced both Pre-Race (`predicted_report_round_N.md`) and Post-Race (`report_round_N.md`) AI analysis documents across all season rounds (Australia to Dutch GP).
- **High-Impact Architecture**: Includes Executive Summaries (blockquote), Top 10 Race Classification & Pace Hierarchy tables, Victory & Podium Contender breakdowns, 1-Stop Pit Window Strategy (Medium → Hard), and Race Day Watch Points.
- **First-Reading Clarity**: Structured for immediate comprehension by casual fans and technical engineers alike.

#### 📈 Clean Race Timeline Visualization
- **Zero Driver Duplication**: Aggregated lap-level CSV predictions into single per-driver pace entries before constructing `predicted_lap_positions` JSON files, eliminating duplicate driver labels in the interactive chart legend.
- **Unique Driver Grid**: Ensures clean 1-to-1 mapping for every driver on the grid across all season rounds.

#### 🗓️ Future Race Date-Gating & Calendar Alignment
- **Strict Date Gating**: Updated `getAvailableRaces()` in `fileReader.ts` to compare race ISO dates against current time. Future rounds (such as Round 14 Spanish GP on September 13) remain locked until their scheduled weekend arrives.
- **Race Day Continuity**: Fixed date comparison logic in `index.tsx` so race day (Dutch GP on August 23) remains active as the current race throughout the entire race day.
- **Alias Resolution**: Handled `Barcelona_Grand_Prix` / `Spanish_Grand_Prix` directory naming seamlessly.

#### 🔓 Build Artifact Tracking (`.gitignore` Fix)
- **`.gitignore` Exception**: Added targeted exceptions `!reports/**/summaries/*.json` and `!reports/**/summaries/*.md` to ensure all generated race intelligence artifacts are tracked in git and deployed to Vercel.

---

## [v6.1.0] - 2026-08-23
### Race Weekend Auto-Gate & FastF1 Calendar Integration

#### 🏎️ Race Weekend Auto-Gate
- **`is_race_window_active()`**: Dynamically queries the FastF1 Ergast API schedule for 2026 and future seasons. Restricts Databricks Lakehouse workflow runs strictly to active **Race Weekends (Friday through Sunday)** and **Post-Race Mondays**.
- **Non-Race Skipping**: Automatically skips execution on non-race days (e.g. Wednesdays of gap weeks) without wasting compute resources or sending spurious notification emails.
- **`--force` CLI Flag**: Added `--force` flag to `databricks_entrypoint.py` and DABs task parameters so manual pipeline triggers and integration test runs can bypass the gate on demand.

#### ⚙️ DABs Workflow Schedule Alignment (`f1_2026_race_predictions_job`)
- Renamed workflow from `f1_2026_daily_predictions_job` to **`f1_2026_race_predictions_job`** (`[${bundle.target}] F1 2026 Race Weekend Predictions Workflow`).
- Updated Quartz cron schedule to **`0 0 6 ? * FRI-MON`** (runs Friday through Monday at 06:00 UTC).

#### 🔒 Trigger.dev CI Version Pinning
- **`.github/workflows/docker.yml`**: Pinned `pnpm dlx trigger.dev@4.4.6 deploy --env prod` to match `package.json` `@trigger.dev/*` package dependencies (`4.4.6`), resolving the CI version mismatch error (`ERR_PNPM_BAD_PM_VERSION`).

#### 📧 Gmail & Notification Transport Hardening
- Resolved dataclass contract alignment between `RaceVerdict`, `RaceBriefingPayload`, and `GmailSMTPChannel`. Live HTML briefings now render and deliver directly to `restrepojuanjo@gmail.com`.

---

## [v6.0.0] - 2026-08-23
### Databricks Lakehouse & Unity Catalog MLOps Integration (Phase 15 Complete)

#### ⚡ Databricks Asset Bundles (DABs) & Lakeflow Jobs
- **`databricks.yml`**: Configured root bundle specification for multi-environment deployment (`dev`, `staging`, `prod`) targeting Unity Catalog schemas (`f1_2026_dev.race_pace`, `f1_2026_prod.race_pace`).
- **`resources/jobs.yml`**: Engineered 3-task Lakeflow workflow (`f1_2026_daily_predictions_job`):
  1. `run_medallion_pipeline`: Runs DLT Bronze → Silver → Gold feature extraction.
  2. `train_and_register_champion`: Executes model training & promotes `@champion` alias in Unity Catalog.
  3. `dispatch_notifications`: Dispatches automated Gmail + Discord race briefing cards.
- **Serverless Compute Optimization**: Configured jobs for Databricks Serverless compute (`client: "2"` REPL channel) with explicit Pydantic v2 (`pydantic>=2.7.0`, `pydantic-settings>=2.3.0`) and NumPy (`numpy>=1.26.0,<2.0`) environment resolution.

#### 🌊 Delta Live Tables (DLT) Medallion Architecture
- **`src/f1_predictions/databricks/pipelines/f1_medallion_pipeline.py`**:
  - **Bronze Layer (`telemetry_bronze`)**: Raw telemetry ingestion using in-memory DataFrame transformation.
  - **Silver Layer (`laps_silver`)**: Automated lap cleaning and validation with DLT expectations (`expect_or_drop` for invalid lap times, `expect_or_fail` for missing driver IDs).
  - **Gold Layer (`driver_features_gold`)**: Feature aggregation per driver (mean pace, stddev, tire degradation slope) optimized for sub-second feature lookups.
- **`resources/pipelines.yml`**: Serverless DLT pipeline definition with `spark.databricks.delta.allowArbitraryProperties.enabled=true` for custom Delta table metadata.

#### 🎯 MLflow 3 & Unity Catalog Model Registry
- **`src/f1_predictions/databricks/mlflow_utils.py`**: Real MLflow experiment tracking (`/Shared/f1_2026/race_pace`) and model promotion using Unity Catalog aliases (`@champion` and `@challenger`), superseding legacy stage transitions.
- **`databricks_entrypoint.py`**: Dedicated Databricks job entrypoint handling `--run-mode {train,notify}` and `--season`, ensuring clean separation from local CLI utilities (`main.py`).

---

## [v5.1.0] - 2026-06-05
### Dynamic Calendar Integration & Vercel 404 Fix (Phase 14 Partial)

#### 🗓️ Automated Calendar Sync
- **`src/scripts/sync_calendar.py`** (new): Fetches the official 2026 F1 event schedule directly from the FastF1 API and writes `reports/2026/calendar.json` as the single source of truth. Eliminates all manual date hardcoding.
- Identified and corrected a critical calendar error: Round 5 is the **Canadian Grand Prix** (May 24), not Emilia Romagna (which is not on the 2026 calendar).
- All 22 rounds correctly mapped with official FIA names, dates, and filesystem slugs.

#### 🛠️ Dashboard Calendar Reader
- **`dashboard/src/utils/fileReader.ts`**: `getFullCalendar()` now reads `reports/<year>/calendar.json` dynamically. Removed the 38-line manually-guessed dictionary. Includes graceful fallback with a `console.warn` if the JSON is missing.

#### 🔒 Vercel 404 Fix
- **`dashboard/src/components/RaceSelector.tsx`**: Upgraded to accept a `fullCalendar` prop. Rounds without built pages (upcoming races) are now rendered as `disabled` `<option>` elements — clicking them is blocked at the HTML level, preventing 404 errors on Vercel.
- **`dashboard/src/pages/race/[round].tsx`**: Passes `fullCalendar` via `getStaticProps` to `RaceSelector`.
- **`dashboard/src/pages/index.tsx`**: "Next Race" card and calendar grid now compute the upcoming round dynamically from real dates instead of hardcoding Round 6.

#### ⚙️ Infrastructure
- `.gitignore`: Added `!reports/**/calendar.json` exception so the build artifact is tracked in git (all other JSON in `reports/` remains ignored).

---

## [v5.0.0] - 2026-06-05
### Cloud Scalability & Durable Worker (Phase 12 Complete)
- **Cloud Caching Ingestion**: Implemented a Supabase S3 cloud caching layer (`f1-cache`) using Boto3 to persist race artifacts and FastF1 cached files, enabling zero-dependency serverless worker execution.
- **Dockerized Worker Deployment**: Configured Github Actions (`.github/workflows/docker.yml`) to automatically build and deploy the Trigger.dev worker container on master push.
- **Visual Crossing Integration**: Integrated real-time hourly and 7-day proactive weather forecasts to enrich Friday predictions.

### Human-in-the-Loop & Live Timing (Phase 13 Complete)
- **Trigger.dev Waitpoint Approvals**: Reconfigured Monday brief distributions to wait for manual human approval (`src/trigger/approval_types.ts` & `src/trigger/f1_tasks.ts`).
- **Antigravity Agentic Swarms**: Created specialized collaborative agents (Aero, Strategy, Weather) orchestrated by a Coordinator agent to generate multi-perspective markdown insights.
- **Live Timing Telemetry Adapters**: Built real-time SignalR socket streaming client `live_timing.py` and alerts monitor `scripts/live_monitor.py` for tracking live pace deltas.

### Quality Gates & Strict Type Hardening
- **Strict Testing Strategy**: Added unit tests for Antigravity swarms and live socket listeners, hitting an **81.44%** code coverage threshold.
- **Pytest Asyncio Configuration**: Integrated `pytest-asyncio` into the Python package environment and `pyproject.toml` tool overrides.

---

## [v4.4.4] - 2026-06-03
### Data Science & Pipeline Resilience
- **Monaco Circuit Metadata Engine**: Integrated an advanced F1 circuit metadata configuration (`config.yaml`) defining circuit characteristics including `overtake_difficulty`, `tyre_wear_type`, and `safety_car_probability`.
- **Intelligent ML Features**: Added `circuit_overtake_difficulty` to the Gold-layer feature matrix, amplifying the importance of qualifying performance at street circuits like Monaco.
- **Dynamic Context Injection**: Configured Gemini to analyze predictive outputs conditionally based on circuit types (e.g. emphasizing pit loss time for street circuits).
- **Automated Fallbacks**: Hardened pipeline lap generation to automatically detect circuit total laps instead of defaulting to 50.

---

## v4.4.4 - DevOps & Data Science Alignment
**Date**: May 2026

### 🛡️ Code Quality & Security Hardening
- **Strict Pre-Commit Enforcement**: Integrated `pre-commit` hooks orchestrating `ruff`, `mypy`, and `pytest` locally to ensure 100% type safety and zero linting errors prior to commit.
- **NPM Supply-Chain Fixes**: Implemented strict package overrides in `package.json` to resolve 12 deep transitive vulnerabilities stemming from the Trigger.dev SDK.
- **CI Synchronization**: Ensured GitHub Actions workflow perfectly matches local validation standards by executing `mypy` locally via the `uv` environment, exposing all typing stubs (`fastapi`, `pydantic`).

---

## v4.4.3 - Autonomous UI & End-to-End Formatting
**Date**: May 2026

### 🎨 Visual & Telemetry Perfection
- **End-to-End Fastest Lap**: Completely automated the extraction of the actual Fastest Lap via `fastf1` in the python backend (`master_pipeline.py`) and dynamically bound both predicted and actual Fastest Laps to the frontend UI, eliminating all hardcoded placeholders.
- **KaTeX Math Rendering**: Integrated `remark-math` and `rehype-katex` into the AI Race Analysis React markdown engine, perfectly rendering complex LaTeX SHAP formulas (e.g., `$\Delta t$`) with official KaTeX styling.
- **Predictions Deduplication**: Refactored `fileReader.ts` to intelligently aggregate per-lap ML predictions, resolving duplicate driver rows in the Finishing Order table by precisely averaging multi-lap forecasts into a single robust performance delta.

---

## v4.4.2 - Gemini Model Migration & AI Pipeline Cleanup
**Date**: May 2026

### 🤖 AI Narrative Reliability
- **Gemini Migration**: Updated the AI narrative path to use `gemini-3.1-pro-preview` as the primary model after Google shut down `gemini-3-pro-preview`.
- **Fallback Resilience**: Added `gemini-3.5-flash` as the automated fallback so race reports can still publish when Pro preview quota, billing, or availability blocks a run.
- **Workflow Cleanup**: Consolidated AI reporting through `master_pipeline.py`, removed the stale AI summarizer workflow that referenced a missing script, and aligned GitHub Actions secret names around `F1_GEMINI_API_KEY`.

---

## v4.4.1 - Dashboard Synchronization & Test Coverage
**Date**: May 2026

### 🖥️ Full-Stack Alignment
This patch release ensures the UI completely supports the newly integrated StackingRegressor.
- **Frontend Sync**: Updated `dashboard/src/utils/fileReader.ts` and `PredictionsTable.tsx` to read and prioritize the `predicted_laptime_stack_s` metrics, with a seamless fallback to XGBoost for legacy reports.
- **Test Integrity**: Added explicit pytest coverage for `StackingPaceRegressor` in the models suite.

---

## v4.4.0 - Advanced Model Ensembling (Stacking)
**Date**: May 2026

### 🧠 Predictive Engine Upgrade
This release tackles Phase 12 of the Roadmap, significantly upgrading the predictive intelligence of the platform by moving from isolated models to an advanced meta-learning architecture.

- **StackingRegressor Integration**: Combined our top-performing base learners (XGBoost and LightGBM) using a `StackingPaceRegressor`.
- **Bayesian Ridge Meta-Model**: Implemented a Bayesian Ridge regressor at the meta-level to intelligently blend predictions, explicitly targeting a Mean Absolute Error (MAE) reduction below 0.150s.
- **Cross-Validated Stacking**: Engineered internal 5-fold cross-validation during the stacking process to completely eliminate data leakage between base-learner training and meta-learner blending.
- **Pipeline-Wide Refactoring**: 
  - `predict_season.py`, `simulate_race.py`, and `generate_reports.py` now all execute the StackingRegressor as the primary source of truth for driver standings and performance forecasts.
- **Robust Environment Configuration**: Improved `SettingsConfigDict` (`extra="ignore"`) to handle autonomous Trigger.dev environment variables gracefully during local pipeline testing.

---

## v4.3.0 - Durable Orchestration & Agentic Autopilot
**Date**: May 2026

### 🤖 Autonomous MLOps with Trigger.dev
This release completes the transition to a fully autonomous, industrial-grade execution model by integrating Trigger.dev v3.

- **Durable Orchestration**: Migrated the manual/scheduled pipeline to Trigger.dev, ensuring 100% reliability for long-running (1h+) race simulations and background tasks.
- **Hybrid Node/Python Worker**: Implemented a sophisticated worker architecture that leverages TypeScript for orchestration and a production-grade Python environment for data science.
- **Scheduled Autonomous Loop**: 
  - **Friday Forecasts**: Automatic pre-race ML simulations triggered by race weekend metadata.
  - **Monday Audits**: Automatic post-race telemetry analysis and SHAP-powered narrative generation.
- **Future-Proof Robustness**:
  - **Driver Inheritance**: Implemented dynamic grid discovery that inherits the previous race's drivers if official entry lists are unavailable for future rounds.
  - **Synthetic Projections**: Added fallback logic for "Pre-Race" forecasts that generates theoretical strategy and lap data when real telemetry hasn't occurred yet.
  - **Extended TTL**: Increased task maximum duration to 20 minutes to accommodate heavy data ingestion from the FastF1 API.
- **Full Quality Certification**: Maintained 100% passing test suites and >80% coverage across the new orchestration layer.

---

## v4.2.0 - High-Fidelity UI & Readability Overhaul
**Date**: May 2026

### 🎨 Visual Excellence & Accessibility
This release focuses on industrial-grade UI/UX standards, ensuring the dashboard is as readable as it is beautiful across all device scales.

- **Global Readability Bump**: Systematic increase of base font sizes to ensure critical race data is legible on both high-resolution monitors and mobile devices.
- **Hierarchical Typography**: Redesigned section headers (`Race Timeline`, `Finishing Order`, `Tyre Intelligence`, `AI Race Analysis`) using a responsive `text-sm md:text-base` scale for better structural clarity.
- **Proportional Subtitles**: Synchronized section subtitles and metric card labels to scale dynamically with headers, maintaining a consistent 2px visual hierarchy.
- **Micro-Readability Fixes**: Eliminated legacy "tiny" font sizes (8px-10px). Tyre stints, search placeholders, and team tags now use a minimum 10px-12px scale for immediate recognition.
- **Refined Data Display**: Increased font weight and size for driver codes and lap times in results tables, matching the professional F1 broadcast feel.
- **Prose Content Optimization**: Enhanced the AI Race Analysis section with `prose-base` scaling and responsive heading sizes for a superior long-form reading experience.

## v4.1.0 - Autonomous Autopilot (Proactive Intelligence)
**Date**: May 2026

### 🚀 The "Full Autopilot" Era
This release completes the autonomous loop by adding pre-race forecasting to the automated schedule.

- **Friday Pre-Race Briefing**: Automated trigger (Friday 18:00 UTC) that runs ML simulations and sends a "Prediction Preview" before the weekend starts.
- **Predictive Detection**: Added `detect_upcoming_race` to the orchestration engine, allowing the system to identify and prepare for future events.
- **Resilient Pipeline**: Re-engineered `master_pipeline.py` to support "Prediction-Only" mode when actual race results are not yet available.
- **Unified Orchestration**: Enhanced `scheduled_sync.yml` to intelligently switch between Friday (Preview) and Monday (Audit) modes.

## v4.0.0 - Autonomous Intelligence & Scheduled Reporting
**Date**: May 2026

### 🤖 The "Proactive" Era
This major release transforms the platform from a reactive tool into a **proactive, event-driven intelligence system**. It introduces automated race detection, scheduled reporting pipelines, and multi-channel notification delivery.

- **Automated Race Detection**: Implemented a "Smart Gate" detector using FastF1 metadata to autonomously trigger pipelines only when a race weekend concludes.
- **Scheduled Synchronization Workflow**: New GitHub Actions pipeline (`scheduled_sync.yml`) runs every Monday/Wednesday at 09:00 UTC to sync data and generate reports.
- **"Monday Verdict" Engine**: Introduced a post-race evaluation module that computes Mean Absolute Error (MAE) and positional accuracy (Winner, Podium, Top-10) against official results.
- **Premium Multi-Channel Notifications**:
  - **Strategy Pattern Dispatcher**: Modular architecture for delivering briefings across multiple platforms.
  - **High-Fidelity HTML Emails**: Dark-mode, F1-branded briefings sent via Gmail SMTP.
  - **Discord Race Cards**: Structured embeds for real-time team alerts.
- **Static Chart Exporter**: Integrated Plotly + Kaleido for server-side generation of high-quality race position charts embedded directly in reports.
- **Enhanced Quality Standards**:
  - **Coverage > 80%**: Maintained strict 80% coverage threshold with comprehensive tests for notification and detection modules.
  - **Mypy Strict Compliance**: Full type safety across the new automation layer.

### 🛠️ Technical Retrospective & Lessons Learned
- **The "Headless" Dependency Trap**: Encountered a build failure where `kaleido` (the static chart engine) required Linux system libraries (`libnss3`, `libatk`, etc.) that were missing in the slim Docker image. Resolved by adding a dedicated graphics-dep layer to the `Dockerfile`.
- **CI Linting Granularity**: Discovered that `ruff check` passes don't guarantee `ruff format --check` passes. Standardized the local development workflow to always run `uv run ruff format` before pushing to avoid CI blocking.
- **Strategy Pattern Payoff**: The decision to use the Strategy Pattern for notifications allowed us to pivot from a simple print statement to a full Gmail/Discord integration in under an hour without touching core business logic.

---


## v3.0.0 - Industrial MLOps Inception
**Date**: May 2026

### 🏭 The "Industrial" Era
This release transforms the project from a research codebase into a **production-grade inference platform**. It focuses on stability, portability, and professional software engineering standards.

- **FastAPI Inference Microservice**: Launched the official REST API (`/predict`, `/health`) with strict Pydantic validation, immutable startup loading (*lifespan*), and sub-10ms inference latency.
- **Multi-Architecture Docker (AMD64/ARM64)**: Implemented a sophisticated parallel CI/CD pipeline that builds native images for both cloud servers (Intel/AMD) and local development (Apple Silicon).
- **Automated Manifest Merging**: Integrated `docker buildx imagetools` to create professional multi-platform manifests under a single `latest` tag.
- **Strict Quality Control (L3 Maturity)**:
  - **Mypy Strict**: Achieving 100% type safety across the core package.
  - **Ruff Linting**: Clean codebase following modern Python standards.
  - **Test Coverage > 80%**: Reached **82.52%** coverage with new unit tests for Reliability and Era Normalization modules.
- **Container Optimization**: Consolidated Docker layers and implemented `--link` support (BuildKit) for faster, more efficient image builds.

---

## v2.2.2 - AI Robustness & Strategic Persona Engineering
**Date**: May 2026

### 🛠️ Strategic & Technical Enhancements
- **High-Fidelity Structured Narratives**: Standardized AI prompt engineering to enforce a professional numbered-list format (Stints, Aero, Driver Deltas) with technical bullet points, ensuring visual excellence across all future race reports.
- **Differentiated AI Duality**: Orchestrated distinct prompt engineering pipelines for **Actual** vs **Predicted** reports. Pre-race forecasting now ingests `predictions.csv` (XGBoost/LightGBM) while post-race debriefs leverage high-fidelity FastF1 telemetry.
- **SDK Migration (Future-Proofing)**: Fully transitioned from `google.generativeai` to the modern `google.genai` SDK. This eliminates `FutureWarnings` and ensures long-term compatibility with Gemini 2.0+ models.
- **Mission-Critical Reliability**: Implemented `call_ai_with_retry` with exponential backoff (10s delay).
- **Engineering Fallback Personas**: Designed professional "Backup" narratives for cases where AI Quotas (429) are reached, maintaining a high-fidelity F1 Engineering persona instead of displaying raw technical errors.
- **Environment Optimization**: Purged 13 obsolete packages through `uv sync`, reducing environment overhead and improving CI/CD performance.

---

## v2.2.1 - Strategic Tyre Intelligence Overhaul
- **Proportional Stint Timeline**: Redesigned tyre bars as dynamic "loading bars" where width accurately reflects stint duration relative to total race laps.
- **Official Compound Colors**: Fixed pipeline mapping to ensure Soft (Red), Medium (Yellow), and Hard (White) compounds use official F1 broadcast colors.
- **Dynamic Circuit Scaling**: Implemented `total_laps` awareness, allowing the strategy timeline to scale accurately for any circuit distance.
- **High-Fidelity Visuals**: Added linear gradients, internal shadows, and interactive hover effects to strategy bars for a premium aesthetic.

---

## v2.2.0 - Professional F1 Broadcast Aesthetics & AI Stabilization
**Date**: May 2026

### 🌟 Major Highlights
- **Professional F1 Styling**: Implemented official team HEX color palette (Ferrari Rosso Corsa, McLaren Papaya, Mercedes Turquoise, etc.).
- **Teammate Differentiation**: Introduced `Solid vs Dashed` line styles to distinguish between drivers of the same team, mirrored in both the chart and the interactive legend.
- **Race Timeline Redesign**: Increased vertical resolution (480px) and implemented hierarchical focus logic (Top 10 focused, P11-P22 as elegant background filigree).
- **AI Narrative Fix**: Successfully stabilized the Gemini AI pipeline by implementing full model path resolution (`models/gemini-flash-latest`) and fallback mechanisms.

---

## v2.1.0 - Full Grid Telemetry & DNF Logic
**Date**: May 2026

### 🚀 Improvements
- **22-Driver Support**: Expanded the data pipeline and frontend visualization to support the full 2026 grid.
- **DNF "Drop" Visual**: Implemented specialized logic to visually "drop" retired drivers to P22, providing clear contextual attrition data without breaking chart continuity.
- **Hierarchical Data Architecture**: Migrated to a driver-centric JSON structure for optimized client-side rendering.

---

## v2.0.0 - MLOps Transformation
**Date**: April 2026

### 🏗️ Architecture
- **Next.js 15 Migration**: Rebuilt the dashboard using the latest Next.js 15 frameworks for superior performance.
- **Automated Pipeline**: Integrated `master_pipeline.py` for autonomous race data ingestion and AI reporting.
- **GitHub Actions Integration**: Full CI/CD for automated data updates and Vercel deployments.

---

## v1.0.0 - Initial Prototype
**Date**: March 2026

### 🏁 MVP
- **Baseline Models**: Initial XGBoost/LightGBM implementations for race pace prediction.
- **Static Reports**: Basic HTML exports of race simulations.
