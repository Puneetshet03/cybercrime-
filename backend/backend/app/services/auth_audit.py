from __future__ import annotations

import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.database.models import UserLoginLog

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

COMMON_DOMAIN_TYPOS: dict[str, str] = {
    "gamil.com": "gmail.com",
    "gmial.com": "gmail.com",
    "gnail.com": "gmail.com",
    "gmal.com": "gmail.com",
    "gmaill.com": "gmail.com",
    "gmail.co": "gmail.com",
    "gmail.con": "gmail.com",
    "googlemail.co": "googlemail.com",
    "yaho.com": "yahoo.com",
    "yahoo.con": "yahoo.com",
    "outlok.com": "outlook.com",
    "hotmal.com": "hotmail.com",
}

DISPOSABLE_OR_FAKE_DOMAINS: set[str] = {
    "test.com",
    "example.com",
    "invalid.com",
    "mailinator.com",
    "tempmail.com",
    "10minutemail.com",
    "guerrillamail.com",
    "yopmail.com",
    "fakeinbox.com",
    "trashmail.com",
    "sharklasers.com",
}

GOOGLE_MAIL_DOMAINS: set[str] = {"gmail.com", "googlemail.com"}


def validate_email_address(email: str) -> tuple[bool, str, bool]:
    """Validate email syntax, detect typos/disposable domains, and note Google domain."""
    clean = (email or "").strip().lower()
    if not clean or not EMAIL_RE.match(clean):
        return False, "Please enter a valid email address.", False

    domain = clean.rsplit("@", 1)[-1]
    if domain in COMMON_DOMAIN_TYPOS:
        suggested = COMMON_DOMAIN_TYPOS[domain]
        return False, f"Invalid email domain '@{domain}'. Did you mean '@{suggested}'?", False

    if domain in DISPOSABLE_OR_FAKE_DOMAINS:
        return False, f"Disposable or test email domain '@{domain}' is not allowed.", False

    return True, "Email syntax and domain check passed.", domain in GOOGLE_MAIL_DOMAINS


def verify_google_and_firebase_account(
    *,
    email: str,
    provider: str,
    email_verified_claim: bool,
    id_token: str | None = None,
    google_access_token: str | None = None,
) -> dict[str, Any]:
    """Verify whether the Google / Firebase account is genuine, active, and verified."""
    clean_email = (email or "").strip().lower()
    ok_email, email_note, is_google_domain = validate_email_address(clean_email)
    if not ok_email:
        return {
            "is_valid": False,
            "is_google_valid": False,
            "email_verified": False,
            "status": "rejected",
            "notes": email_note,
        }

    verified = bool(email_verified_claim)
    notes: list[str] = [email_note]
    is_google_provider = provider == "google.com"

    # 1. Verify Google OAuth access token directly with Google's tokeninfo endpoint when available.
    if google_access_token:
        try:
            resp = httpx.get(
                "https://www.googleapis.com/oauth2/v3/tokeninfo",
                params={"access_token": google_access_token},
                timeout=6.0,
            )
            if resp.status_code != 200:
                return {
                    "is_valid": False,
                    "is_google_valid": False,
                    "email_verified": False,
                    "status": "rejected",
                    "notes": "Google rejected the OAuth token — please sign in with a valid Google account.",
                }
            gdata = resp.json()
            token_email = str(gdata.get("email") or "").strip().lower()
            token_verified = str(gdata.get("email_verified") or "").lower() == "true"
            if token_email and token_email != clean_email:
                return {
                    "is_valid": False,
                    "is_google_valid": False,
                    "email_verified": False,
                    "status": "rejected",
                    "notes": "Google account email mismatch detected.",
                }
            if not token_verified:
                return {
                    "is_valid": False,
                    "is_google_valid": False,
                    "email_verified": False,
                    "status": "rejected",
                    "notes": "Google account email is not verified by Google.",
                }
            verified = True
            is_google_provider = True
            notes.append("Verified live with Google OAuth tokeninfo.")
        except httpx.HTTPError:
            notes.append("Google OAuth live check skipped (network unreachable).")

    # 2. Verify Firebase ID token via Google Identity Toolkit when key + token are present.
    api_key = settings.resolved_firebase_api_key
    if id_token and api_key:
        try:
            resp = httpx.post(
                f"https://identitytoolkit.googleapis.com/v1/accounts:lookup?key={api_key}",
                json={"idToken": id_token},
                timeout=6.0,
            )
            if resp.status_code != 200:
                err_msg = ""
                try:
                    err_msg = str(resp.json().get("error", {}).get("message") or "")
                except Exception:
                    err_msg = ""
                return {
                    "is_valid": False,
                    "is_google_valid": False,
                    "email_verified": False,
                    "status": "rejected",
                    "notes": f"Firebase account verification failed ({err_msg or resp.status_code}).",
                }
            users = resp.json().get("users") or []
            if not users:
                return {
                    "is_valid": False,
                    "is_google_valid": False,
                    "email_verified": False,
                    "status": "rejected",
                    "notes": "No active Firebase/Google account record found for this session.",
                }
            fb_user = users[0]
            if fb_user.get("disabled"):
                return {
                    "is_valid": False,
                    "is_google_valid": False,
                    "email_verified": False,
                    "status": "rejected",
                    "notes": "This user account has been disabled.",
                }
            fb_email = str(fb_user.get("email") or "").strip().lower()
            if fb_email and fb_email != clean_email:
                return {
                    "is_valid": False,
                    "is_google_valid": False,
                    "email_verified": False,
                    "status": "rejected",
                    "notes": "Firebase session email does not match submitted account.",
                }
            verified = bool(fb_user.get("emailVerified", verified))
            providers = {
                str(p.get("providerId") or "")
                for p in (fb_user.get("providerUserInfo") or [])
                if isinstance(p, dict)
            }
            if is_google_provider and "google.com" not in providers:
                return {
                    "is_valid": False,
                    "is_google_valid": False,
                    "email_verified": verified,
                    "status": "rejected",
                    "notes": "Account is not linked to a valid Google identity provider.",
                }
            notes.append("Firebase Identity Toolkit account lookup verified.")
        except httpx.HTTPError:
            notes.append("Firebase live lookup skipped (network unreachable).")

    if is_google_provider and not verified:
        return {
            "is_valid": False,
            "is_google_valid": False,
            "email_verified": False,
            "status": "rejected",
            "notes": "Google account must have a verified email address to sign in.",
        }

    is_google_valid = bool(verified and (is_google_provider or is_google_domain))
    status = "verified" if verified else "unverified"
    if not verified:
        notes.append("Email not yet verified via verification link.")

    return {
        "is_valid": True,
        "is_google_valid": is_google_valid,
        "email_verified": verified,
        "status": status,
        "notes": " ".join(notes),
    }


def _append_file_audit(entry: UserLoginLog) -> None:
    """Write login activity to readable .log and .csv audit files on disk."""
    settings.logs_dir.mkdir(parents=True, exist_ok=True)
    ts = (entry.logged_in_at or datetime.now(timezone.utc)).isoformat()

    log_path: Path = settings.logs_dir / "user_logins.log"
    payload = {
        "id": entry.id,
        "timestamp": ts,
        "event_type": entry.event_type,
        "validation_status": entry.validation_status,
        "email": entry.email,
        "display_name": entry.display_name,
        "firebase_uid": entry.firebase_uid,
        "auth_provider": entry.auth_provider,
        "email_verified": entry.email_verified,
        "is_google_valid": entry.is_google_valid,
        "ip_address": entry.ip_address,
        "notes": entry.validation_notes,
    }
    with log_path.open("a", encoding="utf-8") as fp:
        fp.write(json.dumps(payload, ensure_ascii=False) + "\n")

    csv_path: Path = settings.logs_dir / "user_logins.csv"
    write_header = not csv_path.exists()
    with csv_path.open("a", newline="", encoding="utf-8") as fp:
        writer = csv.writer(fp)
        if write_header:
            writer.writerow(
                [
                    "id",
                    "logged_in_at",
                    "event_type",
                    "validation_status",
                    "email",
                    "display_name",
                    "firebase_uid",
                    "auth_provider",
                    "email_verified",
                    "is_google_valid",
                    "ip_address",
                    "validation_notes",
                ]
            )
        writer.writerow(
            [
                entry.id,
                ts,
                entry.event_type,
                entry.validation_status,
                entry.email,
                entry.display_name or "",
                entry.firebase_uid or "",
                entry.auth_provider,
                entry.email_verified,
                entry.is_google_valid,
                entry.ip_address or "",
                entry.validation_notes or "",
            ]
        )


def record_login_log(
    db: Session,
    *,
    email: str,
    firebase_uid: str | None = None,
    display_name: str | None = None,
    auth_provider: str = "password",
    event_type: str = "login",
    email_verified: bool = False,
    is_google_valid: bool = False,
    validation_status: str = "verified",
    validation_notes: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> UserLoginLog:
    row = UserLoginLog(
        firebase_uid=firebase_uid,
        email=(email or "").strip().lower(),
        display_name=display_name,
        auth_provider=auth_provider,
        event_type=event_type,
        email_verified=email_verified,
        is_google_valid=is_google_valid,
        validation_status=validation_status,
        validation_notes=validation_notes,
        ip_address=ip_address,
        user_agent=(user_agent or "")[:255] or None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    _append_file_audit(row)
    return row
