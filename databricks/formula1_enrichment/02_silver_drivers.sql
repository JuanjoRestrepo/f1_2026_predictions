-- Silver: curated drivers snapshot in ``main.f1_history``.
--
-- Bronze mixes casing (``Cannoc`` vs ``abate``) and keeps the name as a struct.
-- The curated table normalises the id for joins, title-cases the name parts,
-- exposes a clean ``full_name``, and preserves ``date_of_birth`` properly.
CREATE OR REPLACE TABLE main.f1_history.silver_drivers
CLUSTER BY (driver_id) AS
WITH deduped AS (
  SELECT
    *,
    ROW_NUMBER() OVER (
      PARTITION BY lower(trim(driverId))
      ORDER BY ingestion_timestamp DESC
    ) AS rn
  FROM formula1.bronze.drivers
)
SELECT
  lower(trim(driverId)) AS driver_id,
  initcap(trim(name.givenName)) AS given_name,
  initcap(trim(name.familyName)) AS family_name,
  concat_ws(
    ' ',
    initcap(trim(name.givenName)),
    initcap(trim(name.familyName))
  ) AS full_name,
  initcap(trim(nationality)) AS nationality,
  dateOfBirth AS date_of_birth,
  ingestion_timestamp AS source_ingested_at,
  '2025_R24' AS batch_id,
  current_timestamp() AS created_at,
  current_timestamp() AS updated_at
FROM deduped
WHERE rn = 1;
