"""Passwords, sessions, role guards, notifications and audit helpers."""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import smtplib
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any
from uuid import uuid4

from fastapi import Depends, HTTPException, Request, Response

from . import config
from .store import store


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def uid() -> str:
    return uuid4().hex[:16]


# ------------------------------------------------------------------ passwords
def password_hash(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return "scrypt$" + salt.hex() + "$" + digest.hex()


def password_matches(password: str, encoded: str) -> bool:
    try:
        scheme, salt_hex, digest_hex = encoded.split("$", 2)
        if scheme != "scrypt":
            return False
        digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), n=2**14, r=8, p=1)
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def check_password_strength(password: str) -> None:
    if len(password) < 8 or len(password) > 128:
        raise HTTPException(400, "Use a password of 8 to 128 characters")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise HTTPException(400, "Your password needs at least one letter and one number")


def normal_email(email: str) -> str:
    value = (email or "").strip().casefold()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
        raise HTTPException(400, "Enter a valid email address")
    return value


# ---------------------------------------------------------------- short codes
def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def issue_code(user: dict, field: str, minutes: int = 15) -> str:
    code = f"{secrets.randbelow(1_000_000):06d}"
    user[field] = {"hash": digest(code), "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat(),
                   "tries": 0}
    return code


def code_valid(user: dict, field: str, code: str) -> bool:
    entry = user.get(field)
    if not entry or entry.get("expires_at", "") < now_iso() or entry.get("tries", 0) >= 5:
        return False
    entry["tries"] = entry.get("tries", 0) + 1
    ok = hmac.compare_digest(entry["hash"], digest(str(code).strip()))
    if ok:
        user[field] = None
    return ok


# ---------------------------------------------------------------------- email
def email_configured() -> bool:
    import os
    return bool(os.getenv("SMTP_HOST") and os.getenv("SMTP_FROM"))


def send_email(to: str, subject: str, body: str) -> bool:
    import os
    host, sender = os.getenv("SMTP_HOST", "").strip(), os.getenv("SMTP_FROM", "").strip()
    if not host or not sender:
        return False
    port = int(os.getenv("SMTP_PORT", "587"))
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = sender, to, subject
    msg.set_content(body)
    timeout = float(os.getenv("SMTP_TIMEOUT", "15"))

    def login(smtp):
        if os.getenv("SMTP_USERNAME"):
            smtp.login(os.getenv("SMTP_USERNAME", ""), os.getenv("SMTP_PASSWORD", ""))

    try:
        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=timeout) as smtp:
                login(smtp); smtp.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=timeout) as smtp:
                smtp.ehlo()
                if os.getenv("SMTP_STARTTLS", "true").lower() in ("1", "true", "yes", "on"):
                    smtp.starttls(); smtp.ehlo()
                login(smtp); smtp.send_message(msg)
    except (OSError, smtplib.SMTPException) as exc:
        raise HTTPException(502, "The email provider could not deliver the message. Check the SMTP settings.") from exc
    return True


# ------------------------------------------------------------------- sessions
def create_session(db: dict, user: dict, response: Response, remember: bool = False) -> None:
    token = secrets.token_urlsafe(36)
    now = datetime.now(timezone.utc)
    lifetime = timedelta(days=config.SESSION_DAYS_REMEMBER) if remember else timedelta(hours=config.SESSION_HOURS_DEFAULT)
    db["sessions"] = [s for s in db["sessions"] if s["expires_at"] > now.isoformat()]
    db["sessions"].append({"id": uid(), "user_id": user["id"], "token_hash": digest(token), "created_at": now.isoformat(),
                           "expires_at": (now + lifetime).isoformat(), "remember": remember})
    user["last_login_at"] = now.isoformat()
    response.set_cookie(config.COOKIE_NAME, token, httponly=True, secure=config.COOKIE_SECURE, samesite="lax",
                        max_age=int(lifetime.total_seconds()) if remember else None, path="/")


def drop_user_sessions(db: dict, user_id: str) -> None:
    db["sessions"] = [s for s in db["sessions"] if s["user_id"] != user_id]


def _user_from_request(request: Request) -> dict | None:
    token = request.cookies.get(config.COOKIE_NAME)
    if not token:
        return None
    d = digest(token)
    now = now_iso()
    session = next((s for s in store.data["sessions"] if hmac.compare_digest(s["token_hash"], d) and s["expires_at"] > now), None)
    if not session:
        return None
    user = store.find("users", id=session["user_id"])
    return user if user and user.get("status") == "active" else None


def user_for_token(token: str | None) -> dict | None:
    """Resolve a session cookie value (used by WebSocket connections, which have no Request object)."""
    if not token:
        return None
    d, now = digest(token), now_iso()
    session = next((s for s in store.data["sessions"] if hmac.compare_digest(s["token_hash"], d) and s["expires_at"] > now), None)
    user = store.find("users", id=session["user_id"]) if session else None
    return user if user and user.get("status") == "active" else None


def optional_user(request: Request) -> dict | None:
    return _user_from_request(request)


def current_user(request: Request) -> dict:
    user = _user_from_request(request)
    if not user:
        raise HTTPException(401, "Sign in to continue")
    request.state.user = user
    return user


def require(*roles: str):
    """Dependency factory: the signed-in user must have one of the roles."""
    def dep(user: dict = Depends(current_user)) -> dict:
        if roles and user["role"] not in roles:
            if user["role"] == "guest":
                raise HTTPException(403, "Create a free account to use this feature")
            raise HTTPException(403, "This action is not available for your account role")
        return user
    return dep


def member(user: dict = Depends(current_user)) -> dict:
    """Any signed-in user except guests."""
    if user["role"] == "guest":
        raise HTTPException(403, "Create a free account to use this feature")
    return user


# -------------------------------------------------------------- rate limiting
_attempts: dict[str, deque] = defaultdict(deque)


def rate_limit(key: str, limit: int = 8, window: int = 300) -> None:
    q = _attempts[key]
    t = time.time()
    while q and q[0] < t - window:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(429, "Too many attempts. Please wait a few minutes and try again.")
    q.append(t)


# ------------------------------------------------------- notifications / audit
def notify(db: dict, user_id: str | None, title: str, body: str, kind: str = "info", link: str = "") -> None:
    if not user_id:
        return
    db["notifications"].insert(0, {"id": uid(), "user_id": user_id, "title": title[:120], "body": body[:400], "kind": kind,
                                   "link": link, "read": False, "created_at": now_iso()})
    del db["notifications"][3000:]


def audit(db: dict, action: str, actor: dict | None = None, subject: str = "") -> None:
    db["audit_log"].append({"id": uid(), "action": action, "actor": (actor or {}).get("email", "system"), "subject": subject,
                            "time": now_iso()})
    del db["audit_log"][:-2000]


def client_key(request: Request, extra: str = "") -> str:
    return f"{request.client.host if request.client else 'x'}:{extra}"
