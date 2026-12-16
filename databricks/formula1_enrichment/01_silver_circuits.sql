-- Silver: curated circuits snapshot in ``main.f1_history``.
--
-- The bronze ingestion kept the raw Ergast extract, including four duplicate
-- circuit names (two with an empty circuitId) and one circuit without
-- coordinates (madring, the 2026 Madrid layout). We keep one row per physical
-- circuit, prefer a non-empty circuitId, and flag missing coordinates instead of
-- dropping the row so the 2026/2027 calendar can still be mapped.
CREATE OR REPLACE TABLE main.f1_history.silver_circuits
CLUSTER BY (circuit_id) AS
WITH deduped AS (
  SELECT
    *,
    ROW_NUMBER() OVER (
      PARTITION BY lower(trim(circuitName)), lower(trim(locality))
      ORDER BY
        CASE WHEN circuitId IS NULL OR trim(circuitId) = '' THEN 1 ELSE 0 END,
        ingestion_timestamp DESC
    ) AS rn
  FROM formula1.bronze.circuits
)
SELECT
  lower(trim(circuitId)) AS circuit_id,
  initcap(trim(circuitName)) AS circuit_name,
  initcap(trim(locality)) AS locality,
  CASE upper(trim(country))
    WHEN 'USA' THEN 'United States'
    WHEN 'UK' THEN 'United Kingdom'
    WHEN 'UAE' THEN 'United Arab Emirates'
    ELSE initcap(trim(country))
  END AS country,
  lat AS latitude,
  `long` AS longitude,
  lat IS NOT NULL AND `long` IS NOT NULL AS has_coordinates,
  ingestion_timestamp AS source_ingested_at,
  '2025_R24' AS batch_id,
  current_timestamp() AS created_at,
  current_timestamp() AS updated_at
FROM deduped
WHERE rn = 1;
