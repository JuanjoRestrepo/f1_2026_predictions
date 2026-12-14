"""Security tests for the FastAPI serving application (OWASP API Top 10)."""

from __future__ import annotations

from typing import ClassVar

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from f1_predictions.api import main as api_main


class _StubModel:
    """Minimal in-memory pace regressor stub."""

    features: ClassVar[list[str]] = ["TrackTemp", "TyreLife"]

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        return np.full(len(df), 89.5, dtype=float)


class _FailingModel:
    """Model stub that raises an internal error containing sensitive text."""

    features: ClassVar[list[str]] = ["TrackTemp"]

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        msg = "secret internal path /etc/passwd"
        raise RuntimeError(msg)


@pytest.mark.unit
def test_security_headers_present_on_health(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every FastAPI response includes defensive security headers."""
    monkeypatch.setattr(api_main, "model", _StubModel())
    client = TestClient(api_main.app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.unit
def test_predict_rejects_empty_and_oversized_batches(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Empty batches and batches exceeding MAX_PREDICTION_BATCH_SIZE return 422."""
    monkeypatch.setattr(api_main, "model", _StubModel())
    client = TestClient(api_main.app)

    empty_resp = client.post("/predict", json={"features": []})
    assert empty_resp.status_code == 422

    oversized_rows = [{"TrackTemp": 30.0} for _ in range(257)]
    oversized_resp = client.post("/predict", json={"features": oversized_rows})
    assert oversized_resp.status_code == 422


@pytest.mark.unit
def test_predict_rejects_nested_values_and_wide_rows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Nested payloads and rows with >128 keys are rejected with 422."""
    monkeypatch.setattr(api_main, "model", _StubModel())
    client = TestClient(api_main.app)

    nested_resp = client.post(
        "/predict", json={"features": [{"TrackTemp": {"nested": 1}}]}
    )
    assert nested_resp.status_code == 422

    wide_row = {f"col_{i}": float(i) for i in range(129)}
    wide_resp = client.post("/predict", json={"features": [wide_row]})
    assert wide_resp.status_code == 422


@pytest.mark.unit
def test_predict_masks_internal_error_details(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Internal exceptions return a correlation ID without leaking stack details."""
    monkeypatch.setattr(api_main, "model", _FailingModel())
    client = TestClient(api_main.app)

    response = client.post("/predict", json={"features": [{"TrackTemp": 30.0}]})

    assert response.status_code == 400
    detail = response.json()["detail"]
    assert "ref:" in detail
    assert "secret internal path" not in detail
    assert "/etc/passwd" not in detail


@pytest.mark.unit
def test_predict_enforces_api_key_when_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When F1_API_KEY is set, /predict rejects missing or invalid keys."""
    monkeypatch.setattr(api_main, "model", _StubModel())
    monkeypatch.setenv("F1_API_KEY", "test-secret-key")
    client = TestClient(api_main.app)

    payload = {"features": [{"TrackTemp": 30.0, "TyreLife": 5}]}
    assert client.post("/predict", json=payload).status_code == 401
    assert (
        client.post(
            "/predict", json=payload, headers={"X-API-Key": "wrong-key"}
        ).status_code
        == 401
    )

    ok_resp = client.post(
        "/predict", json=payload, headers={"X-API-Key": "test-secret-key"}
    )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["predictions"] == [89.5]
