-- Gold: Circuit DNA mapped onto our 23-round 2026 calendar.
--
-- The bronze catalog's own 2026 schedule is stale (24 rounds, different order).
-- Our dashboard calendar is authoritative, so we map each event name to a
-- circuit explicitly instead of joining by round. Exposes ``latitude`` and
-- ``longitude`` for the interactive World Calendar Geo Map plus clean display
-- driver names.
CREATE OR REPLACE TABLE main.f1_history.gold_circuit_dna_2026
CLUSTER BY (round) AS
WITH calendar_2026 (round, event_name, race_date) AS (
  VALUES
    (1, 'Australian Grand Prix', DATE '2026-03-08'),
    (2, 'Chinese Grand Prix', DATE '2026-03-15'),
    (3, 'Japanese Grand Prix', DATE '2026-03-29'),
    (4, 'Miami Grand Prix', DATE '2026-05-03'),
    (5, 'Canadian Grand Prix', DATE '2026-05-24'),
    (6, 'Monaco Grand Prix', DATE '2026-06-07'),
    (7, 'Barcelona Grand Prix', DATE '2026-06-14'),
    (8, 'Austrian Grand Prix', DATE '2026-06-28'),
    (9, 'British Grand Prix', DATE '2026-07-05'),
    (10, 'Belgian Grand Prix', DATE '2026-07-19'),
    (11, 'Hungarian Grand Prix', DATE '2026-07-26'),
    (12, 'Dutch Grand Prix', DATE '2026-08-23'),
    (13, 'Italian Grand Prix', DATE '2026-09-06'),
    (14, 'Spanish Grand Prix', DATE '2026-09-13'),
    (15, 'Azerbaijan Grand Prix', DATE '2026-09-26'),
    (16, 'Bahrain Grand Prix', DATE '2026-10-04'),
    (17, 'Singapore Grand Prix', DATE '2026-10-11'),
    (18, 'United States Grand Prix', DATE '2026-10-25'),
    (19, 'Mexico City Grand Prix', DATE '2026-11-01'),
    (20, 'São Paulo Grand Prix', DATE '2026-11-08'),
    (21, 'Las Vegas Grand Prix', DATE '2026-11-21'),
    (22, 'Qatar Grand Prix', DATE '2026-11-29'),
    (23, 'Abu Dhabi Grand Prix', DATE '2026-12-06')
),
event_circuit (event_name, circuit_id) AS (
  VALUES
    ('Australian Grand Prix', 'albert_park'),
    ('Chinese Grand Prix', 'shanghai'),
    ('Japanese Grand Prix', 'suzuka'),
    ('Miami Grand Prix', 'miami'),
    ('Canadian Grand Prix', 'villeneuve'),
    ('Monaco Grand Prix', 'monaco'),
    ('Barcelona Grand Prix', 'catalunya'),
    ('Austrian Grand Prix', 'red_bull_ring'),
    ('British Grand Prix', 'silverstone'),
    ('Belgian Grand Prix', 'spa'),
    ('Hungarian Grand Prix', 'hungaroring'),
    ('Dutch Grand Prix', 'zandvoort'),
    ('Italian Grand Prix', 'monza'),
    ('Spanish Grand Prix', 'catalunya'),
    ('Azerbaijan Grand Prix', 'baku'),
    ('Bahrain Grand Prix', 'bahrain'),
    ('Singapore Grand Prix', 'marina_bay'),
    ('United States Grand Prix', 'americas'),
    ('Mexico City Grand Prix', 'rodriguez'),
    ('São Paulo Grand Prix', 'interlagos'),
    ('Las Vegas Grand Prix', 'vegas'),
    ('Qatar Grand Prix', 'losail'),
    ('Abu Dhabi Grand Prix', 'yas_marina')
)
SELECT
  cal.round,
  cal.event_name,
  cal.race_date,
  ec.circuit_id,
  d.circuit_name,
  d.country,
  d.locality,
  d.latitude,
  d.longitude,
  d.has_coordinates,
  a.races_held AS all_time_races_held,
  d.races_held AS modern_races_held,
  d.seasons_hosted AS modern_seasons_hosted,
  d.first_season AS modern_first_season,
  d.last_season AS modern_last_season,
  d.distinct_winners AS modern_distinct_winners,
  d.distinct_poles AS modern_distinct_poles,
  d.avg_winner_grid AS modern_avg_winner_grid,
  d.pole_win_rate AS modern_pole_win_rate,
  d.dnf_rate AS modern_dnf_rate,
  d.avg_finish_position AS modern_avg_finish_position,
  d.avg_positions_gained AS modern_avg_positions_gained,
  d.top_winner_driver_id AS modern_top_winner_driver_id,
  d.top_winner_driver_name AS modern_top_winner_driver_name,
  d.top_winner_driver_wins AS modern_top_winner_driver_wins,
  d.top_winner_constructor_id AS modern_top_winner_constructor_id,
  d.top_winner_constructor_wins AS modern_top_winner_constructor_wins,
  d.last_winner_driver_id AS modern_last_winner_driver_id,
  d.last_winner_driver_name AS modern_last_winner_driver_name,
  d.last_winner_constructor_id AS modern_last_winner_constructor_id,
  d.dna_signature AS modern_dna_signature,
  d.circuit_id IS NOT NULL AS has_history
FROM calendar_2026 AS cal
LEFT JOIN event_circuit AS ec
  ON ec.event_name = cal.event_name
LEFT JOIN main.f1_history.gold_circuit_dna AS d
  ON d.circuit_id = ec.circuit_id AND d.era = 'modern'
LEFT JOIN main.f1_history.gold_circuit_dna AS a
  ON a.circuit_id = ec.circuit_id AND a.era = 'all_time'
ORDER BY cal.round;
