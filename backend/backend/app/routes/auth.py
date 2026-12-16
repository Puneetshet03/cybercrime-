from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.db import get_db
from app.database.models import UserLoginLog
from app.services.auth_audit import (
    record_login_log,
    validate_email_address,
    verify_google_and_firebase_account,
)

router = APIRouter(prefix="/api/auth", tags=["Auth & Audit"])


class EmailCheckRequest(BaseModel):
    email: str


class VerifyLoginRequest(BaseModel):
    email: str
    firebase_uid: str | None = None
    display_name: str | None = None
    auth_provider: str = "password"
    event_type: str = "login"
    email_verified: bool = False
    id_token: str | None = None
    google_access_token: str | None = None
    client_error: str | None = None


def _serialize_log(row: UserLoginLog) -> dict:
    return {
        "id": row.id,
        "firebase_uid": row.firebase_uid,
        "email": row.email,
        "display_name": row.display_name,
        "auth_provider": row.auth_provider,
        "event_type": row.event_type,
        "email_verified": row.email_verified,
        "is_google_valid": row.is_google_valid,
        "validation_status": row.validation_status,
        "validation_notes": row.validation_notes,
        "ip_address": row.ip_address,
        "logged_in_at": row.logged_in_at.isoformat() if row.logged_in_at else None,
    }


@router.post("/check-email")
def check_email(payload: EmailCheckRequest):
    is_valid, reason, is_google_domain = validate_email_address(payload.email)
    return {
        "valid": is_valid,
        "is_google_domain": is_google_domain,
        "message": reason,
    }


@router.post("/verify-login")
def verify_and_log_login(
    payload: VerifyLoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    ip_addr = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")

    if payload.event_type == "login_failed":
        row = record_login_log(
            db,
            email=payload.email,
            firebase_uid=payload.firebase_uid,
            display_name=payload.display_name,
            auth_provider=payload.auth_provider,
            event_type="login_failed",
            email_verified=False,
            is_google_valid=False,
            validation_status="rejected",
            validation_notes=payload.client_error or "Login attempt rejected.",
            ip_address=ip_addr,
            user_agent=user_agent,
        )
        return {"recorded": True, "is_valid": False, "log": _serialize_log(row)}

    verification = verify_google_and_firebase_account(
        email=payload.email,
        provider=payload.auth_provider,
        email_verified_claim=payload.email_verified,
        id_token=payload.id_token,
        google_access_token=payload.google_access_token,
    )

    row = record_login_log(
        db,
        email=payload.email,
        firebase_uid=payload.firebase_uid,
        display_name=payload.display_name,
        auth_provider=payload.auth_provider,
        event_type=payload.event_type,
        email_verified=verification["email_verified"],
        is_google_valid=verification["is_google_valid"],
        validation_status=verification["status"],
        validation_notes=verification["notes"],
        ip_address=ip_addr,
        user_agent=user_agent,
    )

    if not verification["is_valid"]:
        raise HTTPException(status_code=403, detail=verification["notes"])

    return {
        "recorded": True,
        "is_valid": True,
        "is_google_valid": verification["is_google_valid"],
        "email_verified": verification["email_verified"],
        "validation_status": verification["status"],
        "message": verification["notes"],
        "log": _serialize_log(row),
    }


@router.get("/login-logs")
def list_login_logs(
    email: str | None = Query(default=None),
    uid: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(UserLoginLog)
    if email:
        query = query.filter(UserLoginLog.email == email.strip().lower())
    if uid:
        query = query.filter(UserLoginLog.firebase_uid == uid.strip())
    rows = query.order_by(UserLoginLog.id.desc()).limit(limit).all()
    return {
        "count": len(rows),
        "logs": [_serialize_log(r) for r in rows],
    }
