-- Silver: curated races snapshot in ``main.f1_history``.
--
-- Bronze contains five exact duplicate (season, round) rows. Deterministic
-- deduplication by (season, round) keeps the latest ingested metadata.
CREATE OR REPLACE TABLE main.f1_history.silver_races
CLUSTER BY (season, round) AS
WITH deduped AS (
  SELECT
    season,
    round,
    initcap(trim(raceName)) AS race_name,
    date AS race_date,
    lower(trim(circuitId)) AS circuit_id,
    ingestion_timestamp,
    ROW_NUMBER() OVER (
      PARTITION BY season, round
      ORDER BY ingestion_timestamp DESC
    ) AS rn
  FROM formula1.bronze.races
)
SELECT
  season,
  round,
  race_name,
  race_date,
  circuit_id,
  ingestion_timestamp AS source_ingested_at,
  concat(CAST(season AS STRING), '_R', lpad(CAST(round AS STRING), 2, '0')) AS batch_id,
  current_timestamp() AS created_at,
  current_timestamp() AS updated_at
FROM deduped
WHERE rn = 1;
