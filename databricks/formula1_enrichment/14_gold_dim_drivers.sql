-- Gold Dimension: conformed drivers dimension in ``main.f1_history``.
--
-- Combines cleaned driver attributes (including proper ``date_of_birth``),
-- geographic rollup from ``gold_ref_nationality_region``, and career totals
-- gated strictly on ``is_classified``.
CREATE OR REPLACE TABLE main.f1_history.gold_dim_drivers
CLUSTER BY (driver_id) AS
WITH career AS (
  SELECT
    driver_id,
    COUNT(*) AS career_starts,
    MIN(season) AS first_season,
    MAX(season) AS last_season,
    SUM(CASE WHEN is_win THEN 1 ELSE 0 END) AS career_wins,
    SUM(CASE WHEN is_podium THEN 1 ELSE 0 END) AS career_podiums,
    SUM(CASE WHEN is_pole THEN 1 ELSE 0 END) AS career_poles,
    ROUND(SUM(COALESCE(points, 0.0)), 1) AS career_points,
    ROUND(AVG(CASE WHEN is_dnf THEN 1.0 ELSE 0.0 END), 4) AS career_dnf_rate
  FROM main.f1_history.silver_results
  GROUP BY driver_id
)
SELECT
  d.driver_id,
  d.given_name,
  d.family_name,
  d.full_name,
  d.date_of_birth,
  d.nationality,
  ref.home_country,
  COALESCE(ref.region, 'Other') AS region,
  COALESCE(c.career_starts, 0) AS career_starts,
  c.first_season,
  c.last_season,
  COALESCE(c.career_wins, 0) AS career_wins,
  COALESCE(c.career_podiums, 0) AS career_podiums,
  COALESCE(c.career_poles, 0) AS career_poles,
  COALESCE(c.career_points, 0.0) AS career_points,
  COALESCE(c.career_dnf_rate, 0.0) AS career_dnf_rate
FROM main.f1_history.silver_drivers AS d
LEFT JOIN main.f1_history.gold_ref_nationality_region AS ref
  ON lower(d.nationality) = lower(ref.nationality)
LEFT JOIN career AS c
  ON d.driver_id = c.driver_id;
