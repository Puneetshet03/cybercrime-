from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database.db import get_db
from app.services.dataset_store import load_active_dataframe
from app.services.recommendation_engine import get_recommendations

router = APIRouter(prefix="/api", tags=["Prevention Recommendations"])


@router.get("/recommendations")
def recommendations(
    state: str | None = Query(default=None),
    category: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    ds, df = load_active_dataframe(db)
    recs = get_recommendations(df=df, state=state, category=category)
    return {
        "dataset_id": ds.id,
        "source_type": ds.source_type,
        "is_synthetic": ds.is_synthetic,
        **recs,
    }
