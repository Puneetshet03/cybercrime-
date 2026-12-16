from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.config import settings
from app.database.db import get_db
from app.database.models import ForecastHistory, ModelEvaluation
from app.schemas.request_models import PredictRequest, PredictResponse
from app.services.anomaly_detector import detect_anomalies
from app.services.dataset_store import load_active_dataframe
from app.services.forecasting import get_or_train_models, run_forecast_pipeline
from app.services.risk_engine import compute_risk_score

router = APIRouter(prefix="/api", tags=["Forecasting & Prediction"])


@router.post("/model/train")
def train_models_endpoint(
    force: bool = Query(default=True),
    db: Session = Depends(get_db),
):
    ds, df = load_active_dataframe(db)
    try:
        summary = get_or_train_models(
            df=df,
            models_dir=settings.trained_models_dir,
            dataset_id=ds.id,
            force_retrain=force,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "message": "Models trained and evaluated successfully.",
        "dataset_id": ds.id,
        "source_type": ds.source_type,
        "is_synthetic": ds.is_synthetic,
        **summary,
    }


def _compute_risk_and_explanation(
    df,
    state: str,
    category: str,
    forecast_period: str,
    forecast_res: dict,
) -> tuple[dict, str]:
    anomalies = detect_anomalies(df)
    state_anom_count = sum(
        1 for a in anomalies["anomalies"] if a["state"].lower() == state.lower()
    )

    risk_res = compute_risk_score(
        df=df,
        state=state,
        category=category,
        predicted_cases=forecast_res["predicted_cases"],
        anomaly_count=state_anom_count,
    )

    note_suffix = f" Note: {forecast_res['frequency_note']}" if forecast_res.get("frequency_note") else ""
    explanation = (
        f"Forecasted {forecast_res['predicted_cases']} cases for {category} in {state} "
        f"over {forecast_period} using {forecast_res['model']} "
        f"(MAE={forecast_res['metrics']['mae']}, RMSE={forecast_res['metrics']['rmse']}). "
        f"{risk_res['explanation']}{note_suffix}"
    )
    return risk_res, explanation


@router.get("/forecast")
def get_forecast(
    state: str = Query(default="Karnataka"),
    category: str = Query(default="Online Financial Fraud"),
    forecast_period: str = Query(default="30 days"),
    months: int | None = Query(default=None, ge=1, le=36),
    model: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    ds, df = load_active_dataframe(db)
    effective_period = f"{months} months" if months is not None and forecast_period == "30 days" else forecast_period
    try:
        result = run_forecast_pipeline(
            df=df,
            models_dir=settings.trained_models_dir,
            dataset_id=ds.id,
            state=state,
            category=category,
            forecast_period=effective_period,
            data_frequency=ds.date_frequency,
            preferred_model=model,
            months=months,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    risk_res, explanation = _compute_risk_and_explanation(
        df=df,
        state=state,
        category=category,
        forecast_period=effective_period,
        forecast_res=result,
    )

    return {
        "dataset_id": ds.id,
        "source_type": ds.source_type,
        "is_synthetic": ds.is_synthetic,
        "risk_score": risk_res["risk_score"],
        "risk_level": risk_res["risk_level"],
        "explanation": explanation,
        **result,
    }


@router.post("/predict", response_model=PredictResponse)
def predict_cybercrime(
    payload: PredictRequest,
    db: Session = Depends(get_db),
):
    ds, df = load_active_dataframe(db)
    effective_period = (
        f"{payload.months} months"
        if payload.months is not None and payload.forecast_period == "30 days"
        else payload.forecast_period
    )
    try:
        forecast_res = run_forecast_pipeline(
            df=df,
            models_dir=settings.trained_models_dir,
            dataset_id=ds.id,
            state=payload.state,
            category=payload.category,
            forecast_period=effective_period,
            data_frequency=ds.date_frequency,
            preferred_model=payload.model,
            months=payload.months,
            historical_override=payload.historical_cases,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if "simulated_risk" in forecast_res:
        sim = forecast_res["simulated_risk"]
        risk_res = {"risk_score": sim["risk_score"], "risk_level": sim["risk_level"]}
        explanation = sim["explanation"]
    else:
        risk_res, explanation = _compute_risk_and_explanation(
            df=df,
            state=payload.state,
            category=payload.category,
            forecast_period=effective_period,
            forecast_res=forecast_res,
        )

    # Persist forecast history & model evaluation
    db.add(
        ForecastHistory(
            dataset_id=ds.id,
            state=payload.state,
            category=payload.category,
            forecast_period=effective_period,
            model_name=forecast_res["model"],
            predicted_cases=float(forecast_res["predicted_cases"]),
            forecast_details={"series": forecast_res["forecast_series"]},
        )
    )
    db.add(
        ModelEvaluation(
            dataset_id=ds.id,
            model_name=forecast_res["model"],
            target_scope=f"{payload.state} | {payload.category}",
            mae=forecast_res["metrics"]["mae"],
            rmse=forecast_res["metrics"]["rmse"],
            r2_score=forecast_res["metrics"]["r2_score"],
            validation_method=forecast_res["metrics"]["validation_method"],
            model_path=str(settings.trained_models_dir),
        )
    )
    db.commit()

    return PredictResponse(
        state=payload.state,
        category=payload.category,
        forecast_period=effective_period,
        horizon_months=forecast_res["horizon_months"],
        predicted_cases=forecast_res["predicted_cases"],
        risk_score=risk_res["risk_score"],
        risk_level=risk_res["risk_level"],
        model=forecast_res["model"],
        explanation=explanation,
        metrics=forecast_res["metrics"],
        forecast_series=forecast_res["forecast_series"],
        historical_series=forecast_res["historical_series"],
    )
