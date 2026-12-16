-- Silver: curated Grand Prix race results in ``main.f1_history``.
--
-- Bronze has 106 duplicate (season, round, driverId) groups from the pre-1965
-- era. We keep the latest ingestion per driver/race and enrich each row with
-- the circuit and classification flags.
--
-- ``positionText = 'R'`` marks a retirement. Ergast still fills ``position``
-- for retired cars, so every finish metric must be gated on ``is_classified``.
CREATE OR REPLACE TABLE main.f1_history.silver_results
CLUSTER BY (season, circuit_id, driver_id) AS
WITH deduped AS (
  SELECT
    *,
    ROW_NUMBER() OVER (
      PARTITION BY season, round, lower(trim(driverId))
      ORDER BY ingestion_timestamp DESC
    ) AS rn
  FROM formula1.bronze.results
)
SELECT
  d.season,
  d.round,
  r.race_name,
  d.date AS race_date,
  r.circuit_id,
  lower(trim(d.driverId)) AS driver_id,
  lower(trim(d.constructorId)) AS constructor_id,
  d.grid AS grid_position,
  d.position AS finish_position,
  d.positionText AS position_text,
  CAST(d.points AS DOUBLE) AS points,
  d.laps AS laps_completed,
  d.number AS car_number,
  d.status AS status,
  d.positionText <> 'R' AS is_classified,
  d.positionText = 'R' AS is_dnf,
  d.position = 1 AND d.positionText <> 'R' AS is_win,
  d.position <= 3 AND d.positionText <> 'R' AS is_podium,
  d.grid = 1 AS is_pole,
  CASE
    WHEN d.grid > 0 AND d.positionText <> 'R' THEN d.grid - d.position
  END AS positions_gained,
  d.ingestion_timestamp AS source_ingested_at,
  concat(CAST(d.season AS STRING), '_R', lpad(CAST(d.round AS STRING), 2, '0')) AS batch_id,
  current_timestamp() AS created_at,
  current_timestamp() AS updated_at
FROM deduped AS d
LEFT JOIN main.f1_history.silver_races AS r
  ON d.season = r.season
  AND d.round = r.round
WHERE d.rn = 1
  AND d.season IS NOT NULL
  AND d.round IS NOT NULL
  AND d.driverId IS NOT NULL
  AND trim(d.driverId) <> '';
