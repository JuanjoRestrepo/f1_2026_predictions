-- Gold Analytics Mart: FIA-accurate Formula 1 World Drivers' Championship
-- (WDC) standings per season (1950–2026+) in ``main.f1_history``.
--
-- Fixes the course view bug where Sprints inflated ``race_starts``,
-- ``number_of_wins``, and ``number_of_podiums``:
--   * ``total_points`` sums both Grand Prix (RACE) and Sprint (SPRINT) points.
--   * ``gp_starts``, ``gp_wins``, ``gp_podiums``, and ``gp_poles`` are strictly
--     gated to ``session_type = 'RACE'`` (and ``is_classified`` for results).
--   * ``sprint_starts``, ``sprint_wins``, and ``sprint_podiums`` are tracked
--     separately so FIA tie-breakers rank on ``total_points DESC, gp_wins DESC,
--     gp_podiums DESC``.
CREATE OR REPLACE TABLE main.f1_history.gold_driver_standings
CLUSTER BY (season, driver_id)
TBLPROPERTIES ('delta.enableChangeDataFeed' = 'true') AS
WITH driver_primary_team AS (
  SELECT
    season,
    driver_id,
    constructor_id AS primary_constructor_id,
    ROW_NUMBER() OVER (
      PARTITION BY season, driver_id
      ORDER BY COUNT(*) DESC, MAX(round) DESC
    ) AS team_rn
  FROM main.f1_history.gold_fact_session_results
  WHERE session_type = 'RACE'
    AND constructor_id IS NOT NULL
  GROUP BY season, driver_id, constructor_id
),
agg AS (
  SELECT
    f.season,
    f.driver_id,
    COALESCE(d.full_name, initcap(replace(f.driver_id, '_', ' '))) AS full_name,
    COALESCE(d.nationality, 'Unknown') AS nationality,
    COALESCE(d.region, 'Other') AS driver_region,
    COUNT_IF(f.session_type = 'RACE') AS gp_starts,
    COUNT_IF(f.session_type = 'RACE' AND f.is_win) AS gp_wins,
    COUNT_IF(f.session_type = 'RACE' AND f.is_podium) AS gp_podiums,
    COUNT_IF(f.session_type = 'RACE' AND f.is_pole) AS gp_poles,
    COUNT_IF(f.session_type = 'SPRINT') AS sprint_starts,
    COUNT_IF(f.session_type = 'SPRINT' AND f.is_win) AS sprint_wins,
    COUNT_IF(f.session_type = 'SPRINT' AND f.is_podium) AS sprint_podiums,
    ROUND(SUM(COALESCE(f.points, 0.0)), 2) AS total_points
  FROM main.f1_history.gold_fact_session_results AS f
  LEFT JOIN main.f1_history.gold_dim_drivers AS d
    ON f.driver_id = d.driver_id
  GROUP BY
    f.season,
    f.driver_id,
    COALESCE(d.full_name, initcap(replace(f.driver_id, '_', ' '))),
    COALESCE(d.nationality, 'Unknown'),
    COALESCE(d.region, 'Other')
),
ranked AS (
  SELECT
    a.season,
    CAST(
      RANK() OVER (
        PARTITION BY a.season
        ORDER BY a.total_points DESC, a.gp_wins DESC, a.gp_podiums DESC, a.gp_starts DESC
      ) AS INT
    ) AS standing,
    a.driver_id,
    a.full_name,
    a.nationality,
    a.driver_region,
    pt.primary_constructor_id,
    COALESCE(c.constructor_name, initcap(replace(pt.primary_constructor_id, '_', ' ')))
      AS primary_constructor_name,
    a.gp_starts,
    a.gp_wins,
    a.gp_podiums,
    a.gp_poles,
    a.sprint_starts,
    a.sprint_wins,
    a.sprint_podiums,
    a.total_points,
    ROUND(
      CASE
        WHEN SUM(a.total_points) OVER (PARTITION BY a.season) > 0
          THEN 100.0 * a.total_points / SUM(a.total_points) OVER (PARTITION BY a.season)
        ELSE 0.0
      END,
      2
    ) AS points_share_pct,
    ROUND(
      MAX(a.total_points) OVER (PARTITION BY a.season) - a.total_points,
      2
    ) AS gap_to_champion
  FROM agg AS a
  LEFT JOIN driver_primary_team AS pt
    ON a.season = pt.season
    AND a.driver_id = pt.driver_id
    AND pt.team_rn = 1
  LEFT JOIN main.f1_history.gold_dim_constructors AS c
    ON pt.primary_constructor_id = c.constructor_id
)
SELECT
  season,
  standing,
  driver_id,
  full_name,
  nationality,
  driver_region,
  primary_constructor_id,
  primary_constructor_name,
  gp_starts,
  gp_wins,
  gp_podiums,
  gp_poles,
  sprint_starts,
  sprint_wins,
  sprint_podiums,
  total_points,
  points_share_pct,
  gap_to_champion,
  standing = 1 AS is_champion
FROM ranked;
