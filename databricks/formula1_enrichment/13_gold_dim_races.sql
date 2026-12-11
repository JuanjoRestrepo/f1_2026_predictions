-- Gold Dimension: conformed races dimension in ``main.f1_history``.
--
-- Fixes the course notebook's ``INNER JOIN`` bug (which dropped races with
-- missing circuits) and preserves ``circuit_id``, ``latitude``, ``longitude``,
-- ``has_coordinates``, and ``circuit_region`` for geo analytics and ML joins.
CREATE OR REPLACE TABLE main.f1_history.gold_dim_races
CLUSTER BY (season, round) AS
WITH country_regions (country, circuit_region) AS (
  VALUES
    ('Australia', 'Oceania'),
    ('Austria', 'Europe'),
    ('Azerbaijan', 'Asia'),
    ('Bahrain', 'Middle East'),
    ('Belgium', 'Europe'),
    ('Brazil', 'South America'),
    ('Canada', 'North America'),
    ('China', 'Asia'),
    ('France', 'Europe'),
    ('Germany', 'Europe'),
    ('Hungary', 'Europe'),
    ('India', 'Asia'),
    ('Italy', 'Europe'),
    ('Japan', 'Asia'),
    ('Korea', 'Asia'),
    ('Malaysia', 'Asia'),
    ('Mexico', 'North America'),
    ('Monaco', 'Europe'),
    ('Morocco', 'Africa'),
    ('Netherlands', 'Europe'),
    ('Portugal', 'Europe'),
    ('Qatar', 'Middle East'),
    ('Russia', 'Europe'),
    ('Saudi Arabia', 'Middle East'),
    ('Singapore', 'Asia'),
    ('South Africa', 'Africa'),
    ('Spain', 'Europe'),
    ('Sweden', 'Europe'),
    ('Switzerland', 'Europe'),
    ('Turkey', 'Europe'),
    ('United Arab Emirates', 'Middle East'),
    ('United Kingdom', 'Europe'),
    ('United States', 'North America')
)
SELECT
  r.season,
  r.round,
  r.race_name,
  r.race_date,
  r.circuit_id,
  c.circuit_name,
  c.locality,
  c.country,
  COALESCE(cr.circuit_region, 'Other') AS circuit_region,
  c.latitude,
  c.longitude,
  COALESCE(c.has_coordinates, FALSE) AS has_coordinates
FROM main.f1_history.silver_races AS r
LEFT JOIN main.f1_history.silver_circuits AS c
  ON r.circuit_id = c.circuit_id
LEFT JOIN country_regions AS cr
  ON c.country = cr.country;
