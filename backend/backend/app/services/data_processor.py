from __future__ import annotations

from pathlib import Path
from threading import Lock
from typing import Any
import re

import numpy as np
import pandas as pd

_AGG_CACHE: dict[tuple[Any, ...], dict[str, Any]] = {}
_AGG_LOCK = Lock()


COLUMN_ALIASES: dict[str, list[str]] = {
    "state": [
        "state", "state_ut", "state/ut", "states/uts",
        "state_ut_name", "region", "location"
    ],
    "category": [
        "category", "crime_category", "crime_type",
        "offence", "crime_head", "type"
    ],
    "date": ["date", "incident_date", "reported_date", "timestamp"],
    "year": ["year", "yr"],
    "month": ["month", "mo"],
    "cases_count": [
        "cases_count", "registered_cases",
        "target_registered_cases", "cases", "count",
        "incidents", "total_cases", "cases_reported"
    ],
    "financial_loss": [
        "financial_loss", "loss", "amount",
        "loss_inr", "damage"
    ],
}


class DatasetValidationError(ValueError):
    """Raised when a dataset fails validation."""


# --------------------------------------------------
# COLUMN NORMALIZATION
# --------------------------------------------------

def normalize_column_name(name: str) -> str:
    return re.sub(
        r"[^a-z0-9]+",
        "_",
        str(name).strip().lower()
    ).strip("_")


def _normalize_columns(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, str]]:

    lower_map = {
        normalize_column_name(col): col
        for col in df.columns
    }

    rename_map = {}
    matched = {}

    for canonical, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            key = normalize_column_name(alias)

            if key in lower_map:
                original = lower_map[key]
                rename_map[original] = canonical
                matched[canonical] = str(original)
                break

    return df.rename(columns=rename_map).copy(), matched


# --------------------------------------------------
# READ DATASET
# --------------------------------------------------

def _maybe_unpivot_wide_years(df: pd.DataFrame) -> pd.DataFrame:
    """
    If a sheet has wide year columns (e.g. State_UT, 2020, 2021, 2022, 2023, 2024)
    without a cases_count column, unpivot it into (state, year, cases_count).
    """
    norm_df, matched = _normalize_columns(df)
    if "state" not in norm_df.columns or "cases_count" in matched:
        return df

    year_cols = [
        col for col in df.columns
        if str(col).strip().isdigit() and 1900 <= int(str(col).strip()) <= 2100
    ]
    if not year_cols:
        return df

    state_col = matched["state"]
    id_vars = [c for c in [state_col] if c in df.columns]
    melted = df.melt(
        id_vars=id_vars,
        value_vars=year_cols,
        var_name="Year",
        value_name="Registered_Cases",
    )
    melted = melted.dropna(subset=["Registered_Cases"])
    return melted


def read_dataset_file(file_path: Path) -> pd.DataFrame:

    if not file_path.exists():
        raise DatasetValidationError(
            f"Dataset file not found: {file_path}"
        )

    suffix = file_path.suffix.lower()

    try:
        if suffix == ".csv":
            return _maybe_unpivot_wide_years(pd.read_csv(file_path))

        if suffix in {".xlsx", ".xls"}:
            xl = pd.ExcelFile(file_path)

            if "ML_Ready_State_Year" in xl.sheet_names:
                return pd.read_excel(xl, sheet_name="ML_Ready_State_Year")

            # Scan sheets to find the first usable state/cases dataset (including wide State x Year tables)
            for sheet in xl.sheet_names:
                candidate = _maybe_unpivot_wide_years(pd.read_excel(xl, sheet_name=sheet))
                if candidate.empty:
                    continue
                norm_candidate, _ = _normalize_columns(candidate)
                has_core = "state" in norm_candidate.columns and "cases_count" in norm_candidate.columns
                has_time = "date" in norm_candidate.columns or "year" in norm_candidate.columns
                if has_core and has_time:
                    return candidate

            if xl.sheet_names:
                return _maybe_unpivot_wide_years(pd.read_excel(xl, sheet_name=xl.sheet_names[0]))

            raise DatasetValidationError("Excel workbook contains no worksheets.")

    except DatasetValidationError:
        raise
    except Exception as exc:
        raise DatasetValidationError(
            f"Unable to read dataset: {exc}"
        ) from exc

    raise DatasetValidationError(
        f"Unsupported format: {suffix}. Use CSV or Excel."
    )


# --------------------------------------------------
# DATE FREQUENCY
# --------------------------------------------------

def detect_date_frequency(df: pd.DataFrame) -> str:

    if "incident_date" in df.columns:
        dates = (
            pd.to_datetime(
                df["incident_date"],
                errors="coerce"
            )
            .dropna()
            .sort_values()
            .unique()
        )

        if len(dates) >= 2:
            diffs = (
                np.diff(dates)
                .astype("timedelta64[D]")
                .astype(int)
            )

            median_diff = float(np.median(diffs))

            if median_diff <= 3:
                return "daily"

            if median_diff <= 45:
                return "monthly"

    if (
        "month" in df.columns
        and df["month"].nunique() > 1
    ):
        return "monthly"

    return "yearly"


# --------------------------------------------------
# PROCESS DATAFRAME
# --------------------------------------------------

def process_dataframe(
    raw_df: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, Any]]:

    if raw_df.empty:
        raise DatasetValidationError(
            "The uploaded dataset is empty."
        )

    df, matched_cols = _normalize_columns(raw_df)

    df = df.dropna(how="all").copy()

    if df.empty:
        raise DatasetValidationError(
            "Dataset contains no usable records."
        )

    missing_required = [
        col for col in ("state", "cases_count")
        if col not in df.columns
    ]

    if missing_required:
        raise DatasetValidationError(
            f"Missing required columns: {', '.join(missing_required)}"
        )

    if "date" not in df.columns and "year" not in df.columns:
        raise DatasetValidationError(
            "Dataset must contain either date or year."
        )

    missing_values = {
        str(col): int(df[col].isna().sum())
        for col in df.columns
    }

    duplicate_rows = int(df.duplicated().sum())

    # STATE
    df["state"] = (
        df["state"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    invalid_states = (
        df["state"].eq("")
        | df["state"].str.lower().isin(["nan", "none", "unknown"])
    )

    if invalid_states.any():
        raise DatasetValidationError(
            f"{int(invalid_states.sum())} records have invalid state names."
        )

    # CATEGORY
    if "category" not in df.columns:
        df["category"] = "All Cybercrimes (NCRB)"

    df["category"] = (
        df["category"]
        .fillna("Uncategorized")
        .astype(str)
        .str.strip()
    )

    # CASES COUNT
    cases = pd.to_numeric(
        df["cases_count"],
        errors="coerce"
    )

    if cases.isna().any():
        raise DatasetValidationError(
            "Cases count contains missing or invalid values."
        )

    if (
        (cases < 0).any()
        or not np.isfinite(cases).all()
        or ((cases % 1) != 0).any()
    ):
        raise DatasetValidationError(
            "Cases count must contain finite, non-negative whole numbers."
        )

    df["cases_count"] = cases.astype("int64")

    # FINANCIAL LOSS
    if "financial_loss" in df.columns:
        loss = pd.to_numeric(
            df["financial_loss"],
            errors="coerce"
        )

        if loss.isna().any():
            raise DatasetValidationError(
                "Financial loss contains missing or invalid values."
            )

        if (loss < 0).any() or not np.isfinite(loss).all():
            raise DatasetValidationError(
                "Financial loss must be finite and non-negative."
            )

        df["financial_loss"] = loss.astype(float)

    else:
        df["financial_loss"] = 0.0

    # DATE / YEAR / MONTH
    if "date" in df.columns:

        parsed_dates = pd.to_datetime(
            df["date"],
            errors="coerce"
        )

        if parsed_dates.isna().any():
            raise DatasetValidationError(
                "Date column contains missing or invalid dates."
            )

        date_years = parsed_dates.dt.year
        date_months = parsed_dates.dt.month

        if "year" in df.columns:
            supplied_years = pd.to_numeric(
                df["year"],
                errors="coerce"
            )

            if (
                supplied_years.isna().any()
                or not (supplied_years == date_years).all()
            ):
                raise DatasetValidationError(
                    "Year values are invalid or conflict with dates."
                )

        df["year"] = date_years.astype(int)
        df["month"] = date_months.astype(int)
        df["incident_date"] = parsed_dates.dt.date

    else:
        years = pd.to_numeric(
            df["year"],
            errors="coerce"
        )

        if (
            years.isna().any()
            or ((years % 1) != 0).any()
            or not years.between(1900, 2100).all()
        ):
            raise DatasetValidationError(
                "Year must contain valid whole numbers between 1900 and 2100."
            )

        df["year"] = years.astype(int)

        if "month" in df.columns:
            months = pd.to_numeric(
                df["month"],
                errors="coerce"
            )

            if (
                months.isna().any()
                or ((months % 1) != 0).any()
                or not months.between(1, 12).all()
            ):
                raise DatasetValidationError(
                    "Month must contain whole numbers between 1 and 12."
                )

            df["month"] = months.astype(int)

        else:
            df["month"] = 1

        df["incident_date"] = pd.to_datetime(
            df["year"].astype(str)
            + "-"
            + df["month"].astype(str).str.zfill(2)
            + "-01",
            errors="coerce"
        ).dt.date

    # FEATURE ENGINEERING
    dates = pd.to_datetime(
        df["incident_date"],
        errors="coerce"
    )

    df["quarter"] = dates.dt.quarter.astype(int)
    df["day_of_week"] = dates.dt.day_of_week.astype(int)

    # QUALITY SUMMARY
    frequency = detect_date_frequency(df)

    valid_dates = dates.dropna()

    min_date = (
        str(valid_dates.min().date())
        if not valid_dates.empty else None
    )

    max_date = (
        str(valid_dates.max().date())
        if not valid_dates.empty else None
    )

    quality_summary = {
        "original_rows": int(len(raw_df)),
        "processed_rows": int(len(df)),
        "duplicate_rows_detected": duplicate_rows,
        "missing_values_by_column": missing_values,
        "matched_columns": matched_cols,
        "date_frequency": frequency,
        "min_date": min_date,
        "max_date": max_date,
    }

    return df, quality_summary


# --------------------------------------------------
# COMPUTE AGGREGATIONS
# --------------------------------------------------

def compute_aggregations(
    df: pd.DataFrame,
) -> dict[str, Any]:

    if df.empty:
        return {
            "total_cases": 0,
            "total_financial_loss": 0.0,
            "by_state": [],
            "by_category": [],
            "by_year": [],
            "by_month": [],
        }

    key = (
        len(df),
        int(pd.to_numeric(df["cases_count"], errors="coerce").fillna(0).sum()),
        round(float(pd.to_numeric(df["financial_loss"], errors="coerce").fillna(0).sum()), 2),
        str(df["state"].iloc[0]),
        str(df["state"].iloc[-1]),
    )
    with _AGG_LOCK:
        cached = _AGG_CACHE.get(key)
    if cached is not None:
        return cached

    by_state = (
        df.groupby("state", as_index=False)
        .agg(
            total_cases=("cases_count", "sum"),
            total_loss=("financial_loss", "sum")
        )
        .sort_values("total_cases", ascending=False)
        .to_dict(orient="records")
    )

    by_category = (
        df.groupby("category", as_index=False)
        .agg(
            total_cases=("cases_count", "sum"),
            total_loss=("financial_loss", "sum")
        )
        .sort_values("total_cases", ascending=False)
        .to_dict(orient="records")
    )

    by_year = (
        df.groupby("year", as_index=False)
        .agg(
            total_cases=("cases_count", "sum"),
            total_loss=("financial_loss", "sum")
        )
        .sort_values("year")
        .to_dict(orient="records")
    )

    by_month = (
        df.groupby(["year", "month"], as_index=False)
        .agg(
            total_cases=("cases_count", "sum"),
            total_loss=("financial_loss", "sum")
        )
        .sort_values(["year", "month"])
        .to_dict(orient="records")
    )

    result = {
        "total_cases": int(df["cases_count"].sum()),
        "total_financial_loss": float(
            round(df["financial_loss"].sum(), 2)
        ),
        "by_state": by_state,
        "by_category": by_category,
        "by_year": by_year,
        "by_month": by_month,
    }
    with _AGG_LOCK:
        if len(_AGG_CACHE) >= 8:
            _AGG_CACHE.clear()
        _AGG_CACHE[key] = result
    return result


# --------------------------------------------------
# SYNTHETIC SAMPLE DATASET
# --------------------------------------------------

def generate_synthetic_sample_dataset(
    output_path: Path,
) -> Path:

    rng = np.random.default_rng(42)

    states = [
        "Karnataka",
        "Maharashtra",
        "Telangana",
        "Uttar Pradesh",
        "Delhi",
        "Tamil Nadu",
    ]

    categories = [
        "Online Financial Fraud",
        "UPI Fraud",
        "Phishing",
        "Identity Theft",
        "Ransomware",
        "Social Media Fraud",
        "Investment Scams",
        "Job-Related Fraud",
    ]

    dates = pd.date_range(
        "2023-01-01",
        "2024-12-01",
        freq="MS"
    )

    rows: list[dict[str, Any]] = []

    for state_idx, state in enumerate(states):

        state_base = 40 + (len(states) - state_idx) * 12

        for category in categories:

            cat_weight = (
                1.4
                if category in {
                    "Online Financial Fraud",
                    "UPI Fraud",
                    "Phishing",
                }
                else 0.7
            )

            for step, dt in enumerate(dates):

                trend = 1.0 + 0.025 * step

                seasonal = (
                    1.0
                    + 0.12 * np.sin(
                        2 * np.pi * dt.month / 12.0
                    )
                )

                noise = rng.normal(1.0, 0.12)

                cases = max(
                    1,
                    int(
                        round(
                            state_base
                            * cat_weight
                            * trend
                            * seasonal
                            * noise
                        )
                    )
                )

                if (
                    state == "Karnataka"
                    and category == "UPI Fraud"
                    and step == len(dates) - 1
                ):
                    cases = int(cases * 2.4)

                loss = round(
                    cases * float(rng.uniform(12000, 55000)),
                    2
                )

                rows.append({
                    "date": dt.strftime("%Y-%m-%d"),
                    "state": state,
                    "category": category,
                    "cases_count": cases,
                    "financial_loss": loss,
                    "data_source": "Synthetic Sample",
                })

    df = pd.DataFrame(rows)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    df.to_csv(
        output_path,
        index=False
    )

    return output_path