from __future__ import annotations

from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from app.config import settings
from app.database import db as db_mod
from app.main import app


def _make_client(tmp_path: Path, monkeypatch):
    test_engine = create_engine(
        f"sqlite:///{(tmp_path / 'test_auth.db').as_posix()}",
        connect_args={"check_same_thread": False},
    )
    TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    monkeypatch.setattr(db_mod, "engine", test_engine)
    monkeypatch.setattr(db_mod, "SessionLocal", TestSessionLocal)
    monkeypatch.setattr(settings, "logs_dir", tmp_path / "logs")
    monkeypatch.setattr(settings, "firebase_web_api_key", "")
    settings.logs_dir.mkdir(parents=True, exist_ok=True)

    def override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[db_mod.get_db] = override_get_db
    return test_engine


def test_email_domain_validation_catches_typos_and_disposable(tmp_path: Path, monkeypatch):
    engine = _make_client(tmp_path, monkeypatch)
    try:
        with TestClient(app) as client:
            ok = client.post("/api/auth/check-email", json={"email": "analyst@gmail.com"})
            assert ok.status_code == 200
            assert ok.json()["valid"] is True
            assert ok.json()["is_google_domain"] is True

            typo = client.post("/api/auth/check-email", json={"email": "user@gamil.com"})
            assert typo.status_code == 200
            assert typo.json()["valid"] is False
            assert "gmail.com" in typo.json()["message"]

            disposable = client.post("/api/auth/check-email", json={"email": "temp@tempmail.com"})
            assert disposable.status_code == 200
            assert disposable.json()["valid"] is False
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_google_login_verification_and_audit_logging(tmp_path: Path, monkeypatch):
    engine = _make_client(tmp_path, monkeypatch)

    class _MockResponse:
        def __init__(self, status_code: int, body: dict):
            self.status_code = status_code
            self._body = body

        def json(self):
            return self._body

    def _mock_google_get(url: str, params=None, timeout=6.0):
        token = (params or {}).get("access_token")
        if token == "valid-google-token":
            return _MockResponse(
                200,
                {"email": "verified.user@gmail.com", "email_verified": "true"},
            )
        if token == "unverified-google-token":
            return _MockResponse(
                200,
                {"email": "fake.user@gmail.com", "email_verified": "false"},
            )
        return _MockResponse(400, {"error_description": "Invalid Value"})

    monkeypatch.setattr("app.services.auth_audit.httpx.get", _mock_google_get)

    try:
        with TestClient(app) as client:
            good = client.post(
                "/api/auth/verify-login",
                json={
                    "email": "verified.user@gmail.com",
                    "firebase_uid": "uid-good-1",
                    "display_name": "Verified Analyst",
                    "auth_provider": "google.com",
                    "event_type": "login",
                    "email_verified": True,
                    "google_access_token": "valid-google-token",
                },
            )
            assert good.status_code == 200
            good_json = good.json()
            assert good_json["is_valid"] is True
            assert good_json["is_google_valid"] is True
            assert good_json["validation_status"] == "verified"

            bad = client.post(
                "/api/auth/verify-login",
                json={
                    "email": "fake.user@gmail.com",
                    "firebase_uid": "uid-bad-2",
                    "display_name": "Fake User",
                    "auth_provider": "google.com",
                    "event_type": "login",
                    "email_verified": False,
                    "google_access_token": "unverified-google-token",
                },
            )
            assert bad.status_code == 403

            failed = client.post(
                "/api/auth/verify-login",
                json={
                    "email": "wrong.pass@gmail.com",
                    "auth_provider": "password",
                    "event_type": "login_failed",
                    "email_verified": False,
                    "client_error": "Invalid email or password.",
                },
            )
            assert failed.status_code == 200
            assert failed.json()["recorded"] is True

            logs_resp = client.get("/api/auth/login-logs")
            assert logs_resp.status_code == 200
            logs_data = logs_resp.json()
            assert logs_data["count"] == 3
            statuses = [entry["validation_status"] for entry in logs_data["logs"]]
            assert statuses == ["rejected", "rejected", "verified"]

            assert (settings.logs_dir / "user_logins.log").exists()
            assert (settings.logs_dir / "user_logins.csv").exists()
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
