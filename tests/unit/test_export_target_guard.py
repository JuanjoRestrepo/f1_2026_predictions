"""Guard against publishing the dashboard bundle into the private cache bucket.

Regression: the R23 export resolved its target with
``F1_S3_BUCKET_NAME`` → ``SUPABASE_S3_BUCKET_NAME``. The public secret was
missing, so 491 artifacts (including the R23 results) landed in the private
FastF1 cache bucket while the job reported SUCCESS and the dashboard kept
serving a stale bundle.
"""

from __future__ import annotations

import pytest

import databricks_entrypoint as entry


def test_missing_public_bucket_is_fatal(monkeypatch: pytest.MonkeyPatch) -> None:
    """The private bucket alone must never be accepted as the target."""
    monkeypatch.delenv("F1_S3_BUCKET_NAME", raising=False)
    monkeypatch.setenv("SUPABASE_S3_BUCKET_NAME", "f1-cache")

    with pytest.raises(RuntimeError, match="F1_S3_BUCKET_NAME"):
        entry._assert_public_publish_target()


def test_same_bucket_is_fatal(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pointing both variables at one bucket is the same silent failure."""
    monkeypatch.setenv("F1_S3_BUCKET_NAME", "f1-cache")
    monkeypatch.setenv("SUPABASE_S3_BUCKET_NAME", "f1-cache")

    with pytest.raises(RuntimeError, match="both point to"):
        entry._assert_public_publish_target()


def test_distinct_public_bucket_is_returned(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A public bucket isolated from the cache passes and is reported."""
    monkeypatch.setenv("F1_S3_BUCKET_NAME", "f1-dashboard")
    monkeypatch.setenv("SUPABASE_S3_BUCKET_NAME", "f1-cache")

    assert entry._assert_public_publish_target() == "f1-dashboard"


def test_no_storage_configured_is_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    """Local runs without storage keep the existing best-effort behaviour."""
    monkeypatch.delenv("F1_S3_BUCKET_NAME", raising=False)
    monkeypatch.delenv("SUPABASE_S3_BUCKET_NAME", raising=False)

    assert entry._assert_public_publish_target() is None


def test_run_export_fails_before_publishing_when_target_is_private(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The export task itself fails instead of publishing to the private bucket."""
    monkeypatch.delenv("F1_S3_BUCKET_NAME", raising=False)
    monkeypatch.setenv("SUPABASE_S3_BUCKET_NAME", "f1-cache")
    monkeypatch.setattr(entry, "_load_s3_secrets_from_databricks", lambda: None)

    with pytest.raises(RuntimeError, match="F1_S3_BUCKET_NAME"):
        entry.run_export(2026)
