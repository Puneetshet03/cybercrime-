from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd


HIGH_SEVERITY_CATEGORIES = {
    "cyber terrorism": 1.0,
    "ransomware": 1.0,
    "data breaches": 0.95,
    "organized cyber crimes": 0.95,
    "publishing false or misleading information jeopardizing sovereignty, unity, integrity or security of india": 0.95,
    "unauthorized access/attempt to access protected computer system": 0.9,
    "interception or monitoring or decryption of information": 0.9,
    "tampering computer source documents": 0.85,
    "breach of confidentiality & privacy": 0.85,
    "data theft": 0.85,
    "fraud": 0.9,
    "cheating": 0.85,
    "computer related offences": 0.85,
    "online financial fraud": 0.9,
    "upi fraud": 0.9,
    "credit card fraud": 0.85,
    "investment scams": 0.85,
    "publication/transmission of obscene / sexually explicit act in electronic form": 0.85,
    "sexual intercourse by deceitful means": 0.85,
    "abetment of suicide (online)": 0.9,
    "cyber stalking/bullying of women/children": 0.85,
    "cyber blackmailing/threatening": 0.85,
    "publication of electronic signatures for fraudulent purposes": 0.8,
    "forgery": 0.8,
    "identity theft": 0.8,
    "malware": 0.8,
    "phishing": 0.75,
    "fake profile": 0.7,
    "defamation/morphing": 0.7,
    "fake news on social media": 0.7,
    "counterfeiting": 0.7,
    "job-related fraud": 0.7,
    "social media fraud": 0.65,
    "cyberstalking": 0.65,
    "gambling act (online gambling)": 0.65,
    "lotteries act (online lotteries)": 0.6,
    "copyright act": 0.6,
    "trade marks act": 0.6,
    "other sections of it act": 0.65,
    "other offences": 0.65,
    "other sll crimes": 0.6,
}


def classify_risk_level(score: float) -> str:
    if score <= 30:
        return "Low"
    if score <= 60:
        return "Medium"
    if score <= 80:
        return "High"
    return "Critical"


def compute_risk_score(
    df: pd.DataFrame,
    state: str,
    category: str | None = None,
    predicted_cases: float | None = None,
    anomaly_count: int = 0,
) -> dict[str, Any]:
    """
    Explainable risk scoring engine (0-100) based on:
    1. Historical crime frequency (up to 35 pts)
    2. Recent growth rate (up to 25 pts)
    3. Forecasted cases relative to historical mean (up to 20 pts)
    4. Crime category severity (up to 10 pts)
    5. Anomaly detection signals (up to 10 pts)
    """
    if df.empty:
        return {
            "state": state,
            "category": category or "All",
            "risk_score": 0,
            "risk_level": "Low",
            "contributing_factors": {},
            "explanation": "No dataset records available to compute risk.",
        }

    state_df = df[df["state"].str.lower() == state.lower()]
    used_state_total_fallback = False
    if category and category.lower() != "all":
        scoped_df = state_df[state_df["category"].str.lower() == category.lower()]
        if scoped_df.empty and not state_df.empty and (state_df["category"] == "All Cybercrimes (NCRB)").all():
            scoped_df = state_df
            used_state_total_fallback = True
    else:
        scoped_df = state_df

    if scoped_df.empty:
        return {
            "state": state,
            "category": category or "All",
            "risk_score": 15,
            "risk_level": "Low",
            "contributing_factors": {"note": "No matching historical records for this scope."},
            "explanation": f"No historical records found for {state} ({category or 'All'}). Assigned baseline Low risk.",
        }

    # 1. Historical frequency relative to all states
    state_totals = df.groupby("state")["cases_count"].sum()
    max_state_total = float(state_totals.max()) if not state_totals.empty else 1.0
    scoped_total = float(scoped_df["cases_count"].sum())
    freq_ratio = min(1.0, scoped_total / max(1.0, max_state_total))
    freq_points = round(freq_ratio * 35.0, 2)

    # 2. Recent growth (compare last period vs previous period)
    time_agg = (
        scoped_df.groupby(["year", "month"], as_index=False)["cases_count"]
        .sum()
        .sort_values(["year", "month"])
    )
    growth_rate = 0.0
    if len(time_agg) >= 2:
        prev_val = float(time_agg["cases_count"].iloc[-2])
        last_val = float(time_agg["cases_count"].iloc[-1])
        if prev_val > 0:
            growth_rate = (last_val - prev_val) / prev_val
    growth_points = round(float(np.clip((growth_rate + 0.2) / 1.2, 0.0, 1.0)) * 25.0, 2)

    # 3. Forecasted cases vs historical average
    hist_mean = float(time_agg["cases_count"].mean()) if not time_agg.empty else 1.0
    if predicted_cases is not None and hist_mean > 0:
        forecast_ratio = min(1.5, predicted_cases / hist_mean) / 1.5
        forecast_points = round(forecast_ratio * 20.0, 2)
    else:
        forecast_points = round(min(1.0, freq_ratio) * 12.0, 2)

    # 4. Category severity
    if category and category.lower() != "all":
        sev = HIGH_SEVERITY_CATEGORIES.get(category.lower(), 0.65)
    else:
        top_cat = (
            scoped_df.groupby("category")["cases_count"].sum().sort_values(ascending=False).index[0]
        )
        sev = HIGH_SEVERITY_CATEGORIES.get(str(top_cat).lower(), 0.7)
    category_points = round(sev * 10.0, 2)

    # 5. Anomaly signal
    anomaly_points = round(min(10.0, anomaly_count * 3.5), 2)

    total_score = int(
        round(
            np.clip(
                freq_points + growth_points + forecast_points + category_points + anomaly_points,
                0,
                100,
            )
        )
    )
    risk_level = classify_risk_level(total_score)

    factors = {
        "historical_frequency_score": freq_points,
        "recent_growth_score": growth_points,
        "recent_growth_pct": round(growth_rate * 100, 2),
        "forecast_pressure_score": forecast_points,
        "category_severity_score": category_points,
        "anomaly_signal_score": anomaly_points,
    }

    scope_note = (
        " (State volume reflects total NCRB registered cases across all crime heads.)"
        if used_state_total_fallback
        else ""
    )
    explanation = (
        f"{state} ({category or 'All'}) has a {risk_level} risk score of {total_score}/100. "
        f"Historical volume contributed {freq_points}/35, recent period growth ({factors['recent_growth_pct']}%) "
        f"contributed {growth_points}/25, forecast pressure contributed {forecast_points}/20, "
        f"category severity contributed {category_points}/10, and {anomaly_count} detected anomalies "
        f"contributed {anomaly_points}/10.{scope_note}"
    )

    return {
        "state": state,
        "category": category or "All",
        "risk_score": total_score,
        "risk_level": risk_level,
        "contributing_factors": factors,
        "explanation": explanation,
    }
