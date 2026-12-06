-- Silver: curated sprint results.
--
-- Sprint weekends started in 2021. The shape mirrors ``silver.results`` so the
-- two can be unioned later for a combined event-level view.
CREATE OR REPLACE TABLE formula1.silver.sprints AS
WITH deduped AS (
  SELECT
    *,
    ROW_NUMBER() OVER (
      PARTITION BY season, round, lower(trim(driverId))
      ORDER BY ingestion_timestamp DESC
    ) AS rn
  FROM formula1.bronze.sprints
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
  d.points AS points,
  d.laps AS laps_completed,
  d.number AS car_number,
  d.status AS status,
  d.positionText <> 'R' AS is_classified,
  d.positionText = 'R' AS is_dnf,
  d.position = 1 AND d.positionText <> 'R' AS is_win,
  d.grid = 1 AS is_pole,
  CASE
    WHEN d.grid > 0 AND d.positionText <> 'R' THEN d.grid - d.position
  END AS positions_gained,
  d.ingestion_timestamp AS source_ingested_at
FROM deduped AS d
LEFT JOIN formula1.silver.races AS r
  ON d.season = r.season
  AND d.round = r.round
WHERE d.rn = 1;
