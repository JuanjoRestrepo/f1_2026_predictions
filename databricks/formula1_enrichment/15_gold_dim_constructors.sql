-- Gold Dimension: conformed constructors dimension with reliability & sprint metrics.
--
-- Materialised in ``main.f1_history`` with Liquid Clustering so the FastAPI
-- reliability endpoint and dashboard exports read pre-aggregated constructor
-- metrics without scanning raw results.
CREATE OR REPLACE TABLE main.f1_history.gold_dim_constructors
CLUSTER BY (constructor_id) AS
WITH race_stats AS (
  SELECT
    constructor_id,
    COUNT(*) AS total_entries,
    COUNT(DISTINCT season) AS seasons_raced,
    MIN(season) AS first_season,
    MAX(season) AS last_season,
    SUM(CASE WHEN is_win THEN 1 ELSE 0 END) AS career_wins,
    SUM(CASE WHEN is_podium THEN 1 ELSE 0 END) AS career_podiums,
    SUM(CASE WHEN is_pole THEN 1 ELSE 0 END) AS career_poles,
    ROUND(SUM(COALESCE(points, 0.0)), 1) AS career_points,
    ROUND(AVG(CASE WHEN is_dnf THEN 1.0 ELSE 0.0 END), 4) AS career_dnf_rate,
    ROUND(
      AVG(CASE WHEN season >= 2014 AND is_dnf THEN 1.0 WHEN season >= 2014 THEN 0.0 END),
      4
    ) AS modern_dnf_rate,
    SUM(CASE WHEN season >= 2014 THEN 1 ELSE 0 END) AS modern_entries
  FROM main.f1_history.silver_results
  GROUP BY constructor_id
),
sprint_stats AS (
  SELECT
    constructor_id,
    COUNT(*) AS sprint_entries,
    SUM(CASE WHEN is_win THEN 1 ELSE 0 END) AS sprint_wins,
    ROUND(SUM(COALESCE(points, 0.0)), 1) AS sprint_points,
    ROUND(AVG(CASE WHEN is_dnf THEN 1.0 ELSE 0.0 END), 4) AS sprint_dnf_rate
  FROM main.f1_history.silver_sprints
  GROUP BY constructor_id
)
SELECT
  c.constructor_id,
  c.constructor_name,
  c.nationality,
  COALESCE(ref.region, 'Other') AS region,
  COALESCE(r.total_entries, 0) AS total_entries,
  COALESCE(r.seasons_raced, 0) AS seasons_raced,
  r.first_season,
  r.last_season,
  COALESCE(r.career_wins, 0) AS career_wins,
  COALESCE(r.career_podiums, 0) AS career_podiums,
  COALESCE(r.career_poles, 0) AS career_poles,
  COALESCE(r.career_points, 0.0) AS career_points,
  COALESCE(r.career_dnf_rate, 0.0) AS career_dnf_rate,
  r.modern_dnf_rate,
  COALESCE(r.modern_entries, 0) AS modern_entries,
  COALESCE(s.sprint_entries, 0) AS sprint_entries,
  COALESCE(s.sprint_wins, 0) AS sprint_wins,
  COALESCE(s.sprint_points, 0.0) AS sprint_points,
  COALESCE(s.sprint_dnf_rate, 0.0) AS sprint_dnf_rate
FROM main.f1_history.silver_constructors AS c
LEFT JOIN main.f1_history.gold_ref_nationality_region AS ref
  ON lower(c.nationality) = lower(ref.nationality)
LEFT JOIN race_stats AS r
  ON c.constructor_id = r.constructor_id
LEFT JOIN sprint_stats AS s
  ON c.constructor_id = s.constructor_id;
