"""FastAPI entry point for the F1 2026 Pace Predictor."""

import hmac
import os
import uuid
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any, Final

import pandas as pd
from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

from f1_predictions.api.history_router import router as history_router
from f1_predictions.models.base import BasePaceRegressor
from f1_predictions.utils.config import get_settings
from f1_predictions.utils.logging_setup import get_logger

logger = get_logger(__name__)

# Batch and feature bounds prevent unrestricted resource consumption (OWASP API4:2023).
MAX_PREDICTION_BATCH_SIZE: Final[int] = 256
MAX_FEATURES_PER_ROW: Final[int] = 128

ScalarFeatureValue = float | int | str | bool | None

# Global model instance
model: BasePaceRegressor | None = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Load the ML model on startup and clean up on shutdown."""
    global model
    settings = get_settings()
    model_path = settings.data_outputs_dir / "models" / "xgb_pace_model.joblib"

    try:
        # Load the base class using classmethod
        from f1_predictions.models.xgboost_pipeline import (
            F1PaceRegressor,
        )

        model = F1PaceRegressor.load_from_path(model_path)
        logger.info("Successfully loaded XGBoost model for API serving.")
    except Exception as e:
        logger.exception("Failed to load model from %s", model_path)
        # Crash the container if model is missing (MLOps standard)
        raise RuntimeError(f"CRITICAL: ML Model not found at {model_path}") from e

    yield
    # Cleanup on shutdown (if any)
    logger.info("Shutting down API. Cleaning up resources.")


app = FastAPI(
    title="F1 2026 Pace Predictor API",
    description=(
        "REST API for predicting F1 lap times and serving curated "
        "Databricks Gold historical intelligence."
    ),
    version="1.1.0",
    lifespan=lifespan,
)

_allowed_origins = [
    origin.strip()
    for origin in os.environ.get("F1_API_ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-API-Key"],
)


@app.middleware("http")
async def add_security_headers(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Attach defensive HTTP security headers to every API response."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Cache-Control"] = "no-store"
    return response


app.include_router(history_router)


def _verify_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> None:
    """Enforce constant-time X-API-Key authentication when F1_API_KEY is configured."""
    expected = os.environ.get("F1_API_KEY", "").strip()
    if not expected:
        return
    if not x_api_key or not hmac.compare_digest(x_api_key, expected):
        raise HTTPException(status_code=401, detail="Unauthorized")


class PredictionRequest(BaseModel):
    """Payload containing lap features.

    Accepts bounded flat scalar feature maps to accommodate one-hot encoded
    and engineered columns present in the Gold layer without allowing DoS batches.
    """

    features: list[dict[str, ScalarFeatureValue]] = Field(
        ...,
        min_length=1,
        max_length=MAX_PREDICTION_BATCH_SIZE,
        description="List of feature dictionaries. Each dictionary represents one lap.",
        json_schema_extra={
            "example": [
                {
                    "Compound_SOFT": 1.0,
                    "Compound_MEDIUM": 0.0,
                    "Compound_HARD": 0.0,
                    "TrackTemp": 45.2,
                    "TyreLife": 12,
                    "Track_Evolution_Factor": -0.5,
                    "Brake_Wear_Proxy": 0.02,
                }
            ]
        },
    )

    @field_validator("features")
    @classmethod
    def _validate_feature_width(
        cls, rows: list[dict[str, ScalarFeatureValue]]
    ) -> list[dict[str, ScalarFeatureValue]]:
        """Reject oversized feature dictionaries on individual rows."""
        for idx, row in enumerate(rows):
            if len(row) > MAX_FEATURES_PER_ROW:
                msg = (
                    f"Row {idx} exceeds maximum allowed feature count "
                    f"({MAX_FEATURES_PER_ROW})"
                )
                raise ValueError(msg)
        return rows


class PredictionResponse(BaseModel):
    """Response containing the list of predicted lap times."""

    predictions: list[float]
    model_features_expected: int


@app.get("/health")
async def health_check() -> dict[str, Any]:
    """Check API and Model health."""
    if model is None:
        raise HTTPException(status_code=503, detail="Model is not loaded")
    return {
        "status": "ok",
        "model_loaded": True,
        "features_count": str(len(model.features)),
    }


@app.post("/predict", response_model=PredictionResponse)
async def predict(
    payload: PredictionRequest,
    _: None = Depends(_verify_api_key),
) -> PredictionResponse:
    """Predict lap times for a batch of feature sets."""
    if model is None:
        raise HTTPException(status_code=503, detail="Model is not loaded")

    try:
        # Convert incoming JSON dicts to a pandas DataFrame
        df = pd.DataFrame(payload.features)

        # Predict using the loaded model wrapper
        # The wrapper's predict() method handles feature reindexing and missing columns
        predictions = model.predict(df)

        return PredictionResponse(
            predictions=predictions.tolist(),
            model_features_expected=len(model.features),
        )
    except Exception:
        correlation_id = uuid.uuid4().hex[:12]
        logger.exception("Prediction failed [correlation_id=%s]", correlation_id)
        raise HTTPException(
            status_code=400,
            detail=f"Prediction failed (ref: {correlation_id})",
        ) from None
