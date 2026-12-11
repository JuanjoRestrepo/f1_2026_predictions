# Formula 1 Historical Star Schema & Circuit DNA (`main.f1_history`)

Curated Medallion Lakehouse (Silver + Gold Star Schema + Circuit DNA + Sprint/Driver Analytics) owned by **`f1_2026_predictions`**.

## Isolation Architecture

- **Read-only source:** reads raw Ergast/Jolpica historical extracts from `formula1.bronze.*`.
- **Isolated target schema:** materializes all Silver and Gold tables exclusively inside **`main.f1_history`**, guaranteeing **zero schema collision** with standalone Databricks course notebooks in `formula1.silver.*` / `formula1.gold.*`.

## Layers

| Layer | Table | Clustering / Delta Props | Purpose |
|---|---|---|---|
| Setup | `main.f1_history` | Schema | Isolated historical Lakehouse schema |
| Silver | `main.f1_history.silver_circuits` | `CLUSTER BY (circuit_id)` | Deduped circuits, normalized country, coordinates flag |
| Silver | `main.f1_history.silver_drivers` | `CLUSTER BY (driver_id)` | Deduped drivers, fixed `date_of_birth`, clean `full_name` |
| Silver | `main.f1_history.silver_constructors` | `CLUSTER BY (constructor_id)` | Deduped constructors, title-cased name & nationality |
| Silver | `main.f1_history.silver_races` | `CLUSTER BY (season, round)` | Deterministic deduped races |
| Silver | `main.f1_history.silver_results` | `CLUSTER BY (season, circuit_id, driver_id)` | GP results with `is_classified`, `is_dnf`, `is_win`, `is_podium`, `is_pole`, `positions_gained` |
| Silver | `main.f1_history.silver_sprints` | `CLUSTER BY (season, circuit_id, driver_id)` | Sprint results (2021+), schema aligned 1:1 with `silver_results` |
| Gold | `main.f1_history.gold_circuit_dna` | `CLUSTER BY (era, circuit_id)` + CDF | All-time & modern (2014+) Circuit DNA + display driver names |
| Gold | `main.f1_history.gold_circuit_dna_2026` | `CLUSTER BY (round)` | Authoritative 23-round calendar mapped by event name + `latitude`/`longitude` |
| Gold | `main.f1_history.gold_ref_nationality_region` | Reference | Curated nationality → `home_country` & `region` lookup |
| Gold | `main.f1_history.gold_dim_races` | `CLUSTER BY (season, round)` | Conformed race dimension (`LEFT JOIN`, preserves `circuit_id`, `lat`/`long`, `circuit_region`) |
| Gold | `main.f1_history.gold_dim_drivers` | `CLUSTER BY (driver_id)` | Conformed driver dimension with career stats & geographic rollup |
| Gold | `main.f1_history.gold_dim_constructors` | `CLUSTER BY (constructor_id)` | Conformed constructor dimension with reliability & sprint totals |
| Gold | `main.f1_history.gold_fact_session_results` | `CLUSTER BY (season, session_type, circuit_id)` + CDF | Unified RACE + SPRINT fact table with `is_classified` gating, `driver_age_at_race_years`, `is_home_race`, `is_home_region` |
| Gold | `main.f1_history.gold_driver_circuit_history` | `CLUSTER BY (circuit_id, driver_id)` | Modern (2014+) driver track record per circuit with 3-letter FIA codes |
| Gold | `main.f1_history.gold_sprint_vs_race_summary` | `CLUSTER BY (entity_type, entity_id)` | Sprint vs Grand Prix points split (2021+) for drivers & constructors |

## Run

```bash
# Dry-run plan
uv run python databricks/formula1_enrichment/run.py --dry-run

# Materialize all tables + run DQ assertions (0 null PKs, 0 duplicate keys, rows > 0)
uv run python databricks/formula1_enrichment/run.py --profile f1_personal --optimize
```

Also governed as a DABs Lakeflow Job (`[prod] F1 History Star Schema Enrichment`) in `resources/manual_jobs.yml`.
