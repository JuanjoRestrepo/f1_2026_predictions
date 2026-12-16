-- Gold Analytics Mart: All-Time Constructor Dominance & Era-Adjusted Efficiency.
--
-- Mirrors ``gold_driver_dominance`` for constructors, strictly counting
-- official WCC titles (``season >= 1958``) and FIA Grand Prix wins/podiums.
CREATE OR REPLACE TABLE main.f1_history.gold_constructor_dominance
CLUSTER BY (constructor_id)
TBLPROPERTIES ('delta.enableChangeDataFeed' = 'true') AS
WITH career AS (
  SELECT
    constructor_id,
    MAX(constructor_name) AS constructor_name,
    MAX(nationality) AS nationality,
    MAX(constructor_region) AS constructor_region,
    MIN(season) AS first_season,
    MAX(season) AS last_season,
    CAST(COUNT(DISTINCT season) AS INT) AS seasons_active,
    CAST(SUM(gp_entries) AS INT) AS gp_entries,
    CAST(SUM(CASE WHEN is_champion THEN 1 ELSE 0 END) AS INT) AS total_championships,
    CAST(SUM(gp_wins) AS INT) AS gp_wins,
    CAST(SUM(gp_podiums) AS INT) AS gp_podiums,
    CAST(SUM(gp_poles) AS INT) AS gp_poles,
    ROUND(SUM(total_points), 2) AS career_points,
    ROUND(AVG(reliability_finish_rate_pct), 2) AS reliability_finish_rate_pct,
    ROUND(AVG(points_share_pct), 2) AS avg_season_points_share_pct
  FROM main.f1_history.gold_constructor_standings
  GROUP BY constructor_id
  HAVING SUM(gp_wins) >= 1 OR SUM(gp_podiums) >= 3 OR SUM(CASE WHEN is_champion THEN 1 ELSE 0 END) >= 1
)
SELECT
  constructor_id,
  constructor_name,
  nationality,
  constructor_region,
  first_season,
  last_season,
  seasons_active,
  gp_entries,
  total_championships,
  gp_wins,
  gp_podiums,
  gp_poles,
  career_points,
  reliability_finish_rate_pct,
  ROUND(CASE WHEN gp_entries > 0 THEN 100.0 * gp_wins / gp_entries ELSE 0.0 END, 2)
    AS win_rate_pct,
  ROUND(CASE WHEN gp_entries > 0 THEN 100.0 * gp_podiums / gp_entries ELSE 0.0 END, 2)
    AS podium_rate_pct,
  CAST((total_championships * 100) + (gp_wins * 10) + (gp_podiums * 3) AS INT)
    AS greatness_score,
  ROUND(
    (CASE WHEN gp_entries > 0 THEN 100.0 * gp_wins / gp_entries ELSE 0.0 END) * 1.5
    + (CASE WHEN gp_entries > 0 THEN 100.0 * gp_podiums / gp_entries ELSE 0.0 END) * 0.5
    + (CASE WHEN seasons_active > 0 THEN 100.0 * total_championships / seasons_active ELSE 0.0 END) * 1.2
    + avg_season_points_share_pct,
    2
  ) AS era_adjusted_dominance_index
FROM career;
