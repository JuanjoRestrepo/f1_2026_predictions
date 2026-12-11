-- Schema isolation for f1_2026_predictions historical Lakehouse.
--
-- Reading read-only from ``formula1.bronze.*`` and materializing all Silver and
-- Gold tables inside ``main.f1_history`` guarantees zero schema collision with
-- the standalone Databricks course workspace (``formula1.silver.*``).
CREATE SCHEMA IF NOT EXISTS main.f1_history
COMMENT 'Curated F1 historical Medallion Lakehouse owned by f1_2026_predictions (Silver + Gold Star Schema + Circuit DNA).';
