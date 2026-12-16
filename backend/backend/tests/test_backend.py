from __future__ import annotations

from io import BytesIO
from pathlib import Path
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.anomaly_detector import detect_anomalies
from app.services.data_processor import generate_synthetic_sample_dataset, process_dataframe
from app.services.risk_engine import compute_risk_score
from app.ml.train_model import train_forecasting_models
from app.ml.predict import generate_model_forecast, load_saved_model
from app.utils.report_generator import generate_csv_bytes, generate_pdf_report


@pytest.fixture(scope="module")
def sample_df(tmp_path_factory) -> pd.DataFrame:
    tmp_dir = tmp_path_factory.mktemp("data")
    csv_path = generate_synthetic_sample_dataset(tmp_dir / "sample.csv")
    raw = pd.read_csv(csv_path)
    processed, _ = process_dataframe(raw)
    return processed


def test_dataset_processing_preserves_rows_and_reports_quality(sample_df: pd.DataFrame):
    assert not sample_df.empty
    assert {"state", "category", "year", "month", "cases_count", "financial_loss"}.issubset(
        sample_df.columns
    )


def test_model_training_and_prediction(sample_df: pd.DataFrame, tmp_path: Path):
    summary = train_forecasting_models(sample_df, tmp_path, dataset_id="test")
    assert summary["best_model"] in {"Random Forest", "XGBoost"}
    rf_info = summary["models"]["Random Forest"]
    assert rf_info["mae"] >= 0
    assert rf_info["rmse"] >= 0

    artifact = load_saved_model(Path(rf_info["model_path"]))
    preds = generate_model_forecast(
        artifact=artifact,
        state="Karnataka",
        category="UPI Fraud",
        horizon_steps=3,
        frequency="monthly",
        start_year=2024,
        start_month=12,
    )
    assert len(preds) == 3
    assert all(p["predicted_cases"] >= 0 for p in preds)


def test_risk_scoring_range_and_explanation(sample_df: pd.DataFrame):
    res = compute_risk_score(sample_df, state="Karnataka", category="UPI Fraud", anomaly_count=1)
    assert 0 <= res["risk_score"] <= 100
    assert res["risk_level"] in {"Low", "Medium", "High", "Critical"}
    assert "Karnataka" in res["explanation"]


def test_anomaly_detection(sample_df: pd.DataFrame):
    res = detect_anomalies(sample_df)
    assert res["total_anomalies"] >= 1
    assert len(res["anomalies"]) >= 1


def test_report_generation(sample_df: pd.DataFrame):
    csv_bytes = generate_csv_bytes(sample_df.head(10))
    assert b"state,category" in csv_bytes

    pdf_bytes = generate_pdf_report(
        title="Test Report & Summary",
        dataset_meta={"name": "Sample & Official", "source_type": "Synthetic & NCRB", "row_count": len(sample_df)},
        aggregations={
            "total_cases": int(sample_df["cases_count"].sum()),
            "by_state": [{"state": "Jammu & Kashmir", "total_cases": 100, "total_loss": 50000.0}],
            "by_category": [{"category": "Breach of Confidentiality & Privacy", "total_cases": 100, "total_loss": 50000.0}],
        },
        forecast_summary=[
            {
                "state": "Jammu & Kashmir",
                "category": "Breach of Confidentiality & Privacy",
                "forecast_period": "6 months",
                "predicted_cases": 120,
                "model_name": "Random Forest & XGBoost",
            }
        ],
    )
    assert pdf_bytes.startswith(b"%PDF")


def test_api_endpoints_end_to_end(tmp_path: Path, monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.config import settings
    from app.database import db as db_mod

    test_engine = create_engine(
        f"sqlite:///{(tmp_path / 'test_api.db').as_posix()}",
        connect_args={"check_same_thread": False},
    )
    TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    monkeypatch.setattr(db_mod, "engine", test_engine)
    monkeypatch.setattr(db_mod, "SessionLocal", TestSessionLocal)
    monkeypatch.setattr(settings, "datasets_dir", tmp_path / "datasets")
    monkeypatch.setattr(settings, "trained_models_dir", tmp_path / "trained_models")
    settings.datasets_dir.mkdir(parents=True, exist_ok=True)
    settings.trained_models_dir.mkdir(parents=True, exist_ok=True)

    def override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[db_mod.get_db] = override_get_db
    try:
        with TestClient(app) as client:
            assert client.get("/").status_code == 200
            assert client.get("/api/dashboard").status_code == 200
            assert client.get("/api/states").status_code == 200
            assert client.get("/api/categories").status_code == 200
            assert client.get("/api/dataset/preview").status_code == 200
            assert client.get("/api/forecast?state=Karnataka&category=UPI%20Fraud").status_code == 200
            assert client.get("/api/risk/Karnataka").status_code == 200
            assert client.get("/api/risk-map").status_code == 200
            assert client.get("/api/intelligence").status_code == 200
            assert client.get("/api/recommendations?category=Phishing").status_code == 200

            pred_resp = client.post(
                "/api/predict",
                json={
                    "state": "Karnataka",
                    "category": "Breach of Confidentiality & Privacy",
                    "months": 6,
                    "historical_cases": [1200, 1290, 1480, 1660],
                },
            )
            assert pred_resp.status_code == 200
            data = pred_resp.json()
            assert data["state"] == "Karnataka"
            assert 0 <= data["risk_score"] <= 100
            assert len(data["historical_series"]) == 4

            # Upload CSV test
            csv_content = (
                "date,state,category,cases_count,financial_loss\n"
                "2024-01-01,Karnataka,Phishing,25,100000\n"
                "2024-02-01,Karnataka,Phishing,30,120000\n"
                "2024-03-01,Karnataka,Phishing,28,110000\n"
                "2024-04-01,Karnataka,Phishing,35,140000\n"
                "2024-05-01,Karnataka,Phishing,40,160000\n"
                "2024-06-01,Karnataka,Phishing,38,150000\n"
                "2024-07-01,Karnataka,Phishing,42,170000\n"
                "2024-08-01,Karnataka,Phishing,45,180000\n"
                "2024-09-01,Karnataka,Phishing,48,190000\n"
                "2024-10-01,Karnataka,Phishing,50,200000\n"
            ).encode("utf-8")
            up_resp = client.post(
                "/api/dataset/upload",
                files={"file": ("pytest_upload_sample.csv", BytesIO(csv_content), "text/csv")},
                data={"source_type": "NCRB"},
            )
            assert up_resp.status_code == 200
            assert up_resp.json()["source_type"] == "NCRB"

            dash_after = client.get("/api/dashboard").json()
            assert dash_after["dataset_info"]["name"] == "pytest_upload_sample.csv"
            assert dash_after["summary"]["total_cases"] == 381
            assert dash_after["top_categories"][0]["category"] == "Phishing"

            # Upload generic single-sheet Excel without ML_Ready_State_Year sheet
            xlsx_buf = BytesIO()
            pd.DataFrame(
                {
                    "State": ["Delhi", "Delhi", "Goa", "Goa"],
                    "Year": [2023, 2024, 2023, 2024],
                    "Cases": [500, 650, 120, 150],
                }
            ).to_excel(xlsx_buf, sheet_name="CustomSheet", index=False)
            xlsx_buf.seek(0)
            up_xlsx = client.post(
                "/api/dataset/upload",
                files={"file": ("custom_user_data.xlsx", xlsx_buf, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
                data={"source_type": "Custom"},
            )
            assert up_xlsx.status_code == 200
            dash_xlsx = client.get("/api/dashboard").json()
            assert dash_xlsx["dataset_info"]["name"] == "custom_user_data.xlsx"
            assert dash_xlsx["summary"]["total_cases"] == 1420
            assert dash_xlsx["top_categories"][0]["category"] == "All Cybercrimes (NCRB)"
            assert client.get("/api/risk-map").json()["states"][0]["state"] in {"Delhi", "Goa"}

            assert client.get("/api/reports/csv").status_code == 200
            assert client.get("/api/reports/pdf").status_code == 200

            chat_state = client.post(
                "/api/chat",
                json={"question": "What are the problems and forecast for Delhi over 6 months?"},
            )
            assert chat_state.status_code == 200
            chat_data = chat_state.json()
            assert "Delhi" in chat_data["answer"]
            assert "Delhi" in chat_data["matched_states"]

            chat_fraud = client.post(
                "/api/chat",
                json={"question": "How do I stop and report UPI fraud?"},
            )
            assert chat_fraud.status_code == 200
            fraud_json = chat_fraud.json()
            assert "1930" in fraud_json["answer"]
            assert fraud_json["gemini_enabled"] is False

            # Mock Gemini Interactions API call via official google-genai SDK
            class _FakeInteraction:
                output_text = "Verified Gemini + Dataset Answer for Delhi cybercrime."

            class _FakeInteractions:
                def create(self, **kwargs):
                    assert kwargs["model"] == "gemini-4-hydrogen"
                    assert "Delhi" in kwargs["system_instruction"]
                    return _FakeInteraction()

            class _FakeGenAIClient:
                def __init__(self, api_key: str):
                    assert api_key == "test-gemini-key"
                    self.interactions = _FakeInteractions()

            monkeypatch.setattr(settings, "gemini_api_key", "test-gemini-key")
            monkeypatch.setattr("app.services.chatbot.genai.Client", _FakeGenAIClient)
            chat_gemini = client.post(
                "/api/chat",
                json={"question": "Explain ransomware and Delhi risk."},
            )
            assert chat_gemini.status_code == 200
            g_json = chat_gemini.json()
            assert g_json["gemini_enabled"] is True
            assert "Gemini" in g_json["ai_provider"]
            assert "Verified Gemini + Dataset Answer" in g_json["answer"]
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()
