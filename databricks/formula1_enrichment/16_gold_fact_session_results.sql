-- Gold Fact: unified Grand Prix (RACE) and Sprint (SPRINT) session results.
--
-- Adapted from the Kimball Star Schema design with every course bug fixed:
--   * Strictly gates ``is_win``, ``is_podium``, and ``has_points`` on ``is_classified``.
--   * Liquid clustered by ``(season, session_type, circuit_id)`` + Delta CDF enabled.
--   * Enriched with ``driver_age_at_race_years``, ``is_home_race``, and
--     ``is_home_region`` for leakage-free ML feature engineering & Gemini context.
CREATE OR REPLACE TABLE main.f1_history.gold_fact_session_results
CLUSTER BY (season, session_type, circuit_id)
TBLPROPERTIES ('delta.enableChangeDataFeed' = 'true') AS
WITH combined AS (
  SELECT
    season,
    round,
    'RACE' AS session_type,
    race_name,
    race_date,
    circuit_id,
    driver_id,
    constructor_id,
    grid_position,
    finish_position,
    position_text,
    points,
    laps_completed,
    car_number,
    status,
    is_classified,
    is_dnf,
    is_win,
    is_podium,
    is_pole,
    positions_gained,
    source_ingested_at
  FROM main.f1_history.silver_results
  UNION ALL
  SELECT
    season,
    round,
    'SPRINT' AS session_type,
    race_name,
    race_date,
    circuit_id,
    driver_id,
    constructor_id,
    grid_position,
    finish_position,
    position_text,
    points,
    laps_completed,
    car_number,
    status,
    is_classified,
    is_dnf,
    is_win,
    is_podium,
    is_pole,
    positions_gained,
    source_ingested_at
  FROM main.f1_history.silver_sprints
)
SELECT
  c.season,
  c.round,
  c.session_type,
  c.race_name,
  COALESCE(c.race_date, r.race_date) AS race_date,
  c.circuit_id,
  r.country AS circuit_country,
  r.circuit_region,
  c.driver_id,
  d.full_name AS driver_name,
  d.nationality AS driver_nationality,
  d.region AS driver_region,
  c.constructor_id,
  co.constructor_name,
  c.grid_position,
  c.finish_position,
  c.position_text,
  c.points,
  c.laps_completed,
  c.car_number,
  c.status,
  c.is_classified,
  c.is_dnf,
  c.is_win,
  c.is_podium,
  c.is_pole,
  c.is_classified AND COALESCE(c.points, 0.0) > 0.0 AS has_points,
  c.positions_gained,
  CASE
    WHEN d.date_of_birth IS NOT NULL AND COALESCE(c.race_date, r.race_date) IS NOT NULL
      THEN ROUND(datediff(COALESCE(c.race_date, r.race_date), d.date_of_birth) / 365.25, 2)
  END AS driver_age_at_race_years,
  COALESCE(lower(d.home_country) = lower(r.country), FALSE) AS is_home_race,
  COALESCE(
    d.region IS NOT NULL
    AND d.region <> 'Other'
    AND lower(d.region) = lower(r.circuit_region),
    FALSE
  ) AS is_home_region,
  c.source_ingested_at
FROM combined AS c
LEFT JOIN main.f1_history.gold_dim_races AS r
  ON c.season = r.season
  AND c.round = r.round
LEFT JOIN main.f1_history.gold_dim_drivers AS d
  ON c.driver_id = d.driver_id
LEFT JOIN main.f1_history.gold_dim_constructors AS co
  ON c.constructor_id = co.constructor_id;
