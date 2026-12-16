from __future__ import annotations

import json
from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd
from app.ml.predict import generate_model_forecast, load_saved_model
from app.ml.train_model import train_forecasting_models
from app.services.risk_engine import HIGH_SEVERITY_CATEGORIES, classify_risk_level


def resolve_horizon(
    forecast_period: str,
    data_frequency: str,
    months: int | None = None,
) -> tuple[int, str, str | None]:
    """
    Map requested forecast_period or months to horizon steps based on actual data frequency.
    Returns (steps, effective_frequency, note_if_adjusted).
    """
    if months is not None:
        if data_frequency == "yearly":
            steps = max(1, round(months / 12))
            note = (
                f"Dataset frequency is yearly; {months}-month horizon was mapped to a {steps}-year forecast."
            )
            return steps, "yearly", note
        return months, "monthly", None

    norm = forecast_period.strip().lower()
    if data_frequency == "yearly":
        if norm in {"7 days", "30 days", "90 days"}:
            return (
                1,
                "yearly",
                f"Dataset frequency is yearly; '{forecast_period}' was mapped to a 1-year forecast.",
            )
        if norm == "2 years":
            return 2, "yearly", None
        return 1, "yearly", None

    if data_frequency == "monthly":
        if norm == "7 days":
            return (
                1,
                "monthly",
                "Dataset frequency is monthly; '7 days' was mapped to 1-month forecast.",
            )
        if norm == "30 days":
            return 1, "monthly", None
        if norm == "90 days":
            return 3, "monthly", None
        if norm == "1 year":
            return 12, "monthly", None
        return 1, "monthly", None

    if norm == "7 days":
        return 1, "monthly", None
    if norm == "30 days":
        return 1, "monthly", None
    if norm == "90 days":
        return 3, "monthly", None
    return 1, "monthly", None


def get_or_train_models(
    df: pd.DataFrame,
    models_dir: Path,
    dataset_id: int | str,
    force_retrain: bool = False,
) -> dict[str, Any]:
    meta_path = models_dir / f"model_meta_ds_{dataset_id}.json"
    if not force_retrain and meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            best = meta.get("best_model")
            if best and best in meta.get("models", {}):
                for info in meta["models"].values():
                    p = Path(info["model_path"])
                    if not p.exists():
                        fallback = models_dir / p.name
                        if fallback.exists():
                            info["model_path"] = str(fallback)
                if Path(meta["models"][best]["model_path"]).exists():
                    return meta
        except Exception:
            pass
    return train_forecasting_models(df, models_dir, dataset_id=dataset_id)


def run_forecast_pipeline(
    df: pd.DataFrame,
    models_dir: Path,
    dataset_id: int | str,
    state: str,
    category: str,
    forecast_period: str,
    data_frequency: str,
    preferred_model: str | None = None,
    force_retrain: bool = False,
    months: int | None = None,
    historical_override: list[float] | None = None,
) -> dict[str, Any]:
    training_summary = get_or_train_models(
        df, models_dir, dataset_id=dataset_id, force_retrain=force_retrain
    )
    chosen_model = (
        preferred_model
        if preferred_model in training_summary["models"]
        else training_summary["best_model"]
    )
    model_info = training_summary["models"][chosen_model]
    artifact = load_saved_model(Path(model_info["model_path"]))

    steps, eff_freq, note = resolve_horizon(forecast_period, data_frequency, months=months)
    start_year = int(df["year"].max())
    start_month = int(df[df["year"] == start_year]["month"].max())

    scoped = df[
        (df["state"].str.lower() == state.lower())
        & (df["category"].str.lower() == category.lower())
    ].sort_values(["year", "month"])

    model_category = category
    if scoped.empty:
        state_only = df[df["state"].str.lower() == state.lower()].sort_values(["year", "month"])
        if not state_only.empty and (state_only["category"] == "All Cybercrimes (NCRB)").all():
            scoped = state_only
            model_category = "All Cybercrimes (NCRB)"
            scope_note = (
                f"Official NCRB data reports state totals rather than a state × crime-head cross-tab; "
                f"forecast reflects {state}'s total registered cases while risk & solutions are tailored to {category}."
            )
            note = f"{note} {scope_note}".strip() if note else scope_note

    historical_series: list[dict[str, Any]] = []
    if historical_override and len(historical_override) > 0:
        nums = [max(0.0, float(x)) for x in historical_override]
        total_hist = len(nums)
        for idx, val in enumerate(nums):
            historical_series.append({
                "period": f"P-{total_hist - idx}",
                "actual": int(round(val)),
            })

        # Anchor simulated steps to the user's submitted historical trajectory
        horizon = months if months is not None else steps
        x_idx = np.arange(len(nums), dtype=float)
        slope = float(np.polyfit(x_idx, np.array(nums, dtype=float), 1)[0]) if len(nums) >= 2 else 0.0
        recent_delta = nums[-1] - nums[-2] if len(nums) >= 2 else 0.0
        blended_delta = 0.6 * slope + 0.4 * recent_delta

        sim_series: list[dict[str, Any]] = []
        curr = nums[-1]
        for step in range(1, horizon + 1):
            damping = 0.92 ** (step - 1)
            curr = max(0.0, curr + blended_delta * damping)
            sim_series.append({
                "period": f"M+{step}",
                "predicted_cases": int(round(curr)),
            })

        total_predicted = int(sum(item["predicted_cases"] for item in sim_series))

        # Compute simulated risk factors directly from submitted history + projected series
        hist_mean = max(1.0, float(np.mean(nums)))
        proj_mean = max(0.0, float(np.mean([item["predicted_cases"] for item in sim_series])))
        recent_growth = ((nums[-1] - nums[-2]) / nums[-2]) if len(nums) >= 2 and nums[-2] > 0 else 0.0
        max_state_cases = max(1.0, float(df.groupby("state")["cases_count"].sum().max()) if not df.empty else hist_mean * 12)

        freq_pts = round(min(1.0, (sum(nums) / max_state_cases)) * 35.0, 2)
        growth_pts = round(float(np.clip((recent_growth + 0.2) / 1.2, 0.0, 1.0)) * 25.0, 2)
        pressure_pts = round((min(1.5, proj_mean / hist_mean) / 1.5) * 20.0, 2)
        sev = HIGH_SEVERITY_CATEGORIES.get(category.strip().lower(), 0.7)
        cat_pts = round(sev * 10.0, 2)
        sim_score = int(round(np.clip(freq_pts + growth_pts + pressure_pts + cat_pts, 0, 100)))
        sim_level = classify_risk_level(sim_score)
        growth_pct = round(recent_growth * 100, 2)

        sim_explanation = (
            f"Simulated {total_predicted:,} total cases ({int(round(proj_mean)):,}/month avg) for {category} in {state} "
            f"over {horizon} months from {len(nums)} historical observations (latest: {int(round(nums[-1])):,}, "
            f"recent growth: {growth_pct:+.2f}%). Simulated {sim_level} risk score: {sim_score}/100."
        )

        return {
            "state": state,
            "category": category,
            "forecast_period": forecast_period,
            "horizon_months": horizon,
            "effective_frequency": "monthly",
            "frequency_note": None,
            "model": f"{chosen_model} + Trend Simulation",
            "metrics": {
                "mae": model_info["mae"],
                "rmse": model_info["rmse"],
                "r2_score": model_info["r2_score"],
                "validation_method": model_info["validation_method"],
            },
            "predicted_cases": total_predicted,
            "historical_series": historical_series,
            "forecast_series": sim_series,
            "simulated_risk": {
                "risk_score": sim_score,
                "risk_level": sim_level,
                "explanation": sim_explanation,
            },
        }

    recent_cases = scoped["cases_count"].astype(float).tail(2).tolist() if not scoped.empty else [0.0, 0.0]
    if not scoped.empty:
        hist_agg = (
            scoped.groupby(["year", "month"], as_index=False)["cases_count"]
            .sum()
            .sort_values(["year", "month"])
            .tail(12)
        )
        for _, row in hist_agg.iterrows():
            y_val = int(row["year"])
            m_val = int(row["month"])
            label = str(y_val) if eff_freq == "yearly" else f"{y_val}-{str(m_val).zfill(2)}"
            historical_series.append({
                "period": label,
                "actual": int(row["cases_count"]),
            })

    series = generate_model_forecast(
        artifact=artifact,
        state=state,
        category=model_category,
        horizon_steps=steps,
        frequency=eff_freq,
        start_year=start_year,
        start_month=start_month,
        recent_cases=recent_cases,
    )

    total_predicted = int(sum(item["predicted_cases"] for item in series))

    return {
        "state": state,
        "category": category,
        "forecast_period": forecast_period,
        "horizon_months": months if months is not None else steps,
        "effective_frequency": eff_freq,
        "frequency_note": note,
        "model": chosen_model,
        "metrics": {
            "mae": model_info["mae"],
            "rmse": model_info["rmse"],
            "r2_score": model_info["r2_score"],
            "validation_method": model_info["validation_method"],
        },
        "predicted_cases": total_predicted,
        "historical_series": historical_series,
        "forecast_series": series,
    }
