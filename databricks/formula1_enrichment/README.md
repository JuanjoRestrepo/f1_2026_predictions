# Formula 1 catalog enrichment

Curated snapshot and Circuit DNA built from the `formula1` course catalog. The
bronze layer is the raw Ergast extract; the silver and gold layers below make it
usable by the 2026 prediction project.

## Layers

| Layer | Table | Purpose |
|---|---|---|
| silver | `formula1.silver.circuits` | One row per physical circuit, normalised country, coordinate flag |
| silver | `formula1.silver.drivers` | Normalised id, title-cased names, `full_name` |
| silver | `formula1.silver.constructors` | Normalised id, title-cased name and nationality |
| silver | `formula1.silver.races` | Deduplicated season/round/date/circuit |
| silver | `formula1.silver.results` | Deduplicated results with classification flags |
| silver | `formula1.silver.sprints` | Deduplicated sprint results, same shape as results |
| gold | `formula1.gold.circuit_dna` | One row per circuit **and era** (`all_time`, `modern`) with a performance signature |
| gold | `formula1.gold.circuit_dna_2026` | The modern-era DNA mapped onto our 23-round 2026 calendar |

## Cleaning rules

- **Duplicate circuits**: four names appear twice, two with an empty
  `circuitId`. Deduplication partitions by name + locality and prefers a
  non-empty id.
- **Missing coordinates**: `madring` (Madrid, 2026) has no lat/long. The row is
  kept with `has_coordinates = false` so the 2026 calendar still maps.
- **Duplicate races**: five exact duplicate `(season, round)` rows; removed with
  `SELECT DISTINCT` over business columns.
- **Duplicate results**: 106 duplicate `(season, round, driverId)` groups from
  the pre-1965 era; the latest ingestion wins.
- **Retirements**: Ergast fills a numeric `position` even when
  `positionText = 'R'`. Every finish metric is gated on `is_classified`.
- **Case**: bronze driver ids and names are mixed case; ids are lower-cased for
  joins and names are title-cased for display.

## Circuit DNA metrics

| Column | Meaning |
|---|---|
| `era` | `all_time` (1950+) or `modern` (2014+, hybrid era) |
| `races_held` | Race weekends with results at the circuit in that era |
| `seasons_hosted` | Distinct seasons with a race |
| `distinct_winners` / `distinct_poles` | Breadth of winners and pole sitters |
| `avg_winner_grid` | Average grid slot of the winner |
| `pole_win_rate` | Share of races won from pole |
| `dnf_rate` | Retirements divided by entrants |
| `avg_positions_gained` | Average places gained by classified finishers |
| `top_winner_driver_id` / `top_winner_constructor_id` | Most successful at the circuit |
| `dna_signature` | `position_critical`, `overtaking_friendly`, `attrition_heavy` or `balanced` |

## 2026 calendar mapping

The catalog's own 2026 schedule is stale: 24 rounds, different order, includes
Saudi Arabia, and puts Bahrain at round 4. Our dashboard calendar is the
authoritative one (23 rounds). `circuit_dna_2026` maps by event name, never by
round, because the offset between the two calendars is not constant.

Our "Spanish Grand Prix" (round 14) uses the same Barcelona profile as
"Barcelona Grand Prix" (round 7) in `configs/config.yaml`, so both map to
`catalunya`.

`circuit_dna_2026` uses the **modern** (2014+) metrics as its primary columns
and keeps `all_time_races_held` for context. Small-sample circuits (Miami,
Las Vegas, Qatar) are flagged by `modern_races_held`; treat their signature as
directional, not definitive.

## Run

```bash
python databricks/formula1_enrichment/run.py --profile f1_personal
```

The runner loads `.env` (supporting `DATABRICKS_CONFIG_PROFILE=f1_personal`), verifies that the resolved workspace matches `https://dbc-10b40c30-2dab.cloud.databricks.com` before executing any SQL, starts the serverless warehouse if needed, executes each SQL file in order, and prints the row count of every target table. It is idempotent.
