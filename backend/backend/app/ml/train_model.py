from __future__ import annotations

import json
from pathlib import Path
from typing import Any
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from xgboost import XGBRegressor


def prepare_training_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    work = df.copy()
    work["year"] = pd.to_numeric(work["year"], errors="coerce").fillna(2024).astype(int)
    work["month"] = pd.to_numeric(work["month"], errors="coerce").fillna(1).astype(int)
    work["quarter"] = ((work["month"] - 1) // 3 + 1).astype(int)
    if "day_of_week" not in work.columns:
        work["day_of_week"] = 0
    work["time_index"] = (work["year"] - work["year"].min()) * 12 + work["month"]
    work = work.sort_values(["state", "category", "year", "month"]).reset_index(drop=True)

    # Historical lag & rolling features computed strictly within each (state, category)
    grp = work.groupby(["state", "category"])["cases_count"]
    work["lag_1"] = grp.shift(1).fillna(0.0).astype(float)
    work["lag_2"] = grp.shift(2).fillna(0.0).astype(float)
    work["rolling_mean_2"] = (
        work.groupby(["state", "category"])["lag_1"]
        .transform(lambda s: s.rolling(2, min_periods=1).mean())
        .fillna(0.0)
        .astype(float)
    )

    work = work.sort_values(["year", "month", "state", "category"]).reset_index(drop=True)
    return work


def _chronological_period_split(work: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    periods = work[["year", "month"]].drop_duplicates().sort_values(["year", "month"])
    if len(periods) < 2:
        return work, work, "In-sample (single time period available)"

    n_test_periods = max(1, int(round(len(periods) * 0.2)))
    if n_test_periods >= len(periods):
        n_test_periods = 1
    cutoff_idx = len(periods) - n_test_periods
    train_periods = periods.iloc[:cutoff_idx]
    test_periods = periods.iloc[cutoff_idx:]

    train_df = work.merge(train_periods, on=["year", "month"], how="inner")
    test_df = work.merge(test_periods, on=["year", "month"], how="inner")
    method = f"Chronological period split ({len(train_periods)} train periods / {len(test_periods)} test periods)"
    return train_df, test_df, method


def train_forecasting_models(
    df: pd.DataFrame,
    models_dir: Path,
    dataset_id: int | str = "default",
) -> dict[str, Any]:
    """Train Random Forest and XGBoost regressors using chronological period-based validation."""
    work = prepare_training_dataframe(df)
    if len(work) < 10:
        raise ValueError("At least 10 records are required to train forecasting models.")

    feature_cols = [
        "state",
        "category",
        "year",
        "month",
        "quarter",
        "day_of_week",
        "time_index",
        "lag_1",
        "lag_2",
        "rolling_mean_2",
    ]
    train_df, test_df, validation_method = _chronological_period_split(work)
    X_train, y_train = train_df[feature_cols], train_df["cases_count"].astype(float)
    X_test, y_test = test_df[feature_cols], test_df["cases_count"].astype(float)

    preprocessor = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), ["state", "category"]),
            (
                "num",
                "passthrough",
                ["year", "month", "quarter", "day_of_week", "time_index", "lag_1", "lag_2", "rolling_mean_2"],
            ),
        ]
    )

    models = {
        "Random Forest": RandomForestRegressor(
            n_estimators=150, max_depth=12, random_state=42, n_jobs=-1
        ),
        "XGBoost": XGBRegressor(
            n_estimators=150,
            max_depth=6,
            learning_rate=0.08,
            random_state=42,
            objective="reg:squarederror",
        ),
    }

    models_dir.mkdir(parents=True, exist_ok=True)
    results: dict[str, Any] = {}
    best_model_name = None
    best_rmse = float("inf")

    for name, estimator in models.items():
        pipeline = Pipeline([("prep", preprocessor), ("model", estimator)])
        pipeline.fit(X_train, y_train)
        preds = np.clip(pipeline.predict(X_test), 0, None)

        mae = float(round(mean_absolute_error(y_test, preds), 4))
        rmse = float(round(np.sqrt(mean_squared_error(y_test, preds)), 4))
        r2 = float(round(r2_score(y_test, preds), 4)) if len(y_test) >= 2 else None

        safe_name = name.lower().replace(" ", "_")
        model_path = models_dir / f"{safe_name}_ds_{dataset_id}.joblib"
        joblib.dump(
            {
                "pipeline": pipeline,
                "min_year": int(work["year"].min()),
                "max_year": int(work["year"].max()),
                "max_month": int(work["month"].max()),
                "feature_cols": feature_cols,
                "model_name": name,
            },
            model_path,
        )

        results[name] = {
            "model_name": name,
            "mae": mae,
            "rmse": rmse,
            "r2_score": r2,
            "validation_method": validation_method,
            "model_path": str(model_path),
            "train_rows": int(len(X_train)),
            "test_rows": int(len(X_test)),
        }

        if rmse < best_rmse:
            best_rmse = rmse
            best_model_name = name

    summary = {
        "dataset_id": dataset_id,
        "best_model": best_model_name,
        "models": results,
    }
    meta_path = models_dir / f"model_meta_ds_{dataset_id}.json"
    meta_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
