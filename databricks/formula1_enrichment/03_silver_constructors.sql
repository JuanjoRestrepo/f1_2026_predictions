-- Silver: curated constructors snapshot.
--
-- Bronze constructor names and nationalities are lowercase. The curated table
-- title-cases both and keeps one row per constructorId so wins and reliability
-- can be grouped without fan-out.
CREATE OR REPLACE TABLE formula1.silver.constructors AS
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
  ingestion_timestamp AS source_ingested_at
FROM deduped
WHERE rn = 1;
