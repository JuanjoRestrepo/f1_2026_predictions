-- Gold Analytics Mart: FIA-accurate Formula 1 World Constructors' Championship
-- (WCC) standings per season (1950–2026+; official WCC titles gated to
-- ``season >= 1958`` when the Constructors' Championship was introduced).
CREATE OR REPLACE TABLE main.f1_history.gold_constructor_standings
CLUSTER BY (season, constructor_id)
TBLPROPERTIES ('delta.enableChangeDataFeed' = 'true') AS
WITH agg AS (
  SELECT
    f.season,
    f.constructor_id,
    COALESCE(c.constructor_name, initcap(replace(f.constructor_id, '_', ' ')))
      AS constructor_name,
    COALESCE(c.nationality, 'Unknown') AS nationality,
    COALESCE(c.region, 'Other') AS constructor_region,
    COUNT_IF(f.session_type = 'RACE') AS gp_entries,
    COUNT_IF(f.session_type = 'RACE' AND f.is_win) AS gp_wins,
    COUNT_IF(f.session_type = 'RACE' AND f.is_podium) AS gp_podiums,
    COUNT_IF(f.session_type = 'RACE' AND f.is_pole) AS gp_poles,
    ROUND(
      SUM(CASE WHEN f.session_type = 'SPRINT' THEN COALESCE(f.points, 0.0) ELSE 0.0 END),
      2
    ) AS sprint_points,
    ROUND(SUM(COALESCE(f.points, 0.0)), 2) AS total_points,
    ROUND(
      CASE
        WHEN COUNT_IF(f.session_type = 'RACE') > 0
          THEN 100.0 * COUNT_IF(f.session_type = 'RACE' AND f.is_classified)
            / COUNT_IF(f.session_type = 'RACE')
        ELSE 0.0
      END,
      2
    ) AS reliability_finish_rate_pct
  FROM main.f1_history.gold_fact_session_results AS f
  LEFT JOIN main.f1_history.gold_dim_constructors AS c
    ON f.constructor_id = c.constructor_id
  WHERE f.constructor_id IS NOT NULL
    AND trim(f.constructor_id) <> ''
  GROUP BY
    f.season,
    f.constructor_id,
    COALESCE(c.constructor_name, initcap(replace(f.constructor_id, '_', ' '))),
    COALESCE(c.nationality, 'Unknown'),
    COALESCE(c.region, 'Other')
),
ranked AS (
  SELECT
    season,
    CAST(
      RANK() OVER (
        PARTITION BY season
        ORDER BY total_points DESC, gp_wins DESC, gp_podiums DESC, gp_entries DESC
      ) AS INT
    ) AS standing,
    constructor_id,
    constructor_name,
    nationality,
    constructor_region,
    gp_entries,
    gp_wins,
    gp_podiums,
    gp_poles,
    sprint_points,
    total_points,
    reliability_finish_rate_pct,
    ROUND(
      CASE
        WHEN SUM(total_points) OVER (PARTITION BY season) > 0
          THEN 100.0 * total_points / SUM(total_points) OVER (PARTITION BY season)
        ELSE 0.0
      END,
      2
    ) AS points_share_pct,
    ROUND(
      MAX(total_points) OVER (PARTITION BY season) - total_points,
      2
    ) AS gap_to_champion
  FROM agg
)
SELECT
  season,
  standing,
  constructor_id,
  constructor_name,
  nationality,
  constructor_region,
  gp_entries,
  gp_wins,
  gp_podiums,
  gp_poles,
  sprint_points,
  total_points,
  reliability_finish_rate_pct,
  points_share_pct,
  gap_to_champion,
  standing = 1 AND season >= 1958 AS is_champion
FROM ranked;
