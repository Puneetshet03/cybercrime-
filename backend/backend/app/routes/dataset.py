from __future__ import annotations

from pathlib import Path
import re
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session
from app.config import settings
from app.database.db import get_db
from app.database.models import UploadedFile
from app.services.data_processor import (
    DatasetValidationError,
    compute_aggregations,
    process_dataframe,
    read_dataset_file,
)
from app.services.crime_heads import extract_crime_heads_from_excel, get_crime_heads_for_dataset
from app.services.dataset_store import load_active_dataframe, save_processed_dataset_to_db

router = APIRouter(prefix="/api", tags=["Dataset"])

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}


def _safe_filename(filename: str) -> str:
    base = Path(filename).name
    return re.sub(r"[^A-Za-z0-9._-]", "_", base)


@router.post("/dataset/upload")
async def upload_dataset(
    file: UploadFile = File(...),
    source_type: str = Form(default="NCRB"),
    db: Session = Depends(get_db),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided.")

    safe_name = _safe_filename(file.filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: .csv, .xlsx, .xls",
        )

    content = await file.read()
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed size of {settings.max_upload_size_mb} MB.",
        )

    stored_path = settings.datasets_dir / safe_name
    stored_path.write_bytes(content)

    try:
        raw_df = read_dataset_file(stored_path)
        processed_df, quality_summary = process_dataframe(raw_df)
        crime_heads = extract_crime_heads_from_excel(stored_path)
        if crime_heads:
            quality_summary["crime_heads"] = crime_heads
    except DatasetValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse dataset: {exc}") from exc

    is_synthetic = "synthetic" in source_type.lower()
    ds = save_processed_dataset_to_db(
        db=db,
        df=processed_df,
        name=safe_name,
        filename=safe_name,
        source_type=source_type,
        is_synthetic=is_synthetic,
        quality_summary=quality_summary,
    )

    db.add(
        UploadedFile(
            dataset_id=ds.id,
            filename=safe_name,
            stored_path=str(stored_path),
            file_size_bytes=len(content),
            content_type=file.content_type or "application/octet-stream",
        )
    )
    db.commit()

    return {
        "message": "Dataset uploaded, validated, and activated successfully.",
        "dataset_id": ds.id,
        "filename": ds.filename,
        "source_type": ds.source_type,
        "is_synthetic": ds.is_synthetic,
        "row_count": ds.row_count,
        "date_frequency": ds.date_frequency,
        "quality_summary": ds.quality_summary,
    }


@router.get("/dataset/preview")
def preview_dataset(
    limit: int = Query(default=20, ge=1, le=200),
    db: Session = Depends(get_db),
):
    ds, df = load_active_dataframe(db)
    aggs = compute_aggregations(df)
    preview_rows = df.head(limit).copy()
    if "incident_date" in preview_rows.columns:
        preview_rows["incident_date"] = preview_rows["incident_date"].astype(str)

    return {
        "dataset": {
            "id": ds.id,
            "name": ds.name,
            "source_type": ds.source_type,
            "is_synthetic": ds.is_synthetic,
            "row_count": ds.row_count,
            "date_frequency": ds.date_frequency,
            "min_date": ds.min_date,
            "max_date": ds.max_date,
            "quality_summary": ds.quality_summary,
        },
        "statistics": {
            "total_cases": aggs["total_cases"],
            "total_financial_loss": aggs["total_financial_loss"],
            "unique_states": int(df["state"].nunique()) if not df.empty else 0,
            "unique_categories": int(df["category"].nunique()) if not df.empty else 0,
        },
        "preview": preview_rows.to_dict(orient="records"),
    }


@router.get("/categories")
def list_categories(db: Session = Depends(get_db)):
    ds, df = load_active_dataframe(db)
    ds_cats = sorted(df["category"].dropna().unique().tolist()) if not df.empty else []
    crime_heads = get_crime_heads_for_dataset(ds)

    if len(ds_cats) > 1 or (len(ds_cats) == 1 and ds_cats[0] != "All Cybercrimes (NCRB)"):
        details = [
            {
                "category": cat,
                "legal_category": "Dataset",
                "total_cases": int(df[df["category"] == cat]["cases_count"].sum()),
                "latest_year_cases": None,
                "yoy_growth_pct": None,
            }
            for cat in ds_cats
        ]
        return {"categories": ds_cats, "scope": "dataset", "details": details}

    if crime_heads:
        return {
            "categories": [item["category"] for item in crime_heads],
            "scope": "national_ncrb_crime_heads",
            "details": crime_heads,
        }

    details = [
        {
            "category": cat,
            "legal_category": "Dataset",
            "total_cases": int(df[df["category"] == cat]["cases_count"].sum()),
            "latest_year_cases": None,
            "yoy_growth_pct": None,
        }
        for cat in ds_cats
    ]
    return {"categories": ds_cats, "scope": "dataset", "details": details}


@router.get("/states")
def list_states(db: Session = Depends(get_db)):
    _, df = load_active_dataframe(db)
    states = sorted(df["state"].dropna().unique().tolist()) if not df.empty else []
    return {"states": states}
 