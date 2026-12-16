from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any
import pandas as pd
from app.config import settings


def parse_crime_heads_df(df: pd.DataFrame) -> list[dict[str, Any]]:
    """
    Parse a Crime_Heads_Wide-shaped DataFrame (Crime_Head, Legal_Category, year columns).
    Blank cells are preserved as None (not reported in that year's table).
    """
    if df.empty or "Crime_Head" not in df.columns:
        return []

    year_cols = sorted(
        [str(c) for c in df.columns if str(c).strip().isdigit() and len(str(c).strip()) == 4]
    )
    items: list[dict[str, Any]] = []
    for _, row in df.iterrows():
        yearly: dict[str, int | None] = {}
        total = 0
        for y in year_cols:
            raw = row.get(y) if y in df.columns else row.get(int(y))
            if pd.isna(raw):
                yearly[y] = None
            else:
                val = int(float(raw))
                yearly[y] = val
                total += val

        latest_year = year_cols[-1] if year_cols else None
        prev_year = year_cols[-2] if len(year_cols) >= 2 else None
        val_prev = yearly.get(prev_year) if prev_year else None
        val_latest = yearly.get(latest_year) if latest_year else None
        yoy_pct: float | None = None
        if val_prev is not None and val_prev > 0 and val_latest is not None:
            yoy_pct = round(((val_latest - val_prev) / val_prev) * 100, 2)

        items.append(
            {
                "category": str(row["Crime_Head"]).strip(),
                "legal_category": str(row.get("Legal_Category", "NCRB")).strip(),
                "total_cases": total,
                "latest_year_cases": val_latest,
                "yoy_growth_pct": yoy_pct,
                "yearly": yearly,
            }
        )

    items.sort(key=lambda x: x["total_cases"], reverse=True)
    return items


def extract_crime_heads_from_excel(file_path: Path) -> list[dict[str, Any]]:
    """Extract Crime_Heads_Wide sheet from an uploaded Excel workbook if present."""
    if not file_path.exists() or file_path.suffix.lower() not in {".xlsx", ".xls"}:
        return []
    try:
        xl = pd.ExcelFile(file_path)
        if "Crime_Heads_Wide" not in xl.sheet_names:
            return []
        df = pd.read_excel(xl, sheet_name="Crime_Heads_Wide")
        return parse_crime_heads_df(df)
    except Exception:
        return []


@lru_cache(maxsize=1)
def load_official_crime_heads() -> list[dict[str, Any]]:
    """
    Load the official national NCRB Crime_Heads_Wide dataset (2020-2024).
    Blank cells are preserved as None (not reported in that year's table).
    """
    path = settings.datasets_dir / "ncrb_crime_heads_2020_2024.csv"
    if not path.exists():
        return []
    return parse_crime_heads_df(pd.read_csv(path))


def get_crime_heads_for_dataset(ds: Any) -> list[dict[str, Any]]:
    """
    Return crime heads embedded in the dataset's quality_summary if available,
    falling back to official NCRB crime heads only for NCRB default datasets.
    """
    qs = getattr(ds, "quality_summary", None) or {}
    if isinstance(qs, dict) and isinstance(qs.get("crime_heads"), list) and qs["crime_heads"]:
        return qs["crime_heads"]

    name = str(getattr(ds, "name", "") or "").lower()
    filename = str(getattr(ds, "filename", "") or "").lower()
    source = str(getattr(ds, "source_type", "") or "").lower()
    if any(tok in name or tok in filename or tok in source for tok in ("ncrb", "cybercrime_dataset")):
        return load_official_crime_heads()
    return []


def get_official_crime_head_names() -> list[str]:
    return [item["category"] for item in load_official_crime_heads()]
