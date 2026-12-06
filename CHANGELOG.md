# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Added
- **Circuit DNA panel on every race page**: the export task writes
  `circuit_dna_<season>.json` from `formula1.gold.circuit_dna_2026` into the
  published bundle, and the race page renders the circuit's hybrid-era
  signature, pole-to-win rate, places gained, DNF rate and top winners. The
  panel hides when the artifact is absent, so an older bundle still renders.
- **Formula 1 catalog enrichment (`databricks/formula1_enrichment/`)**:
  curated `formula1.silver.*` snapshot (circuits, drivers, constructors, races,
  results, sprints) that deduplicates the bronze extract and normalises ids and
  names, plus `formula1.gold.circuit_dna` with all-time and modern (2014+) era
  metrics and `formula1.gold.circuit_dna_2026` mapping our 23-round calendar to
  circuit history. The SQL is versioned and executable through an idempotent
  runner; a unit test fails if the hard-coded calendar drifts from
  `reports/2026/calendar.json`.

### Fixed
- **A completed race no longer takes the pre-race path when the round drifts
  (`scripts/master_pipeline.py`)**: FastF1 resolves sessions by round from the
  upstream schedule, but the curated 2026 calendar can place an event on a
  different round. The round lookup then returned no laps, so R16/R19/R21 kept
  the “currently being synchronized” actual insight and geometry-only telemetry
  behind green jobs. `_load_by_event_name_fallback` now retries the session by
  event name; genuinely upcoming races still resolve to no laps and stay
  pre-race. Runbook §4.14 documents the diagnosis and the artifact check.
- **A Gemini failure no longer overwrites a real strategy insight
  (`scripts/master_pipeline.py`)**: when `call_ai_with_retry` returned `None`
  the pipeline kept the documented placeholder and saved it over a previously
  generated `proven_strategy_insight`, so a rebuild could only improve a round
  when every call succeeded. Twelve of 22 rounds were serving placeholder copy
  behind green jobs. The pipeline now preserves a real existing insight
  (≥120 chars, no `currently being synchronized`) and logs a `WARNING`; the
  `--skip-ai` path uses the same predicate instead of accepting any non-empty
  string.
- **Runbook §4.12/§4.13**: documents the preservation behaviour and the
  published-artifact audit, and the key-rotation procedure with the two traps
  measured during the December rotation (`get_settings()` caches the key per
  process; a green job can still contain fallback copy).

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
