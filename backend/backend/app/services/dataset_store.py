from __future__ import annotations

from pathlib import Path
from threading import Lock
import pandas as pd
from sqlalchemy.orm import Session
from app.config import settings
from app.database.models import CybercrimeRecord, DatasetInfo
from app.services.data_processor import (
    generate_synthetic_sample_dataset,
    process_dataframe,
    read_dataset_file,
)

_DF_CACHE: dict[tuple[int, int], pd.DataFrame] = {}
_DF_LOCK = Lock()


def save_processed_dataset_to_db(
    db: Session,
    df: pd.DataFrame,
    name: str,
    filename: str,
    source_type: str,
    is_synthetic: bool,
    quality_summary: dict,
) -> DatasetInfo:
    # Deactivate previous active datasets
    db.query(DatasetInfo).filter(DatasetInfo.is_active.is_(True)).update({"is_active": False})

    ds = DatasetInfo(
        name=name,
        filename=filename,
        source_type=source_type,
        is_synthetic=is_synthetic,
        row_count=int(len(df)),
        column_count=int(len(df.columns)),
        date_frequency=str(quality_summary.get("date_frequency", "unknown")),
        min_date=quality_summary.get("min_date"),
        max_date=quality_summary.get("max_date"),
        quality_summary=quality_summary,
        is_active=True,
    )
    db.add(ds)
    db.flush()

    records = [
        CybercrimeRecord(
            dataset_id=ds.id,
            state=str(row["state"]),
            category=str(row["category"]),
            incident_date=row["incident_date"] if pd.notna(row["incident_date"]) else None,
            year=int(row["year"]),
            month=int(row["month"]),
            cases_count=int(row["cases_count"]),
            financial_loss=float(row["financial_loss"]),
        )
        for _, row in df.iterrows()
    ]
    db.bulk_save_objects(records)
    db.commit()
    db.refresh(ds)
    with _DF_LOCK:
        _DF_CACHE.clear()
    return ds


def ensure_active_dataset(db: Session) -> DatasetInfo:
    active_ds = db.query(DatasetInfo).filter(DatasetInfo.is_active.is_(True)).first()
    if active_ds is not None:
        return active_ds

    excel_path = settings.datasets_dir / "India_CyberCrime_Forecast_AI_Complete_Dataset_2020_2024.xlsx"
    if excel_path.exists():
        raw_df = read_dataset_file(excel_path)
        processed_df, quality_summary = process_dataframe(raw_df)
        return save_processed_dataset_to_db(
            db=db,
            df=processed_df,
            name="NCRB India Cybercrime Dataset (2020-2024 Excel)",
            filename=excel_path.name,
            source_type="NCRB (2020-2024)",
            is_synthetic=False,
            quality_summary=quality_summary,
        )

    ncrb_test_path = settings.datasets_dir / "ncrb_test.csv"
    if ncrb_test_path.exists():
        raw_df = read_dataset_file(ncrb_test_path)
        processed_df, quality_summary = process_dataframe(raw_df)
        return save_processed_dataset_to_db(
            db=db,
            df=processed_df,
            name="NCRB Cybercrime Dataset",
            filename=ncrb_test_path.name,
            source_type="NCRB",
            is_synthetic=False,
            quality_summary=quality_summary,
        )

    ncrb_india_path = settings.datasets_dir / "ncrb_india_2020_2024.csv"
    if ncrb_india_path.exists():
        raw_df = read_dataset_file(ncrb_india_path)
        processed_df, quality_summary = process_dataframe(raw_df)
        return save_processed_dataset_to_db(
            db=db,
            df=processed_df,
            name="NCRB India Cybercrime Dataset (2020-2024)",
            filename=ncrb_india_path.name,
            source_type="NCRB (2020-2024)",
            is_synthetic=False,
            quality_summary=quality_summary,
        )

    sample_path = settings.datasets_dir / "synthetic_sample_cybercrime.csv"
    if not sample_path.exists():
        generate_synthetic_sample_dataset(sample_path)

    raw_df = read_dataset_file(sample_path)
    processed_df, quality_summary = process_dataframe(raw_df)
    return save_processed_dataset_to_db(
        db=db,
        df=processed_df,
        name="Synthetic Sample Cybercrime Dataset",
        filename=sample_path.name,
        source_type="Synthetic Sample",
        is_synthetic=True,
        quality_summary=quality_summary,
    )


def load_active_dataframe(db: Session) -> tuple[DatasetInfo, pd.DataFrame]:
    ds = ensure_active_dataset(db)
    cache_key = (int(ds.id), int(ds.row_count))
    with _DF_LOCK:
        cached = _DF_CACHE.get(cache_key)
    if cached is not None:
        return ds, cached.copy(deep=False)

    rows = (
        db.query(
            CybercrimeRecord.state,
            CybercrimeRecord.category,
            CybercrimeRecord.incident_date,
            CybercrimeRecord.year,
            CybercrimeRecord.month,
            CybercrimeRecord.cases_count,
            CybercrimeRecord.financial_loss,
        )
        .filter(CybercrimeRecord.dataset_id == ds.id)
        .all()
    )
    df = pd.DataFrame(
        rows,
        columns=[
            "state",
            "category",
            "incident_date",
            "year",
            "month",
            "cases_count",
            "financial_loss",
        ],
    )
    with _DF_LOCK:
        _DF_CACHE.clear()
        _DF_CACHE[cache_key] = df
    return ds, df.copy(deep=False)
