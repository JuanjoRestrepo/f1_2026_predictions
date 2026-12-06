-- Gold: one row per circuit and era with a historical "DNA" signature.
--
-- Two eras are materialised so the dashboard can separate all-time history from
-- the modern hybrid era, which is far more relevant to a 2026 prediction:
--   all_time  every result since 1950
--   modern    2014 onwards (hybrid era)
--
-- Built from ``silver.results`` and ``silver.circuits``. Every finish metric is
-- gated on ``is_classified`` because Ergast fills a numeric position even for
-- retirements.
--
-- ``dna_signature`` is a coarse label meant for narrative and dashboard copy:
--   position_critical   pole sitter wins often and overtaking gains are small
--   overtaking_friendly average positions gained per classified finish >= 4
--   attrition_heavy     retirement rate >= 35%
--   balanced            everything else
CREATE OR REPLACE TABLE formula1.gold.circuit_dna AS
WITH eras AS (
  SELECT 'all_time' AS era, 1950 AS since_season
  UNION ALL
  SELECT 'modern' AS era, 2014 AS since_season
),
race_level AS (
  SELECT
    e.era,
    e.since_season,
    r.circuit_id,
    r.season,
    r.round,
    MAX(CASE WHEN r.is_win THEN r.driver_id END) AS winner_driver_id,
    MAX(CASE WHEN r.is_win THEN r.constructor_id END)
      AS winner_constructor_id,
    MAX(CASE WHEN r.is_win THEN r.grid_position END) AS winner_grid,
    MAX(CASE WHEN r.is_pole THEN r.driver_id END) AS pole_driver_id,
    COUNT(*) AS entrants,
    SUM(CASE WHEN r.is_dnf THEN 1 ELSE 0 END) AS retirements,
    AVG(CASE WHEN r.is_classified THEN r.finish_position END)
      AS avg_finish_position,
    AVG(
      CASE
        WHEN r.grid_position > 0 AND r.is_classified
          THEN r.grid_position - r.finish_position
      END
    ) AS avg_positions_gained
  FROM formula1.silver.results AS r
  CROSS JOIN eras AS e
  WHERE r.circuit_id IS NOT NULL
    AND (e.era = 'all_time' OR r.season >= e.since_season)
  GROUP BY e.era, e.since_season, r.circuit_id, r.season, r.round
),
circuit_base AS (
  SELECT
    era,
    since_season,
    circuit_id,
    COUNT(*) AS races_held,
    COUNT(DISTINCT season) AS seasons_hosted,
    MIN(season) AS first_season,
    MAX(season) AS last_season,
    COUNT(DISTINCT winner_driver_id) AS distinct_winners,
    COUNT(DISTINCT pole_driver_id) AS distinct_poles,
    AVG(winner_grid) AS avg_winner_grid,
    AVG(
      CASE WHEN winner_driver_id = pole_driver_id THEN 1.0 ELSE 0.0 END
    ) AS pole_win_rate,
    SUM(retirements) / SUM(entrants) AS dnf_rate,
    AVG(avg_finish_position) AS avg_finish_position,
    AVG(avg_positions_gained) AS avg_positions_gained,
    MAX_BY(winner_driver_id, season * 100 + round) AS last_winner_driver_id,
    MAX_BY(
      winner_constructor_id, season * 100 + round
    ) AS last_winner_constructor_id
  FROM race_level
  GROUP BY era, since_season, circuit_id
),
driver_wins AS (
  SELECT
    e.era,
    r.circuit_id,
    r.driver_id,
    COUNT(*) AS wins,
    ROW_NUMBER() OVER (
      PARTITION BY e.era, r.circuit_id ORDER BY COUNT(*) DESC, r.driver_id
    ) AS rn
  FROM formula1.silver.results AS r
  CROSS JOIN eras AS e
  WHERE r.is_win
    AND r.circuit_id IS NOT NULL
    AND (e.era = 'all_time' OR r.season >= e.since_season)
  GROUP BY e.era, r.circuit_id, r.driver_id
),
constructor_wins AS (
  SELECT
    e.era,
    r.circuit_id,
    r.constructor_id,
    COUNT(*) AS wins,
    ROW_NUMBER() OVER (
      PARTITION BY e.era, r.circuit_id
      ORDER BY COUNT(*) DESC, r.constructor_id
    ) AS rn
  FROM formula1.silver.results AS r
  CROSS JOIN eras AS e
  WHERE r.is_win
    AND r.circuit_id IS NOT NULL
    AND (e.era = 'all_time' OR r.season >= e.since_season)
  GROUP BY e.era, r.circuit_id, r.constructor_id
),
signature AS (
  SELECT
    b.*,
    CASE
      WHEN b.pole_win_rate >= 0.45 AND b.avg_positions_gained < 2
        THEN 'position_critical'
      WHEN b.avg_positions_gained >= 4 THEN 'overtaking_friendly'
      WHEN b.dnf_rate >= 0.35 THEN 'attrition_heavy'
      ELSE 'balanced'
    END AS dna_signature
  FROM circuit_base AS b
)
SELECT
  s.era,
  s.since_season,
  s.circuit_id,
  c.circuit_name,
  c.country,
  c.locality,
  c.latitude,
  c.longitude,
  c.has_coordinates,
  s.races_held,
  s.seasons_hosted,
  s.first_season,
  s.last_season,
  s.distinct_winners,
  s.distinct_poles,
  ROUND(s.avg_winner_grid, 2) AS avg_winner_grid,
  ROUND(s.pole_win_rate, 3) AS pole_win_rate,
  ROUND(s.dnf_rate, 3) AS dnf_rate,
  ROUND(s.avg_finish_position, 2) AS avg_finish_position,
  ROUND(s.avg_positions_gained, 2) AS avg_positions_gained,
  s.last_winner_driver_id,
  s.last_winner_constructor_id,
  dw.driver_id AS top_winner_driver_id,
  dw.wins AS top_winner_driver_wins,
  cw.constructor_id AS top_winner_constructor_id,
  cw.wins AS top_winner_constructor_wins,
  s.dna_signature
FROM signature AS s
LEFT JOIN formula1.silver.circuits AS c
  ON c.circuit_id = s.circuit_id
LEFT JOIN driver_wins AS dw
  ON dw.era = s.era
  AND dw.circuit_id = s.circuit_id
  AND dw.rn = 1
LEFT JOIN constructor_wins AS cw
  ON cw.era = s.era
  AND cw.circuit_id = s.circuit_id
  AND cw.rn = 1;
