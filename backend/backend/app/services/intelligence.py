from __future__ import annotations

from threading import Lock
from typing import Any
import pandas as pd
from app.services.anomaly_detector import _df_fingerprint, detect_anomalies
from app.services.risk_engine import compute_risk_score

_INTEL_CACHE: dict[tuple[Any, ...], dict[str, Any]] = {}
_INTEL_LOCK = Lock()


def generate_threat_intelligence(df: pd.DataFrame) -> dict[str, Any]:
    if df.empty:
        return {
            "emerging_trends": [],
            "increasing_categories": [],
            "high_risk_states": [],
            "unusual_patterns": [],
            "preventive_insights": ["Upload a cybercrime dataset to generate threat intelligence."],
        }

    key = _df_fingerprint(df, "intel")
    with _INTEL_LOCK:
        cached = _INTEL_CACHE.get(key)
    if cached is not None:
        return cached

    # Period-over-period growth by category
    time_cat = (
        df.groupby(["year", "month", "category"], as_index=False)["cases_count"]
        .sum()
        .sort_values(["year", "month"])
    )
    periods = time_cat[["year", "month"]].drop_duplicates().sort_values(["year", "month"])

    increasing_categories: list[dict[str, Any]] = []
    if len(periods) >= 2:
        last_p = periods.iloc[-1]
        prev_p = periods.iloc[-2]
        last_df = time_cat[
            (time_cat["year"] == last_p["year"]) & (time_cat["month"] == last_p["month"])
        ].set_index("category")["cases_count"]
        prev_df = time_cat[
            (time_cat["year"] == prev_p["year"]) & (time_cat["month"] == prev_p["month"])
        ].set_index("category")["cases_count"]

        for cat in last_df.index:
            curr_val = float(last_df.get(cat, 0))
            prev_val = float(prev_df.get(cat, 0))
            if prev_val > 0:
                growth_pct = round(((curr_val - prev_val) / prev_val) * 100, 2)
                if growth_pct > 0:
                    increasing_categories.append(
                        {
                            "category": cat,
                            "previous_cases": int(prev_val),
                            "current_cases": int(curr_val),
                            "growth_pct": growth_pct,
                        }
                    )
        increasing_categories.sort(key=lambda x: x["growth_pct"], reverse=True)

    # High-risk states
    anomaly_report = detect_anomalies(df)
    anom_by_state = {
        item["state"]: item["anomaly_count"] for item in anomaly_report.get("state_anomalies", [])
    }

    high_risk_states: list[dict[str, Any]] = []
    for state in df["state"].unique():
        risk = compute_risk_score(
            df, state=state, anomaly_count=anom_by_state.get(state, 0)
        )
        high_risk_states.append(
            {
                "state": state,
                "risk_score": risk["risk_score"],
                "risk_level": risk["risk_level"],
            }
        )
    high_risk_states.sort(key=lambda x: x["risk_score"], reverse=True)

    emerging_trends = [
        f"{item['category']} increased by {item['growth_pct']}% in the latest period."
        for item in increasing_categories[:5]
    ]

    preventive_insights = []
    if high_risk_states:
        top_state = high_risk_states[0]
        preventive_insights.append(
            f"Prioritize cyber-defense and public awareness in {top_state['state']} "
            f"(Risk Score: {top_state['risk_score']}/100, {top_state['risk_level']})."
        )
    if increasing_categories:
        top_cat = increasing_categories[0]
        preventive_insights.append(
            f"Deploy targeted countermeasures for {top_cat['category']} "
            f"(+{top_cat['growth_pct']}% recent surge)."
        )
    if anomaly_report["total_anomalies"] > 0:
        preventive_insights.append(
            f"Investigate {anomaly_report['total_anomalies']} anomalous spikes flagged by Isolation Forest."
        )

    result = {
        "emerging_trends": emerging_trends,
        "increasing_categories": increasing_categories[:8],
        "high_risk_states": high_risk_states[:8],
        "unusual_patterns": anomaly_report["anomalies"][:10],
        "preventive_insights": preventive_insights,
    }
    with _INTEL_LOCK:
        if len(_INTEL_CACHE) >= 8:
            _INTEL_CACHE.clear()
        _INTEL_CACHE[key] = result
    return result
