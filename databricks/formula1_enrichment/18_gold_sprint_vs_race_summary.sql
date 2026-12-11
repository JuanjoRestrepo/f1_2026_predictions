-- Gold Mart: Sprint vs Grand Prix split (2021+ Sprint era) for drivers and constructors.
--
-- Enables the dashboard's Sprint vs Grand Prix Points Split panel and powers
-- Sprint specialization analysis for the 6 sprint rounds on the calendar.
CREATE OR REPLACE TABLE main.f1_history.gold_sprint_vs_race_summary
CLUSTER BY (entity_type, entity_id) AS
WITH driver_codes (driver_id, driver_code) AS (
  VALUES
    ('albon', 'ALB'),
    ('alonso', 'ALO'),
    ('antonelli', 'ANT'),
    ('bearman', 'BEA'),
    ('bortoleto', 'BOR'),
    ('bottas', 'BOT'),
    ('colapinto', 'COL'),
    ('doohan', 'DOO'),
    ('gasly', 'GAS'),
    ('hadjar', 'HAD'),
    ('hamilton', 'HAM'),
    ('hulkenberg', 'HUL'),
    ('lawson', 'LAW'),
    ('leclerc', 'LEC'),
    ('lindblad', 'LIN'),
    ('kevin_magnussen', 'MAG'),
    ('norris', 'NOR'),
    ('ocon', 'OCO'),
    ('perez', 'PER'),
    ('piastri', 'PIA'),
    ('ricciardo', 'RIC'),
    ('russell', 'RUS'),
    ('sainz', 'SAI'),
    ('stroll', 'STR'),
    ('tsunoda', 'TSU'),
    ('max_verstappen', 'VER'),
    ('vettel', 'VET'),
    ('zhou', 'ZHO')
),
driver_split AS (
  SELECT
    'driver' AS entity_type,
    f.driver_id AS entity_id,
    COALESCE(dc.driver_code, upper(left(f.driver_id, 3))) AS entity_code,
    MAX(COALESCE(f.driver_name, initcap(replace(f.driver_id, '_', ' ')))) AS entity_name,
    SUM(CASE WHEN f.session_type = 'RACE' THEN 1 ELSE 0 END) AS race_starts,
    SUM(CASE WHEN f.session_type = 'SPRINT' THEN 1 ELSE 0 END) AS sprint_starts,
    ROUND(SUM(CASE WHEN f.session_type = 'RACE' THEN COALESCE(f.points, 0.0) ELSE 0.0 END), 1) AS race_points,
    ROUND(SUM(CASE WHEN f.session_type = 'SPRINT' THEN COALESCE(f.points, 0.0) ELSE 0.0 END), 1) AS sprint_points,
    SUM(CASE WHEN f.session_type = 'RACE' AND f.is_win THEN 1 ELSE 0 END) AS race_wins,
    SUM(CASE WHEN f.session_type = 'SPRINT' AND f.is_win THEN 1 ELSE 0 END) AS sprint_wins,
    ROUND(AVG(CASE WHEN f.session_type = 'RACE' AND f.is_classified THEN f.finish_position END), 2) AS race_avg_finish,
    ROUND(AVG(CASE WHEN f.session_type = 'SPRINT' AND f.is_classified THEN f.finish_position END), 2) AS sprint_avg_finish,
    ROUND(AVG(CASE WHEN f.session_type = 'SPRINT' THEN f.positions_gained END), 2) AS sprint_avg_positions_gained,
    ROUND(AVG(CASE WHEN f.session_type = 'RACE' THEN f.positions_gained END), 2) AS race_avg_positions_gained,
    MAX(f.season) AS last_season
  FROM main.f1_history.gold_fact_session_results AS f
  LEFT JOIN driver_codes AS dc
    ON f.driver_id = dc.driver_id
  WHERE f.season >= 2021
  GROUP BY f.driver_id, dc.driver_code
  HAVING SUM(CASE WHEN f.session_type = 'SPRINT' THEN 1 ELSE 0 END) > 0
),
constructor_split AS (
  SELECT
    'constructor' AS entity_type,
    f.constructor_id AS entity_id,
    upper(left(f.constructor_id, 3)) AS entity_code,
    MAX(COALESCE(f.constructor_name, initcap(replace(f.constructor_id, '_', ' ')))) AS entity_name,
    SUM(CASE WHEN f.session_type = 'RACE' THEN 1 ELSE 0 END) AS race_starts,
    SUM(CASE WHEN f.session_type = 'SPRINT' THEN 1 ELSE 0 END) AS sprint_starts,
    ROUND(SUM(CASE WHEN f.session_type = 'RACE' THEN COALESCE(f.points, 0.0) ELSE 0.0 END), 1) AS race_points,
    ROUND(SUM(CASE WHEN f.session_type = 'SPRINT' THEN COALESCE(f.points, 0.0) ELSE 0.0 END), 1) AS sprint_points,
    SUM(CASE WHEN f.session_type = 'RACE' AND f.is_win THEN 1 ELSE 0 END) AS race_wins,
    SUM(CASE WHEN f.session_type = 'SPRINT' AND f.is_win THEN 1 ELSE 0 END) AS sprint_wins,
    ROUND(AVG(CASE WHEN f.session_type = 'RACE' AND f.is_classified THEN f.finish_position END), 2) AS race_avg_finish,
    ROUND(AVG(CASE WHEN f.session_type = 'SPRINT' AND f.is_classified THEN f.finish_position END), 2) AS sprint_avg_finish,
    ROUND(AVG(CASE WHEN f.session_type = 'SPRINT' THEN f.positions_gained END), 2) AS sprint_avg_positions_gained,
    ROUND(AVG(CASE WHEN f.session_type = 'RACE' THEN f.positions_gained END), 2) AS race_avg_positions_gained,
    MAX(f.season) AS last_season
  FROM main.f1_history.gold_fact_session_results AS f
  WHERE f.season >= 2021
  GROUP BY f.constructor_id
  HAVING SUM(CASE WHEN f.session_type = 'SPRINT' THEN 1 ELSE 0 END) > 0
),
unioned AS (
  SELECT * FROM driver_split
  UNION ALL
  SELECT * FROM constructor_split
)
SELECT
  entity_type,
  entity_id,
  entity_code,
  entity_name,
  race_starts,
  sprint_starts,
  race_points,
  sprint_points,
  ROUND(race_points + sprint_points, 1) AS total_points,
  CASE
    WHEN (race_points + sprint_points) > 0
      THEN ROUND(sprint_points / (race_points + sprint_points) * 100.0, 2)
    ELSE 0.0
  END AS sprint_points_share_pct,
  race_wins,
  sprint_wins,
  race_avg_finish,
  sprint_avg_finish,
  CASE
    WHEN race_avg_finish IS NOT NULL AND sprint_avg_finish IS NOT NULL
      THEN ROUND(race_avg_finish - sprint_avg_finish, 2)
  END AS sprint_vs_race_finish_delta,
  sprint_avg_positions_gained,
  race_avg_positions_gained,
  last_season
FROM unioned;
