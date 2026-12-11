-- Gold Mart: modern-era (2014+) driver track record at each circuit.
--
-- Powering both the FastAPI ``/api/v1/drivers/{driver_id}/career`` endpoint and
-- the dashboard's per-circuit Driver Track-Record Badges. Maps Ergast
-- ``driver_id`` values to standard 3-letter FIA abbreviations so frontend race
-- tables join cleanly without fuzzy string matching.
CREATE OR REPLACE TABLE main.f1_history.gold_driver_circuit_history
CLUSTER BY (circuit_id, driver_id) AS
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
race_agg AS (
  SELECT
    circuit_id,
    driver_id,
    MAX(driver_name) AS driver_name,
    COUNT(*) AS starts,
    SUM(CASE WHEN is_win THEN 1 ELSE 0 END) AS wins,
    SUM(CASE WHEN is_podium THEN 1 ELSE 0 END) AS podiums,
    SUM(CASE WHEN is_pole THEN 1 ELSE 0 END) AS poles,
    ROUND(AVG(CASE WHEN is_classified THEN finish_position END), 2) AS avg_finish,
    ROUND(AVG(positions_gained), 2) AS avg_positions_gained,
    ROUND(AVG(CASE WHEN is_dnf THEN 1.0 ELSE 0.0 END), 3) AS dnf_rate,
    ROUND(SUM(COALESCE(points, 0.0)), 1) AS total_points,
    MAX(season) AS last_season
  FROM main.f1_history.gold_fact_session_results
  WHERE session_type = 'RACE'
    AND season >= 2014
    AND circuit_id IS NOT NULL
  GROUP BY circuit_id, driver_id
),
sprint_agg AS (
  SELECT
    circuit_id,
    driver_id,
    COUNT(*) AS sprint_starts,
    SUM(CASE WHEN is_win THEN 1 ELSE 0 END) AS sprint_wins,
    ROUND(SUM(COALESCE(points, 0.0)), 1) AS sprint_points
  FROM main.f1_history.gold_fact_session_results
  WHERE session_type = 'SPRINT'
    AND season >= 2021
    AND circuit_id IS NOT NULL
  GROUP BY circuit_id, driver_id
)
SELECT
  r.circuit_id,
  r.driver_id,
  COALESCE(dc.driver_code, upper(left(r.driver_id, 3))) AS driver_code,
  COALESCE(r.driver_name, initcap(replace(r.driver_id, '_', ' '))) AS driver_name,
  r.starts,
  r.wins,
  r.podiums,
  r.poles,
  r.avg_finish,
  r.avg_positions_gained,
  r.dnf_rate,
  r.total_points,
  COALESCE(s.sprint_starts, 0) AS sprint_starts,
  COALESCE(s.sprint_wins, 0) AS sprint_wins,
  COALESCE(s.sprint_points, 0.0) AS sprint_points,
  r.last_season
FROM race_agg AS r
LEFT JOIN sprint_agg AS s
  ON r.circuit_id = s.circuit_id
  AND r.driver_id = s.driver_id
LEFT JOIN driver_codes AS dc
  ON r.driver_id = dc.driver_id;
