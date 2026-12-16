from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class PredictRequest(BaseModel):
    state: str = Field(..., min_length=1, max_length=128)
    category: str = Field(..., min_length=1, max_length=128)
    forecast_period: str = Field(default="30 days", max_length=64)
    months: int | None = Field(default=None, ge=1, le=36)
    model: str | None = Field(default=None, description="Optional: 'Random Forest' or 'XGBoost'")
    historical_cases: list[float] | None = Field(default=None)


class PredictResponse(BaseModel):
    state: str
    category: str
    forecast_period: str
    horizon_months: int | None = None
    predicted_cases: int
    risk_score: int
    risk_level: str
    model: str
    explanation: str
    metrics: dict[str, Any] | None = None
    forecast_series: list[dict[str, Any]] | None = None
    historical_series: list[dict[str, Any]] | None = None
