"""Account lifecycle: sign up, verify, sign in/out, guest access, password reset, deactivation."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .. import config
from ..security import (audit, check_password_strength, code_valid, create_session, current_user, digest, drop_user_sessions, email_configured,
                        issue_code, normal_email, now_iso, optional_user, password_hash, password_matches, rate_limit, send_email, uid)
from ..seed import _profile
from ..store import store
from ..utils import safe_user

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=128)
    role: str = "job seeker"
    company: str = ""
    title: str = ""


class VerifyIn(BaseModel):
    email: str
    code: str = Field(min_length=6, max_length=6)


class LoginIn(BaseModel):
    email: str
    password: str
    remember: bool = False


class ResetIn(BaseModel):
    email: str
    code: str = Field(min_length=6, max_length=6)
    password: str


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str


def _deliver(user: dict, subject: str, body: str, code: str) -> dict:
    """Send the code by email, or expose it as a preview in development when SMTP isn't configured."""
    extra: dict = {}
    if email_configured():
        send_email(user["email"], subject, body)
    elif config.IS_PROD:
        raise HTTPException(503, "Email delivery is not configured")
    else:
        extra["preview_code"] = code
        print(f"[career-navigator] {subject} for {user['email']}: {code}")
    return extra


def _counts(user: dict) -> dict:
    uid_ = user["id"]
    unread_n = sum(1 for n in store.data["notifications"] if n["user_id"] == uid_ and not n["read"])
    unread_m = 0
    for t in store.data["threads"]:
        if uid_ in t["member_ids"]:
            last = t.get("last_read", {}).get(uid_, "")
            unread_m += sum(1 for m in store.data["messages"] if m["thread_id"] == t["id"] and m["sender_id"] != uid_ and m["created_at"] > last)
    return {"notifications": unread_n, "messages": unread_m}


@router.post("/register")
def register(body: RegisterIn, request: Request):
    rate_limit("register:" + (request.client.host if request.client else "x"), 10, 600)
    email = normal_email(body.email)
    if body.role not in config.SIGNUP_ROLES:
        raise HTTPException(400, "Choose job seeker, recruiter or mentor")
    check_password_strength(body.password)
    name = body.name.strip()
    if body.role == "recruiter" and len(body.company.strip()) < 2:
        raise HTTPException(400, "Enter your company name")
    with store.tx() as db:
        existing = store.find("users", email=email)
        if existing and existing.get("verified"):
            raise HTTPException(409, "An account with this email already exists. Sign in instead.")
        extra = {}
        if body.role == "recruiter":
            extra = {"company": body.company.strip()[:120]}
        elif body.role == "mentor":
            extra = {"title": body.title.strip()[:100], "headline": body.title.strip()[:100]}
        if existing:
            user = existing
            user.update({"name": name, "role": body.role, "password_hash": password_hash(body.password), "status": "active", "verified": False,
                         "profile": _profile(body.role, name, email, **extra)})
        else:
            user = {"id": uid(), "name": name, "email": email, "role": body.role, "password_hash": password_hash(body.password), "verified": False,
                    "status": "active", "demo": False, "seed": False, "guest": False, "profile": _profile(body.role, name, email, **extra),
                    "preferences": {"language": "English", "theme": "dark", "email_notifications": True, "push_notifications": True, "sms_notifications": False},
                    "created_at": now_iso(), "last_login_at": None}
            db["users"].append(user)
        code = issue_code(user, "verification_code")
        result = {"message": "We sent a 6-digit verification code to your email.", "email": email,
                  **_deliver(user, "Verify your Career Navigator account", f"Your Career Navigator verification code is {code}. It expires in 15 minutes.", code)}
        audit(db, "Account registered", user)
    return result


@router.post("/verify")
def verify(body: VerifyIn, response: Response, request: Request):
    rate_limit("verify:" + normal_email(body.email), 10, 600)
    with store.tx() as db:
        user = store.find("users", email=normal_email(body.email))
        if not user or not code_valid(user, "verification_code", body.code):
            raise HTTPException(400, "That code is invalid or expired. Request a new one.")
        user["verified"] = True
        create_session(db, user, response, remember=False)
        audit(db, "Account verified", user)
        from ..security import notify
        notify(db, user["id"], "Welcome to Career Navigator 🎉", "Complete your profile to get better matches and recommendations.", "info", "profile")
        return {"user": safe_user(user), "counts": _counts(user)}


@router.post("/resend-code")
def resend(body: dict[str, str]):
    email = normal_email(body.get("email", ""))
    rate_limit("resend:" + email, 5, 600)
    with store.tx() as db:
        user = store.find("users", email=email)
        if not user or user.get("verified"):
            return {"message": "If the account needs verification, a new code has been sent."}
        code = issue_code(user, "verification_code")
        extra = _deliver(user, "Verify your Career Navigator account", f"Your Career Navigator verification code is {code}. It expires in 15 minutes.", code)
    return {"message": "A new verification code has been sent.", **extra}


@router.post("/login")
def login(body: LoginIn, response: Response, request: Request):
    email = normal_email(body.email)
    rate_limit(f"login:{request.client.host if request.client else 'x'}:{email}", 10, 300)
    with store.tx() as db:
        user = store.find("users", email=email)
        if not user or user.get("status") == "deactivated" or user.get("guest") or not password_matches(body.password, user.get("password_hash", "")):
            raise HTTPException(401, "Email or password is incorrect")
        if user.get("status") == "suspended":
            raise HTTPException(403, "This account has been suspended. Contact support.")
        if not user.get("verified"):
            code = issue_code(user, "verification_code")
            extra = _deliver(user, "Verify your Career Navigator account", f"Your Career Navigator verification code is {code}. It expires in 15 minutes.", code)
            raise HTTPException(403, detail={"message": "Verify your email address before signing in.", "needs_verification": True, "email": email, **extra})
        create_session(db, user, response, remember=body.remember)
        return {"user": safe_user(user), "counts": _counts(user)}


@router.post("/demo")
def demo(body: dict[str, str], response: Response):
    if config.IS_PROD:
        raise HTTPException(404, "Not found")
    role = body.get("role", "job seeker")
    with store.tx() as db:
        user = next((u for u in db["users"] if u.get("demo") and u["role"] == role and u["status"] == "active"), None)
        if not user:
            raise HTTPException(404, "Demo account not available")
        create_session(db, user, response, remember=False)
        return {"user": safe_user(user), "counts": _counts(user)}


@router.post("/guest")
def guest(response: Response):
    """Browse jobs, mentors and courses and try the AI assistant without an account."""
    with store.tx() as db:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        old = {u["id"] for u in db["users"] if u.get("guest") and u["created_at"] < cutoff}
        if old:
            db["users"] = [u for u in db["users"] if u["id"] not in old]
            db["sessions"] = [s for s in db["sessions"] if s["user_id"] not in old]
            db["ai_history"] = [h for h in db["ai_history"] if h["user_id"] not in old]
        gid = uid()
        user = {"id": gid, "name": "Guest", "email": f"guest-{gid}@guest.local", "role": "guest", "password_hash": "", "verified": True, "status": "active",
                "demo": False, "seed": False, "guest": True, "profile": {"name": "Guest", "email": "", "skills": []},
                "preferences": {"language": "English", "theme": "dark", "email_notifications": False, "push_notifications": False, "sms_notifications": False},
                "created_at": now_iso(), "last_login_at": None}
        db["users"].append(user)
        create_session(db, user, response, remember=False)
        return {"user": safe_user(user), "counts": {"notifications": 0, "messages": 0}}


@router.get("/me")
def me(user: dict = Depends(current_user)):
    return {"user": safe_user(user), "counts": _counts(user)}


@router.post("/logout")
def logout(request: Request, response: Response):
    user = optional_user(request)
    token = request.cookies.get(config.COOKIE_NAME)
    with store.tx() as db:
        if token:
            d = digest(token)
            db["sessions"] = [s for s in db["sessions"] if s["token_hash"] != d]
        if user and user.get("guest"):
            db["users"] = [u for u in db["users"] if u["id"] != user["id"]]
    response.delete_cookie(config.COOKIE_NAME, path="/")
    return {"ok": True}


@router.post("/forgot-password")
def forgot(body: dict[str, str], request: Request):
    email = normal_email(body.get("email", ""))
    rate_limit("forgot:" + email, 5, 600)
    result = {"message": "If an account exists for this email, a 6-digit reset code has been sent.", "email": email}
    with store.tx() as db:
        user = store.find("users", email=email)
        if user and user["status"] == "active" and not user.get("guest"):
            code = issue_code(user, "reset_code")
            result.update(_deliver(user, "Reset your Career Navigator password", f"Your password reset code is {code}. It expires in 15 minutes. If you didn't ask for it, ignore this message.", code))
    return result


@router.post("/reset-password")
def reset(body: ResetIn):
    check_password_strength(body.password)
    rate_limit("reset:" + normal_email(body.email), 10, 600)
    with store.tx() as db:
        user = store.find("users", email=normal_email(body.email))
        if not user or not code_valid(user, "reset_code", body.code):
            raise HTTPException(400, "That code is invalid or expired. Request a new one.")
        user["password_hash"] = password_hash(body.password)
        user["verified"] = True
        drop_user_sessions(db, user["id"])
        audit(db, "Password reset", user)
    return {"message": "Your password has been updated. Sign in with your new password."}


@router.post("/change-password")
def change_password(body: ChangePasswordIn, user: dict = Depends(current_user)):
    if user.get("guest") or not password_matches(body.current_password, user.get("password_hash", "")):
        raise HTTPException(400, "Current password is incorrect")
    check_password_strength(body.new_password)
    with store.tx() as db:
        user["password_hash"] = password_hash(body.new_password)
        drop_user_sessions(db, user["id"])
        audit(db, "Password changed", user)
    return {"message": "Password updated. Sign in again with your new password."}


@router.delete("/account")
def deactivate(body: dict[str, str], response: Response, user: dict = Depends(current_user)):
    if user.get("demo"):
        raise HTTPException(400, "Demo accounts cannot be deactivated")
    if not password_matches(body.get("password", ""), user.get("password_hash", "")):
        raise HTTPException(400, "Password is incorrect")
    with store.tx() as db:
        user["status"] = "deactivated"
        user["deactivated_at"] = now_iso()
        for j in db["jobs"]:
            if j["posted_by"] == user["id"] and j["status"] == "open":
                j["status"] = "closed"
        drop_user_sessions(db, user["id"])
        audit(db, "Account deactivated", user)
    response.delete_cookie(config.COOKIE_NAME, path="/")
    return {"ok": True}
