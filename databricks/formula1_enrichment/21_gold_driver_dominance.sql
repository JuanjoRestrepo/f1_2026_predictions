-- Gold Analytics Mart: All-Time Driver Dominance & Era-Adjusted Hall of Fame.
--
-- Preserves the ``greatness_score`` formula from Formula1 Analytics Dashboard
-- ``(titles * 100) + (gp_wins * 10) + (gp_podiums * 3)`` using strictly
-- FIA-accurate GP counts (no Sprint inflation) and adds era-normalized rates
-- (``win_rate_pct``, ``podium_rate_pct``, ``era_adjusted_dominance_index``)
-- so 1950s–1980s legends compare fairly against modern 24-race calendars.
CREATE OR REPLACE TABLE main.f1_history.gold_driver_dominance
CLUSTER BY (driver_id)
TBLPROPERTIES ('delta.enableChangeDataFeed' = 'true') AS
WITH career AS (
  SELECT
    driver_id,
    MAX(full_name) AS full_name,
    MAX(nationality) AS nationality,
    MAX(driver_region) AS driver_region,
    MIN(season) AS first_season,
    MAX(season) AS last_season,
    CAST(COUNT(DISTINCT season) AS INT) AS seasons_active,
    CAST(SUM(gp_starts) AS INT) AS gp_starts,
    CAST(SUM(CASE WHEN is_champion THEN 1 ELSE 0 END) AS INT) AS total_championships,
    CAST(SUM(gp_wins) AS INT) AS gp_wins,
    CAST(SUM(gp_podiums) AS INT) AS gp_podiums,
    CAST(SUM(gp_poles) AS INT) AS gp_poles,
    CAST(SUM(sprint_wins) AS INT) AS sprint_wins,
    ROUND(SUM(total_points), 2) AS career_points,
    ROUND(AVG(points_share_pct), 2) AS avg_season_points_share_pct
  FROM main.f1_history.gold_driver_standings
  GROUP BY driver_id
  HAVING SUM(gp_wins) >= 1 OR SUM(gp_podiums) >= 3 OR SUM(CASE WHEN is_champion THEN 1 ELSE 0 END) >= 1
)
SELECT
  driver_id,
  full_name,
  nationality,
  driver_region,
  first_season,
  last_season,
  seasons_active,
  gp_starts,
  total_championships,
  gp_wins,
  gp_podiums,
  gp_poles,
  sprint_wins,
  career_points,
  ROUND(CASE WHEN gp_starts > 0 THEN 100.0 * gp_wins / gp_starts ELSE 0.0 END, 2)
    AS win_rate_pct,
  ROUND(CASE WHEN gp_starts > 0 THEN 100.0 * gp_podiums / gp_starts ELSE 0.0 END, 2)
    AS podium_rate_pct,
  ROUND(CASE WHEN seasons_active > 0 THEN 100.0 * total_championships / seasons_active ELSE 0.0 END, 2)
    AS titles_per_season_pct,
  CAST((total_championships * 100) + (gp_wins * 10) + (gp_podiums * 3) AS INT)
    AS greatness_score,
  ROUND(
    (CASE WHEN gp_starts > 0 THEN 100.0 * gp_wins / gp_starts ELSE 0.0 END) * 1.5
    + (CASE WHEN gp_starts > 0 THEN 100.0 * gp_podiums / gp_starts ELSE 0.0 END) * 0.5
    + (CASE WHEN seasons_active > 0 THEN 100.0 * total_championships / seasons_active ELSE 0.0 END) * 1.2
    + avg_season_points_share_pct,
    2
  ) AS era_adjusted_dominance_index
FROM career;
