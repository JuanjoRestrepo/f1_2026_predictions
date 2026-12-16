-- Silver: curated constructors snapshot in ``main.f1_history``.
--
-- Bronze constructor names and nationalities are lowercase. The curated table
-- title-cases both and keeps one row per constructorId so wins and reliability
-- can be grouped without fan-out.
CREATE OR REPLACE TABLE main.f1_history.silver_constructors
CLUSTER BY (constructor_id) AS
WITH deduped AS (
  SELECT
    *,
    ROW_NUMBER() OVER (
      PARTITION BY lower(trim(constructorId))
      ORDER BY ingestion_timestamp DESC
    ) AS rn
  FROM formula1.bronze.constructors
)
SELECT
  lower(trim(constructorId)) AS constructor_id,
  initcap(trim(name)) AS constructor_name,
  initcap(trim(nationality)) AS nationality,
  ingestion_timestamp AS source_ingested_at,
  '2025_R24' AS batch_id,
  current_timestamp() AS created_at,
  current_timestamp() AS updated_at
FROM deduped
WHERE rn = 1;
