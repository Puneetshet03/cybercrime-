from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database.db import get_db
from app.services.anomaly_detector import detect_anomalies
from app.services.crime_heads import get_crime_heads_for_dataset
from app.services.data_processor import compute_aggregations
from app.services.dataset_store import load_active_dataframe
from app.services.intelligence import generate_threat_intelligence

router = APIRouter(prefix="/api", tags=["Dashboard"])


@router.get("/dashboard")
def get_dashboard(db: Session = Depends(get_db)):
    ds, df = load_active_dataframe(db)
    aggs = compute_aggregations(df)
    anomalies = detect_anomalies(df)
    intel = generate_threat_intelligence(df)

    # Compute period-over-period growth & baseline projection from active dataset
    periods = aggs["by_month"] if len(aggs["by_month"]) > len(aggs["by_year"]) else aggs["by_year"]
    growth_percent = 0.0
    forecasted_cases = int(aggs["total_cases"])
    if len(periods) >= 2:
        prev_cases = float(periods[-2]["total_cases"])
        last_cases = float(periods[-1]["total_cases"])
        if prev_cases > 0:
            growth_percent = round(((last_cases - prev_cases) / prev_cases) * 100, 2)
        forecasted_cases = max(0, int(round(last_cases * (1.0 + growth_percent / 100.0))))
    elif len(periods) == 1:
        forecasted_cases = int(periods[0]["total_cases"])

    top_risk = intel["high_risk_states"][0]["risk_level"] if intel["high_risk_states"] else "Low"
    insights = [*intel.get("emerging_trends", []), *intel.get("preventive_insights", [])]

    top_categories = aggs["by_category"][:10]
    dataset_crime_heads = get_crime_heads_for_dataset(ds)
    if (
        len(top_categories) <= 1
        and (not top_categories or top_categories[0].get("category") == "All Cybercrimes (NCRB)")
        and dataset_crime_heads
    ):
        top_categories = [
            {
                "category": item["category"],
                "total_cases": item["total_cases"],
                "total_loss": 0.0,
                "legal_category": item["legal_category"],
            }
            for item in dataset_crime_heads[:8]
        ]

    total_categories_count = (
        len(dataset_crime_heads)
        if len(aggs["by_category"]) <= 1 and dataset_crime_heads
        else (int(df["category"].nunique()) if not df.empty else 0)
    )

    return {
        "dataset_info": {
            "id": ds.id,
            "name": ds.name,
            "source_type": ds.source_type,
            "is_synthetic": ds.is_synthetic,
            "row_count": ds.row_count,
            "date_frequency": ds.date_frequency,
            "min_date": ds.min_date,
            "max_date": ds.max_date,
        },
        "summary": {
            "total_cases": aggs["total_cases"],
            "total_financial_loss": aggs["total_financial_loss"],
            "total_states": int(df["state"].nunique()) if not df.empty else 0,
            "total_categories": total_categories_count,
            "total_anomalies": anomalies["total_anomalies"],
        },
        "growth_percent": growth_percent,
        "forecasted_cases": forecasted_cases,
        "overall_risk": top_risk,
        "insights": insights,
        "top_states": aggs["by_state"][:10],
        "top_categories": top_categories,
        "monthly_trend": aggs["by_month"],
        "yearly_trend": aggs["by_year"],
        "high_risk_states": intel["high_risk_states"][:5],
    }
