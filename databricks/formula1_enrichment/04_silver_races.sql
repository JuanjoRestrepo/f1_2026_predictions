-- Silver: curated races snapshot.
--
-- Bronze contains five exact duplicate (season, round) rows. ``SELECT DISTINCT``
-- over the business columns removes them without depending on ingestion time.
CREATE OR REPLACE TABLE formula1.silver.races AS
SELECT DISTINCT
  season,
  round,
  initcap(trim(raceName)) AS race_name,
  date AS race_date,
  lower(trim(circuitId)) AS circuit_id
FROM formula1.bronze.races;
