# Production AI/BI Genie Space — F1 Predictive Intelligence & Lakehouse Analyst

This document records the production Databricks AI/BI Genie Space provisioned for the **`f1_2026_predictions`** platform. It is strictly isolated from the standalone course Genie Space (`01f1f8a53c3d17f89c139a4957564909`), which remains untouched on `formula1.gold.*`.

## Provisioning Metadata

| Field | Value |
|---|---|
| **Space Title** | `F1 Predictive Intelligence & Lakehouse Analyst` |
| **Space ID** | `01f1f99ef8c816f2aec1b17dcba5b82c` |
| **Workspace** | `https://dbc-10b40c30-2dab.cloud.databricks.com` (`f1_personal`) |
| **Direct URL** | [Open in Databricks Genie](https://dbc-10b40c30-2dab.cloud.databricks.com/genie/rooms/01f1f99ef8c816f2aec1b17dcba5b82c?o=7474651061776185) |
| **SQL Warehouse** | `Serverless Starter Warehouse` (`0b711c5cabf4fbc6`) |
| **Owner** | `restrepojuanjo@gmail.com` |
| **Parent Folder** | `/Users/restrepojuanjo@gmail.com` |

## Curated Unity Catalog Data Sources (9 Tables)

All data sources reside in our isolated production schemas (`main.f1_history` and `main.f1_2026_prod`), with format assistance and entity matching enabled on key dimensions:

1. `main.f1_history.gold_driver_standings` — FIA-accurate WDC standings (1950–2026+; `total_points` includes Sprints, while `gp_starts`/`gp_wins`/`gp_podiums` strictly exclude Sprints).
2. `main.f1_history.gold_constructor_standings` — FIA-accurate WCC standings (1950–2026+; official WCC `is_champion` gated to `season >= 1958`).
3. `main.f1_history.gold_driver_dominance` — All-time Hall of Fame drivers with raw `greatness_score` and calendar-normalized `era_adjusted_dominance_index`.
4. `main.f1_history.gold_constructor_dominance` — All-time Hall of Fame constructors with `reliability_finish_rate_pct`, `greatness_score`, and `era_adjusted_dominance_index`.
5. `main.f1_history.gold_circuit_dna_2026` — 23-round 2026 calendar Circuit DNA (`modern_dna_signature`, `modern_pole_win_rate`, `modern_dnf_rate`, `modern_top_winner_driver_name`).
6. `main.f1_history.gold_sprint_vs_race_summary` — 2021+ Sprint-era efficiency splits for drivers and constructors.
7. `main.f1_history.gold_driver_circuit_history` — Modern-era (2014+) driver track record per circuit with 3-letter FIA codes.
8. `main.f1_history.pipeline_batch_control` — Stateful incremental batch control plane (`pending | in_progress | completed | failed`, `rows_processed`, `attempt_count`, `job_run_id`).
9. `main.f1_2026_prod.driver_features_gold` — Live Lakeflow DLT Gold telemetry features (`mean_pace_seconds`, `fastest_lap_seconds`, `tyre_degradation_slope`).

## FIA Domain Glossary Configured in Space Instructions

- **Grand Prix vs Sprint Counts:** `gp_wins`, `gp_podiums`, `gp_starts`, and `gp_poles` count **Grand Prix (`RACE`) sessions only**; `total_points` aggregates both `RACE` and `SPRINT` points per official FIA regulations.
- **Official WCC Cutoff:** World Constructors' Championship titles begin in `1958` (`is_champion = true`).
- **Greatness Score:** `(total_championships * 100) + (gp_wins * 10) + (gp_podiums * 3)`.
- **Era-Adjusted Dominance Index:** `1.5 * win_rate_pct + 0.5 * podium_rate_pct + 1.2 * titles_per_season_pct + avg_season_points_share_pct`, enabling fair cross-era comparisons between 7-race 1950s calendars and 24-race modern seasons.

## Curated Benchmark Prompts & Live Smoke Verification

1. *"Who won the 2026 World Drivers' and Constructors' Championships and by what points margin?"*
   - **Live Verification (`2026-12-16`):** Executed `WITH champion AS (...) SELECT ... FROM main.f1_history.gold_driver_standings WHERE season = 2026` → **Andrea Kimi Antonelli, 442.0 pts, +101.0 pts margin over P2** (`status: COMPLETED`, `row_count: 1`).
2. *"Compare top 10 all-time drivers by greatness_score vs era_adjusted_dominance_index."*
3. *"Which 2026 circuits have the highest modern pole-to-win conversion rate and DNF rate?"*
4. *"Show the latest incremental ingestion batches and total rows processed in pipeline_batch_control."*
