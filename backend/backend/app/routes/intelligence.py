from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database.db import get_db
from app.services.dataset_store import load_active_dataframe
from app.services.intelligence import generate_threat_intelligence

router = APIRouter(prefix="/api", tags=["Threat Intelligence"])


@router.get("/intelligence")
def get_intelligence(db: Session = Depends(get_db)):
    ds, df = load_active_dataframe(db)
    intel = generate_threat_intelligence(df)
    return {
        "dataset_id": ds.id,
        "source_type": ds.source_type,
        "is_synthetic": ds.is_synthetic,
        **intel,
    }
