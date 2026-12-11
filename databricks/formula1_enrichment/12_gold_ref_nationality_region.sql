-- Gold Reference: curated nationality → home country & geographic region rollup.
--
-- Adapted from the Formula 1 Star Schema design and extended with explicit
-- ``home_country`` mappings so ``gold_fact_session_results`` can derive both
-- ``is_home_race`` and ``is_home_region`` cleanly for ML features and Gemini.
CREATE OR REPLACE TABLE main.f1_history.gold_ref_nationality_region AS
SELECT
  nationality,
  home_country,
  region
FROM VALUES
  ('Rhodesian', 'Zimbabwe', 'Africa'),
  ('South African', 'South Africa', 'Africa'),
  ('Chinese', 'China', 'Asia'),
  ('Hong Kong', 'China', 'Asia'),
  ('Indian', 'India', 'Asia'),
  ('Indonesian', 'Indonesia', 'Asia'),
  ('Japanese', 'Japan', 'Asia'),
  ('Malaysian', 'Malaysia', 'Asia'),
  ('Thai', 'Thailand', 'Asia'),
  ('American-italian', 'Italy', 'Europe'),
  ('Argentine-italian', 'Italy', 'Europe'),
  ('Austrian', 'Austria', 'Europe'),
  ('Belgian', 'Belgium', 'Europe'),
  ('British', 'United Kingdom', 'Europe'),
  ('Czech', 'Czech Republic', 'Europe'),
  ('Danish', 'Denmark', 'Europe'),
  ('Dutch', 'Netherlands', 'Europe'),
  ('East German', 'Germany', 'Europe'),
  ('Finnish', 'Finland', 'Europe'),
  ('French', 'France', 'Europe'),
  ('German', 'Germany', 'Europe'),
  ('Hungarian', 'Hungary', 'Europe'),
  ('Irish', 'Ireland', 'Europe'),
  ('Italian', 'Italy', 'Europe'),
  ('Liechtensteiner', 'Liechtenstein', 'Europe'),
  ('Monegasque', 'Monaco', 'Europe'),
  ('Polish', 'Poland', 'Europe'),
  ('Portuguese', 'Portugal', 'Europe'),
  ('Russian', 'Russia', 'Europe'),
  ('Spanish', 'Spain', 'Europe'),
  ('Swedish', 'Sweden', 'Europe'),
  ('Swiss', 'Switzerland', 'Europe'),
  ('American', 'United States', 'North America'),
  ('Canadian', 'Canada', 'North America'),
  ('Mexican', 'Mexico', 'North America'),
  ('Australian', 'Australia', 'Oceania'),
  ('New Zealand', 'New Zealand', 'Oceania'),
  ('New Zealander', 'New Zealand', 'Oceania'),
  ('Argentine', 'Argentina', 'South America'),
  ('Brazilian', 'Brazil', 'South America'),
  ('Chilean', 'Chile', 'South America'),
  ('Colombian', 'Colombia', 'South America'),
  ('Uruguayan', 'Uruguay', 'South America'),
  ('Venezuelan', 'Venezuela', 'South America')
AS t(nationality, home_country, region);
