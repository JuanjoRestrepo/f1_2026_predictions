-- Control Plane: stateful incremental batch ledger for ``main.f1_history``.
--
-- Adapted from the formula1-project-incremental-load control pattern with
-- production hardening:
--   * Single canonical ``status`` column (``pending`` | ``in_progress`` |
--     ``completed`` | ``failed``) preventing silent deadlocks on failed runs.
--   * Strictly sortable zero-padded ``batch_id`` (``YYYY_RNN`` or ``YYYY_FULL``).
--   * Full operational observability: ``rows_processed``, ``job_run_id``,
--     ``attempt_count``, ``error_message``, ``created_at``, ``updated_at``.
--   * Liquid clustered + Delta CDF enabled; ``IF NOT EXISTS`` preserves history.
CREATE TABLE IF NOT EXISTS main.f1_history.pipeline_batch_control (
  pipeline_name STRING NOT NULL,
  batch_id STRING NOT NULL,
  season INT NOT NULL,
  round INT,
  source STRING NOT NULL,
  status STRING NOT NULL,
  rows_processed BIGINT,
  job_run_id STRING,
  attempt_count INT,
  error_message STRING,
  created_at TIMESTAMP,
  updated_at TIMESTAMP
)
USING DELTA
CLUSTER BY (pipeline_name, batch_id)
TBLPROPERTIES ('delta.enableChangeDataFeed' = 'true')
COMMENT 'Stateful incremental batch control plane for main.f1_history enrichment.';
