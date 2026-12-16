from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database.db import get_db
from app.database.models import RiskAnalysis
from app.services.anomaly_detector import detect_anomalies
from app.services.dataset_store import load_active_dataframe
from app.services.risk_engine import compute_risk_score

router = APIRouter(prefix="/api", tags=["Risk Analysis"])


@router.get("/risk/{state}")
def get_state_risk(
    state: str,
    category: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    ds, df = load_active_dataframe(db)
    anomalies = detect_anomalies(df)
    state_anomalies = [
        a for a in anomalies["anomalies"] if a["state"].lower() == state.lower()
    ]
    state_anom_count = len(state_anomalies)
    state_total_cases = (
        int(df[df["state"].str.lower() == state.lower()]["cases_count"].sum())
        if not df.empty
        else 0
    )

    risk = compute_risk_score(
        df=df,
        state=state,
        category=category,
        anomaly_count=state_anom_count,
    )

    db.add(
        RiskAnalysis(
            dataset_id=ds.id,
            state=risk["state"],
            category=risk["category"],
            risk_score=float(risk["risk_score"]),
            risk_level=risk["risk_level"],
            contributing_factors=risk["contributing_factors"],
            explanation=risk["explanation"],
        )
    )
    db.commit()

    return {
        "dataset_id": ds.id,
        "source_type": ds.source_type,
        "is_synthetic": ds.is_synthetic,
        "total_cases": state_total_cases,
        "anomalies": state_anomalies,
        **risk,
    }


@router.get("/risk-map")
def get_risk_map(
    category: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    ds, df = load_active_dataframe(db)
    if df.empty:
        return {
            "dataset_id": ds.id,
            "source_type": ds.source_type,
            "is_synthetic": ds.is_synthetic,
            "category": category or "All",
            "states": [],
        }

    anomalies = detect_anomalies(df)
    anom_by_state = {
        item["state"].lower(): int(item["anomaly_count"])
        for item in anomalies.get("state_anomalies", [])
    }

    state_rows: list[dict] = []
    for state_name in sorted(df["state"].dropna().unique().tolist()):
        state_df = df[df["state"] == state_name]
        state_total = int(state_df["cases_count"].sum())
        anom_count = anom_by_state.get(state_name.lower(), 0)
        risk = compute_risk_score(
            df=df,
            state=state_name,
            category=category,
            anomaly_count=anom_count,
        )
        state_rows.append(
            {
                "state": state_name,
                "total_cases": state_total,
                "risk_score": risk["risk_score"],
                "risk_level": risk["risk_level"],
                "recent_growth_pct": risk["contributing_factors"].get("recent_growth_pct", 0.0),
                "anomaly_count": anom_count,
                "explanation": risk["explanation"],
            }
        )

    state_rows.sort(key=lambda x: x["risk_score"], reverse=True)
    return {
        "dataset_id": ds.id,
        "source_type": ds.source_type,
        "is_synthetic": ds.is_synthetic,
        "category": category or "All",
        "states": state_rows,
    }
