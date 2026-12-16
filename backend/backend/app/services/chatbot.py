from __future__ import annotations

import re
from typing import Any
from google import genai
import pandas as pd

from app.config import settings
from app.services.anomaly_detector import detect_anomalies
from app.services.crime_heads import get_crime_heads_for_dataset, load_official_crime_heads
from app.services.data_processor import compute_aggregations
from app.services.forecasting import run_forecast_pipeline
from app.services.intelligence import generate_threat_intelligence
from app.services.recommendation_engine import RECOMMENDATION_PLAYBOOK, get_recommendations
from app.services.risk_engine import compute_risk_score


STATE_ALIASES: dict[str, str] = {
    "up": "Uttar Pradesh",
    "mp": "Madhya Pradesh",
    "ap": "Andhra Pradesh",
    "tn": "Tamil Nadu",
    "wb": "West Bengal",
    "hp": "Himachal Pradesh",
    "jk": "Jammu and Kashmir",
    "j&k": "Jammu and Kashmir",
    "j & k": "Jammu and Kashmir",
    "uk": "Uttarakhand",
    "cg": "Chhattisgarh",
    "mh": "Maharashtra",
    "ka": "Karnataka",
    "dl": "Delhi",
    "ncr": "Delhi",
    "new delhi": "Delhi",
    "a&n": "Andaman and Nicobar Islands",
    "dnh": "Dadra and Nagar Haveli and Daman and Diu",
    "daman": "Dadra and Nagar Haveli and Daman and Diu",
    "pondicherry": "Puducherry",
}

CATEGORY_KEYWORDS: list[tuple[list[str], str]] = [
    (["upi", "bank", "money", "otp", "kyc", "scam", "financial", "loan app", "wallet", "card", "credit", "debit", "fraud"], "Fraud"),
    (["cheat", "impersonat", "fake customer", "olx", "marketplace"], "Cheating"),
    (["phishing", "spam link", "malicious link", "spoof email"], "Fraud"),
    (["ransomware", "malware", "virus", "trojan", "encrypt"], "Computer Related Offences"),
    (["hack", "unauthorized access", "breach account", "login", "password", "brute force", "hijack"], "Unauthorized Access/Attempt to Access Protected Computer System"),
    (["blackmail", "sextortion", "extort", "threat", "intimidat"], "Cyber Blackmailing/Threatening"),
    (["stalk", "bully", "harass", "troll", "women", "child"], "Cyber Stalking/Bullying of Women/Children"),
    (["obscene", "explicit", "porn", "intimate image", "nude"], "Publication/transmission of obscene / sexually explicit act in electronic form"),
    (["morph", "deepfake", "defam"], "Defamation/Morphing"),
    (["fake news", "misinformation", "rumor", "rumour", "disinformation"], "Fake News on Social Media"),
    (["fake profile", "cloned profile", "catfish"], "Fake Profile"),
    (["data theft", "data leak", "stolen data", "exfiltrat"], "Data theft"),
    (["privacy", "confidential", "aadhaar", "pii"], "Breach of Confidentiality & Privacy"),
    (["forger", "fake document", "invoice"], "Forgery"),
    (["gambl", "betting", "casino"], "Gambling Act (online gambling)"),
    (["lottery", "prize", "lucky draw"], "Lotteries Act (online lotteries)"),
    (["terror", "critical infrastructure", "attack national"], "Cyber Terrorism"),
    (["organized", "syndicate", "mule", "cyber gang"], "Organized Cyber Crimes"),
    (["copyright", "piracy", "cracked software"], "Copyright Act"),
    (["trademark", "brand abuse"], "Trade Marks Act"),
    (["tamper", "source code", "ledger"], "Tampering computer source documents"),
    (["intercept", "wiretap", "sniff", "monitor", "decrypt"], "Interception or Monitoring or decryption of Information"),
    (["signature", "dsc", "certificate"], "Publication of electronic signatures for fraudulent purposes"),
    (["suicide", "self harm"], "Abetment of Suicide (Online)"),
]


def _extract_states(text: str, available_states: list[str]) -> list[str]:
    low = f" {text.lower()} "
    found: list[str] = []

    for state in sorted(available_states, key=len, reverse=True):
        s_low = state.lower()
        if re.search(rf"(?<![a-z0-9]){re.escape(s_low)}(?![a-z0-9])", low):
            if state not in found:
                found.append(state)

    for alias, canonical in STATE_ALIASES.items():
        if re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", low):
            if canonical in available_states and canonical not in found:
                found.append(canonical)

    return found


def _extract_category(text: str, categories: list[str]) -> str | None:
    low = text.lower()
    for cat in sorted(categories, key=len, reverse=True):
        if cat.lower() in low and cat.lower() != "all cybercrimes (ncrb)":
            return cat

    for keywords, target in CATEGORY_KEYWORDS:
        if any(kw in low for kw in keywords):
            for cat in categories:
                if cat.lower() == target.lower():
                    return cat
            return target
    return None


def _extract_horizon_months(text: str) -> int:
    m = re.search(r"(\d+)\s*(month|months|mo|year|years|yr)", text.lower())
    if m:
        val = int(m.group(1))
        unit = m.group(2)
        if unit.startswith("year") or unit == "yr":
            return min(36, max(1, val * 12))
        return min(36, max(1, val))
    return 6


def _is_emergency_help_query(low: str) -> bool:
    triggers = [
        "report", "helpline", "1930", "stolen", "scammed", "hacked", "victim",
        "what should i do", "how to recover", "lost money", "freeze", "complaint",
        "sextort", "blackmail", "emergen", "fir", "police",
    ]
    return any(t in low for t in triggers)


def _format_state_brief(df: pd.DataFrame, state: str, category: str | None) -> tuple[str, dict[str, Any]]:
    anomalies = detect_anomalies(df)
    state_anoms = [a for a in anomalies["anomalies"] if a["state"].lower() == state.lower()]
    risk = compute_risk_score(
        df=df,
        state=state,
        category=category,
        anomaly_count=len(state_anoms),
    )
    state_df = df[df["state"].str.lower() == state.lower()]
    total_cases = int(state_df["cases_count"].sum()) if not state_df.empty else 0

    yearly = (
        state_df.groupby("year", as_index=False)["cases_count"].sum().sort_values("year")
        if not state_df.empty
        else pd.DataFrame()
    )
    trend_str = ", ".join(f"{int(r['year'])}: {int(r['cases_count']):,}" for _, r in yearly.tail(5).iterrows())

    recs = get_recommendations(df=df, state=state, category=category)
    top_actions = []
    for item in recs.get("recommendations", [])[:2]:
        for act in item.get("actions", [])[:2]:
            if act not in top_actions:
                top_actions.append(act)

    lines = [
        f"**{state}** — Risk Level: **{risk['risk_level']}** ({risk['risk_score']}/100)",
        f"• Total reported cases in active dataset: **{total_cases:,}**",
    ]
    if trend_str:
        lines.append(f"• Yearly trend: {trend_str}")
    lines.append(f"• Assessment: {risk['explanation']}")
    if state_anoms:
        latest = state_anoms[0]
        lines.append(f"• Detected spike ({latest['year']}): {latest['explanation']}")
    if top_actions:
        lines.append("• Recommended prevention solutions:")
        for act in top_actions[:3]:
            lines.append(f"  - {act}")
    return "\n".join(lines), risk


def _local_grounded_answer(
    ds: Any,
    df: pd.DataFrame,
    question: str,
    history: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    q = question.strip()
    low = q.lower()

    available_states = sorted(df["state"].dropna().unique().tolist()) if not df.empty else []
    crime_heads = get_crime_heads_for_dataset(ds) or load_official_crime_heads()
    ds_cats = sorted(df["category"].dropna().unique().tolist()) if not df.empty else []
    known_categories = (
        [c for c in ds_cats if c != "All Cybercrimes (NCRB)"]
        or [h["category"] for h in crime_heads]
        or list(RECOMMENDATION_PLAYBOOK.keys())
    )

    matched_states = _extract_states(q, available_states)
    matched_category = _extract_category(q, known_categories)

    # Check previous user/assistant turn for contextual state if user asks a follow-up ("what about prevention?", "forecast it")
    if not matched_states and history:
        for msg in reversed(history[-4:]):
            prev_states = _extract_states(msg.get("text", ""), available_states)
            if prev_states:
                if any(w in low for w in ["forecast", "predict", "solution", "prevent", "risk", "problem", "its", "there", "this state"]):
                    matched_states = prev_states[:1]
                break

    aggs = compute_aggregations(df)
    quick_links: list[dict[str, str]] = []
    follow_ups: list[str] = []

    # 1. Greetings & general help
    if re.fullmatch(r"(hi|hello|hey|hii|namaste|good morning|good evening|help|start)[!.\s]*", low):
        ans = (
            f"Hello! I am the **CyberForecast AI Assistant**, connected live to **{ds.name}** "
            f"({ds.row_count} rows, {len(available_states)} States/UTs).\n\n"
            "Ask me anything, for example:\n"
            "• **State risks & solutions**: \"What are the cybercrime problems and solutions in Maharashtra?\"\n"
            "• **Forecasts**: \"Forecast Karnataka for the next 6 months\"\n"
            "• **Crime categories & response**: \"How do I stop or report UPI fraud?\"\n"
            "• **Dataset insights**: \"Which are the top 5 highest-risk states?\"\n"
            "• **Platform help**: \"How do I upload my own CSV/Excel dataset or export PDF reports?\""
        )
        return {
            "answer": ans,
            "matched_states": [],
            "matched_category": None,
            "quick_links": [
                {"label": "Open Overview", "to": "/dashboard"},
                {"label": "State Prevention", "to": "/prevention"},
                {"label": "Run Forecast", "to": "/forecast"},
            ],
            "follow_ups": [
                "Top 5 high-risk states in the active dataset?",
                "How do I stop and report UPI fraud?",
                "Forecast Maharashtra for 6 months",
            ],
        }

    # 2. Platform usage / upload / reports / simulator / map questions
    if any(w in low for w in ["upload", "csv", "excel", "xlsx", "own data", "my dataset"]) and not matched_states:
        ans = (
            f"Currently active dataset: **{ds.name}** ({ds.source_type}, {ds.row_count} rows, {aggs['total_cases']:,} cases).\n\n"
            "To upload and analyze your own dataset:\n"
            "1. Open **Dataset management** (`/dataset`) from the left sidebar.\n"
            "2. Select a `.csv`, `.xlsx`, or `.xls` file containing state (`State_UT`/`state`), year or date (`Year`/`date`), and cases (`Registered_Cases`/`cases_count`) columns (optional `category` & `financial_loss`).\n"
            "3. Click **Upload and validate** — the Dashboard, Risk Map, Forecast models, and Reports update automatically."
        )
        return {
            "answer": ans,
            "matched_states": [],
            "matched_category": None,
            "quick_links": [{"label": "Go to Dataset Upload", "to": "/dataset"}],
            "follow_ups": ["Show active dataset summary", "How do I download a PDF report?"],
        }

    if any(w in low for w in ["export", "download", "pdf", "csv"]) and not matched_category:
        ans = (
            "You can generate analytics reports directly from live data:\n"
            "• **PDF Intelligence Report**: Includes dataset metadata, top 10 states, top categories, risk scores, and recent forecasts.\n"
            "• **CSV Export**: Downloads filtered state/category cybercrime records for Excel analysis.\n\n"
            "Open **Reports** in the sidebar to download either format."
        )
        return {
            "answer": ans,
            "matched_states": [],
            "matched_category": None,
            "quick_links": [{"label": "Open Reports", "to": "/reports"}],
            "follow_ups": ["Which states have the highest risk right now?", "Show dataset summary"],
        }

    if any(w in low for w in ["how does", "model", "xgboost", "random forest", "accuracy", "mae", "rmse", "simulator"]):
        ans = (
            "The forecasting backend trains and evaluates both **Random Forest** and **XGBoost** regression models on the active dataset using lag features (`lag_1`, `lag_2`, `rolling_mean_3`), temporal encoding, and state/category context, automatically selecting the lower-error model by validation **MAE** and **RMSE**.\n\n"
            "• Use **Forecasting** (`/forecast`) for dataset-backed state & category projections.\n"
            "• Use **Prediction simulator** (`/simulator`) to test custom comma-separated historical observations."
        )
        return {
            "answer": ans,
            "matched_states": matched_states,
            "matched_category": matched_category,
            "quick_links": [
                {"label": "Open Forecasting", "to": "/forecast"},
                {"label": "Open Simulator", "to": "/simulator"},
            ],
            "follow_ups": ["Forecast Karnataka for 6 months", "Compare Maharashtra and Karnataka"],
        }

    # 3. Citizen emergency / reporting help (can combine with matched category!)
    if _is_emergency_help_query(low):
        cat_label = matched_category or "Cybercrime"
        recs = get_recommendations(df=df, state=matched_states[0] if matched_states else None, category=matched_category)
        actions: list[str] = []
        for item in recs.get("recommendations", [])[:1]:
            actions = list(item.get("actions", []))

        steps = [
            f"Immediate action plan for **{cat_label}**:",
            "1. **Call 1930 immediately** (India National Cybercrime Helpline) if financial fraud occurred — reporting in the golden hour helps freeze fraudulent/mule accounts via CFCFRMS.",
            "2. **File an official complaint** at **https://cybercrime.gov.in** and keep your acknowledgement number.",
            "3. **Preserve all evidence**: screenshots, transaction IDs/UTR numbers, culprit phone numbers, UPI IDs, URLs, and email headers (do not delete chats).",
            "4. **Secure accounts**: block compromised cards/UPI via bank, change passwords, revoke suspicious app permissions, and enable MFA.",
        ]
        if actions:
            steps.append("\n**Category-specific technical safeguards:**")
            for act in actions:
                steps.append(f"• {act}")

        if matched_states:
            quick_links.append({"label": f"{matched_states[0]} Prevention", "to": f"/prevention?state={matched_states[0]}"})
        else:
            quick_links.append({"label": "Prevention Playbooks", "to": "/prevention"})

        return {
            "answer": "\n".join(steps),
            "matched_states": matched_states,
            "matched_category": matched_category,
            "quick_links": quick_links,
            "follow_ups": [
                "Which Indian states have the highest cybercrime?",
                "Show top cybercrime categories in 2024",
            ],
        }

    # 4. Compare two states or inspect specific state(s) + optional forecast
    if len(matched_states) >= 2:
        parts = []
        for st in matched_states[:2]:
            brief, _ = _format_state_brief(df, st, matched_category)
            parts.append(brief)
            quick_links.append({"label": f"{st} Details", "to": f"/prevention?state={st}"})
        return {
            "answer": "\n\n".join(parts),
            "matched_states": matched_states[:2],
            "matched_category": matched_category,
            "quick_links": quick_links,
            "follow_ups": [
                f"Forecast {matched_states[0]} for 6 months",
                f"Forecast {matched_states[1]} for 6 months",
            ],
        }

    if len(matched_states) == 1:
        st = matched_states[0]
        wants_forecast = any(w in low for w in ["forecast", "predict", "future", "next", "projection", "2025", "2026"])
        blocks: list[str] = []

        if wants_forecast:
            months = _extract_horizon_months(q)
            cat_for_fc = matched_category or "Computer Related Offences"
            try:
                fc = run_forecast_pipeline(
                    df=df,
                    models_dir=settings.trained_models_dir,
                    dataset_id=ds.id,
                    state=st,
                    category=cat_for_fc,
                    forecast_period=f"{months} months",
                    data_frequency=ds.date_frequency,
                    months=months,
                )
                blocks.append(
                    f"**Forecast for {st}** ({cat_for_fc}, horizon: {months} months):\n"
                    f"• Predicted cases: **{fc['predicted_cases']:,}** using **{fc['model']}** "
                    f"(MAE: {fc['metrics']['mae']}, RMSE: {fc['metrics']['rmse']})"
                    + (f"\n• Note: {fc['frequency_note']}" if fc.get("frequency_note") else "")
                )
                quick_links.append({"label": "Open Forecast Workspace", "to": "/forecast"})
            except ValueError as exc:
                blocks.append(f"Could not run forecast for {st}: {exc}")

        state_brief, _ = _format_state_brief(df, st, matched_category)
        blocks.append(state_brief)
        quick_links.append({"label": f"{st} Problems & Solutions", "to": f"/prevention?state={st}"})

        return {
            "answer": "\n\n".join(blocks),
            "matched_states": [st],
            "matched_category": matched_category,
            "quick_links": quick_links,
            "follow_ups": [
                f"Forecast {st} for 12 months" if not wants_forecast else f"What are top cybercrime categories nationally?",
                "How do I report a cybercrime incident?",
            ],
        }

    # 5. Category-specific question (no specific state)
    if matched_category:
        recs = get_recommendations(df=df, state=None, category=matched_category)
        head_match = next(
            (h for h in crime_heads if h["category"].lower() == matched_category.lower()),
            None,
        )
        rec_item = recs.get("recommendations", [{}])[0]
        total_cases = head_match["total_cases"] if head_match else rec_item.get("total_cases", 0)
        lines = [f"**{matched_category}** (Priority: **{rec_item.get('priority', 'High')}**)"]
        if total_cases:
            lines.append(f"• Reported cases (2020–2024): **{total_cases:,}**")
        if head_match and head_match.get("latest_year_cases") is not None:
            yoy = head_match.get("yoy_growth_pct")
            yoy_txt = f" ({yoy:+}% YoY)" if yoy is not None else ""
            lines.append(f"• Latest year (2024): **{head_match['latest_year_cases']:,}** cases{yoy_txt}")
        lines.append("• Recommended prevention & mitigation actions:")
        for act in rec_item.get("actions", []):
            lines.append(f"  - {act}")
        return {
            "answer": "\n".join(lines),
            "matched_states": [],
            "matched_category": matched_category,
            "quick_links": [
                {"label": "View Crime Categories", "to": "/categories"},
                {"label": "View Prevention Playbooks", "to": "/prevention"},
            ],
            "follow_ups": [
                f"How to report {matched_category}?",
                "Which states have the highest risk?",
            ],
        }

    # 6. National overview / top states / top categories / anomalies / growth
    if any(w in low for w in ["category", "categories", "complaint", "crime head", "type", "most common"]):
        top_heads = crime_heads[:5]
        lines = [f"**Top Crime Categories** ({len(crime_heads)} tracked):"]
        for i, item in enumerate(top_heads, 1):
            lines.append(f"{i}. **{item['category']}** — {item['total_cases']:,} cases ({item.get('legal_category', 'NCRB')})")
        return {
            "answer": "\n".join(lines),
            "matched_states": [],
            "matched_category": None,
            "quick_links": [{"label": "Open Category Analysis", "to": "/categories"}],
            "follow_ups": [
                "How do we prevent Computer Related Offences?",
                "Which states have the highest cybercrime?",
            ],
        }

    if any(w in low for w in ["anomal", "spike", "unusual", "surge"]):
        anomalies = detect_anomalies(df)
        items = anomalies.get("anomalies", [])[:5]
        if not items:
            ans = "No statistically significant anomalies were flagged in the active dataset."
        else:
            lines = [f"Detected **{anomalies['total_anomalies']} anomalous spikes** in **{ds.name}**. Top findings:"]
            for a in items:
                lines.append(f"• **{a['state']}** ({a['year']}): {a['explanation']}")
            ans = "\n".join(lines)
        return {
            "answer": ans,
            "matched_states": [],
            "matched_category": None,
            "quick_links": [{"label": "Open Threat Intelligence", "to": "/intelligence"}],
            "follow_ups": ["Top 5 high-risk states?", "Show dataset summary"],
        }

    intel = generate_threat_intelligence(df)
    top_states = aggs["by_state"][:5]
    top_high_risk = intel.get("high_risk_states", [])[:5]

    # Default comprehensive live dataset summary (answers general "overview", "top states", "dataset", or open questions)
    state_lines = [
        f"{i}. **{s['state']}** — {s['total_cases']:,} cases"
        for i, s in enumerate(top_states, 1)
    ]
    risk_lines = [
        f"• **{r['state']}**: {r['risk_level']} ({r['risk_score']}/100)"
        for r in top_high_risk[:3]
    ]
    summary_text = (
        f"Based on the active dataset **{ds.name}** ({ds.row_count} rows, {ds.min_date} to {ds.max_date}):\n"
        f"• Total reported cases: **{aggs['total_cases']:,}** across **{len(available_states)} States/UTs**\n\n"
        "**Top 5 States by Reported Cases:**\n"
        + "\n".join(state_lines)
        + ("\n\n**Highest Risk Index States:**\n" + "\n".join(risk_lines) if risk_lines else "")
        + "\n\nAsk about any specific **state** (e.g., *Karnataka*, *Maharashtra*), **crime type** (*UPI fraud*, *cyber blackmailing*), **forecast**, or **how to report an incident** for a tailored answer!"
    )
    return {
        "answer": summary_text,
        "matched_states": [],
        "matched_category": None,
        "quick_links": [
            {"label": "India Risk Map", "to": "/map"},
            {"label": "AI Dashboard", "to": "/dashboard"},
        ],
        "follow_ups": [
            f"What are the problems & solutions for {top_states[0]['state']}?" if top_states else "Show categories",
            "How do I report a cybercrime fraud?",
            "Forecast Maharashtra for 6 months",
        ],
    }


def _build_gemini_context(ds: Any, df: pd.DataFrame, local_res: dict[str, Any]) -> str:
    aggs = compute_aggregations(df)
    top_states = ", ".join(
        f"{s['state']} ({s['total_cases']:,})" for s in aggs.get("by_state", [])[:5]
    )
    return (
        f"Active Dataset: {ds.name} ({ds.source_type}, {ds.row_count} rows, "
        f"{ds.min_date} to {ds.max_date}, frequency={ds.date_frequency})\n"
        f"Total Dataset Cases: {aggs['total_cases']:,}\n"
        f"Top 5 States: {top_states or 'N/A'}\n\n"
        f"Local ML & Knowledge Lookup for This Query:\n{local_res['answer']}"
    )


def _query_gemini(
    question: str,
    history: list[dict[str, str]] | None,
    live_context: str,
) -> str | None:
    api_key = settings.gemini_api_key.strip()
    if not api_key:
        return None

    model = (settings.gemini_model or "gemini-4-hydrogen").strip()
    if model.startswith(("gemini-2.5", "gemini-2.0", "gemini-1.5")):
        model = "gemini-4-hydrogen"

    recent_lines: list[str] = []
    for turn in (history or [])[-8:]:
        text = str(turn.get("text", "")).strip()
        if not text:
            continue
        speaker = "Assistant" if turn.get("role") == "assistant" else "User"
        recent_lines.append(f"{speaker}: {text}")

    if recent_lines and not recent_lines[-1].endswith(question):
        recent_lines.append(f"User: {question}")
    prompt_input = "\n\n".join(recent_lines) if recent_lines else question

    system_prompt = (
        "You are CyberForecast AI Assistant inside an Indian cybercrime intelligence, "
        "forecasting, and cybersecurity defense platform. Answer any question asked by the user "
        "clearly, accurately, and concisely. For Indian cybercrime emergencies or fraud, remind "
        "users about helpline 1930 and https://cybercrime.gov.in. When citing numbers from the "
        "active dataset, state risk scores, or ML forecasts, rely strictly on the provided "
        "LIVE_BACKEND_CONTEXT below and do not fabricate dataset statistics.\n\n"
        f"LIVE_BACKEND_CONTEXT:\n{live_context}"
    )

    try:
        client = genai.Client(api_key=api_key)
        interaction = client.interactions.create(
            model=model,
            system_instruction=system_prompt,
            input=prompt_input,
            generation_config={"max_output_tokens": 700, "thinking_level": "minimal"},
            store=False,
            timeout=20.0,
        )
        text = str(getattr(interaction, "output_text", None) or "").strip()
        return text or None
    except Exception:
        return None


def answer_user_question(
    ds: Any,
    df: pd.DataFrame,
    question: str,
    history: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    local_res = _local_grounded_answer(ds=ds, df=df, question=question, history=history)
    if settings.gemini_api_key.strip():
        live_context = _build_gemini_context(ds=ds, df=df, local_res=local_res)
        gemini_text = _query_gemini(question=question, history=history, live_context=live_context)
        if gemini_text:
            return {
                **local_res,
                "answer": gemini_text,
                "ai_provider": f"Gemini ({settings.gemini_model}) + Local ML",
                "gemini_enabled": True,
            }

    return {
        **local_res,
        "ai_provider": "Local ML (RF / XGBoost) + Dataset Engine",
        "gemini_enabled": False,
    }
