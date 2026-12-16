from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session
from app.database.db import get_db
from app.database.models import ForecastHistory
from app.services.data_processor import compute_aggregations
from app.services.dataset_store import load_active_dataframe
from app.services.intelligence import generate_threat_intelligence
from app.utils.report_generator import generate_csv_bytes, generate_pdf_report

router = APIRouter(prefix="/api/reports", tags=["Reports"])


@router.get("/csv")
def export_csv_report(
    state: str | None = Query(default=None),
    category: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    _, df = load_active_dataframe(db)
    if state:
        df = df[df["state"].str.lower() == state.lower()]
    if category:
        df = df[df["category"].str.lower() == category.lower()]

    csv_bytes = generate_csv_bytes(df)
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=cybercrime_report.csv"},
    )


@router.get("/pdf")
def export_pdf_report(db: Session = Depends(get_db)):
    ds, df = load_active_dataframe(db)
    aggs = compute_aggregations(df)
    intel = generate_threat_intelligence(df)

    forecasts = (
        db.query(ForecastHistory)
        .filter(ForecastHistory.dataset_id == ds.id)
        .order_by(ForecastHistory.created_at.desc())
        .limit(10)
        .all()
    )
    forecast_summary = [
        {
            "state": f.state,
            "category": f.category,
            "forecast_period": f.forecast_period,
            "predicted_cases": int(f.predicted_cases),
            "model_name": f.model_name,
        }
        for f in forecasts
    ]

    pdf_bytes = generate_pdf_report(
        title="CYBERCRIME FORECAST AI - Analytical Report",
        dataset_meta={
            "name": ds.name,
            "source_type": ds.source_type,
            "row_count": ds.row_count,
        },
        aggregations=aggs,
        risk_summary=intel.get("high_risk_states", []),
        forecast_summary=forecast_summary,
    )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=cybercrime_report.pdf"},
    )
