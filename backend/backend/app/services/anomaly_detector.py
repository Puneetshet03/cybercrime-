from __future__ import annotations

from threading import Lock
from typing import Any
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

_ANOMALY_CACHE: dict[tuple[Any, ...], dict[str, Any]] = {}
_ANOMALY_LOCK = Lock()


def _df_fingerprint(df: pd.DataFrame, extra: Any = None) -> tuple[Any, ...]:
    if df.empty:
        return (0, extra)
    return (
        len(df),
        int(pd.to_numeric(df["cases_count"], errors="coerce").fillna(0).sum()),
        round(float(pd.to_numeric(df["financial_loss"], errors="coerce").fillna(0).sum()), 2),
        str(df["state"].iloc[0]),
        str(df["state"].iloc[-1]),
        int(df["state"].nunique()),
        int(df["category"].nunique()),
        extra,
    )


def detect_anomalies(df: pd.DataFrame, contamination: float = 0.08) -> dict[str, Any]:
    if df.empty or len(df) < 8:
        return {
            "total_anomalies": 0,
            "anomalies": [],
            "state_anomalies": [],
            "category_anomalies": [],
            "summary": "Insufficient data points for Isolation Forest anomaly detection.",
        }

    key = _df_fingerprint(df, contamination)
    with _ANOMALY_LOCK:
        cached = _ANOMALY_CACHE.get(key)
    if cached is not None:
        return cached

    work = df.copy()
    work["cases_count"] = pd.to_numeric(work["cases_count"], errors="coerce").fillna(0.0)
    work["financial_loss"] = pd.to_numeric(work["financial_loss"], errors="coerce").fillna(0.0)

    # Group-level stats for explainability
    group_stats = (
        work.groupby(["state", "category"])["cases_count"]
        .agg(["mean", "std"])
        .reset_index()
        .rename(columns={"mean": "grp_mean", "std": "grp_std"})
    )
    work = work.merge(group_stats, on=["state", "category"], how="left")
    work["grp_std"] = work["grp_std"].fillna(0.0)
    work["z_score"] = np.where(
        work["grp_std"] > 0,
        (work["cases_count"] - work["grp_mean"]) / work["grp_std"],
        0.0,
    )

    features = work[["cases_count", "financial_loss", "z_score"]].to_numpy()
    iso = IsolationForest(contamination=contamination, random_state=42)
    preds = iso.fit_predict(features)
    scores = iso.decision_function(features)

    work["is_anomaly"] = preds == -1
    work["anomaly_score"] = scores

    anomalous = work[work["is_anomaly"]].sort_values("anomaly_score").head(25)

    anomalies_list: list[dict[str, Any]] = []
    for _, row in anomalous.iterrows():
        direction = "spike" if row["cases_count"] >= row["grp_mean"] else "drop"
        anomalies_list.append(
            {
                "state": row["state"],
                "category": row["category"],
                "year": int(row["year"]),
                "month": int(row["month"]),
                "cases_count": int(row["cases_count"]),
                "expected_mean": round(float(row["grp_mean"]), 2),
                "z_score": round(float(row["z_score"]), 2),
                "explanation": (
                    f"Unusual {direction} in {row['state']} for {row['category']} "
                    f"({int(row['year'])}-{str(int(row['month'])).zfill(2)}): "
                    f"{int(row['cases_count'])} cases vs historical mean {round(float(row['grp_mean']), 1)}."
                ),
            }
        )

    state_anomalies = (
        anomalous.groupby("state", as_index=False)["cases_count"]
        .count()
        .rename(columns={"cases_count": "anomaly_count"})
        .sort_values("anomaly_count", ascending=False)
        .to_dict(orient="records")
    )
    category_anomalies = (
        anomalous.groupby("category", as_index=False)["cases_count"]
        .count()
        .rename(columns={"cases_count": "anomaly_count"})
        .sort_values("anomaly_count", ascending=False)
        .to_dict(orient="records")
    )

    result = {
        "total_anomalies": int(work["is_anomaly"].sum()),
        "anomalies": anomalies_list,
        "state_anomalies": state_anomalies,
        "category_anomalies": category_anomalies,
        "summary": (
            f"Detected {int(work['is_anomaly'].sum())} anomalous records across "
            f"{len(state_anomalies)} states and {len(category_anomalies)} categories using Isolation Forest."
        ),
    }
    with _ANOMALY_LOCK:
        if len(_ANOMALY_CACHE) >= 8:
            _ANOMALY_CACHE.clear()
        _ANOMALY_CACHE[key] = result
    return result
