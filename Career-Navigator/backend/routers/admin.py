"""Administrator console."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from ..security import audit, drop_user_sessions, notify, now_iso, require, uid
from ..store import store
from ..utils import norm

router = APIRouter(prefix="/admin", tags=["admin"])
admin = require("administrator")


@router.get("/users")
def users(q: str = "", role: str = "", status: str = "", user: dict = Depends(admin)):
    terms = [t for t in norm(q).split() if t]
    out = []
    for u in store.data["users"]:
        if u.get("guest") or (role and u["role"] != role) or (status and u["status"] != status):
            continue
        if any(t not in norm(u["name"] + " " + u["email"]) for t in terms):
            continue
        out.append({"id": u["id"], "name": u["name"], "email": u["email"], "role": u["role"], "status": u["status"], "verified": u["verified"], "demo": u.get("demo", False),
                    "created_at": u["created_at"], "last_login_at": u.get("last_login_at")})
    return sorted(out, key=lambda u: u["created_at"], reverse=True)


@router.patch("/users/{uid_}")
def update_user(uid_: str, body: dict[str, str], user: dict = Depends(admin)):
    with store.tx() as db:
        target = store.find("users", id=uid_)
        if not target:
            raise HTTPException(404, "Account not found")
        if target["id"] == user["id"]:
            raise HTTPException(400, "You cannot change your own account here")
        if "status" in body:
            if body["status"] not in ("active", "suspended", "deactivated"):
                raise HTTPException(400, "Unsupported account status")
            if target.get("demo") and body["status"] != "active":
                raise HTTPException(400, "Demo accounts cannot be disabled")
            target["status"] = body["status"]
            if body["status"] != "active":
                drop_user_sessions(db, target["id"])
        if "role" in body:
            if body["role"] not in ("job seeker", "recruiter", "mentor", "administrator"):
                raise HTTPException(400, "Unsupported role")
            target["role"] = body["role"]
            target["profile"]["role"] = body["role"]
        audit(db, f"Account updated ({', '.join(body)})", user, target["email"])
    return {"id": target["id"], "status": target["status"], "role": target["role"]}


@router.get("/jobs")
def jobs(user: dict = Depends(admin)):
    out = []
    for j in store.data["jobs"]:
        owner = store.find("users", id=j["posted_by"])
        out.append({**{k: j[k] for k in ("id", "title", "company", "location", "type", "status", "featured", "created_at")}, "owner": owner["name"] if owner else "—",
                    "applicants": sum(1 for a in store.data["applications"] if a["job_id"] == j["id"])})
    return sorted(out, key=lambda j: j["created_at"], reverse=True)


@router.get("/posts")
def posts(user: dict = Depends(admin)):
    out = []
    for p in sorted(store.data["posts"], key=lambda p: (not p.get("flagged"), p["created_at"]), reverse=False):
        a = store.find("users", id=p["author_id"])
        out.append({**p, "author": a["name"] if a else "Deleted user"})
    return sorted(out, key=lambda p: (not p.get("flagged"), p["created_at"]))[:100]


@router.patch("/posts/{pid}")
def clear_flag(pid: str, user: dict = Depends(admin)):
    with store.tx():
        p = store.find("posts", id=pid)
        if not p:
            raise HTTPException(404, "Post not found")
        p["flagged"] = False
    return p


@router.get("/feedback")
def feedback(user: dict = Depends(admin)):
    return store.data["feedback"]


@router.patch("/feedback/{fid}")
def update_feedback(fid: str, body: dict[str, str], user: dict = Depends(admin)):
    if body.get("status") not in ("new", "reviewing", "resolved", "declined"):
        raise HTTPException(400, "Choose a valid feedback status")
    with store.tx():
        f = store.find("feedback", id=fid)
        if not f:
            raise HTTPException(404, "Feedback not found")
        f["status"] = body["status"]; f["updated_at"] = now_iso()
    return f


@router.get("/audit")
def audit_log(user: dict = Depends(admin)):
    return store.data["audit_log"][-200:][::-1]


@router.post("/announce")
def announce(body: dict[str, Any], user: dict = Depends(admin)):
    title, text = str(body.get("title", "")).strip(), str(body.get("text", "")).strip()
    audience = body.get("audience", "all")
    if not 3 <= len(title) <= 100 or not 5 <= len(text) <= 400:
        raise HTTPException(400, "Add a title (3–100 characters) and a message (5–400 characters)")
    with store.tx() as db:
        targets = [u for u in db["users"] if u["status"] == "active" and not u.get("guest") and (audience == "all" or u["role"] == audience)]
        for u in targets:
            notify(db, u["id"], title, text, "announcement")
        audit(db, f"Announcement to {audience}", user, title)
    return {"sent": len(targets)}


# ----------------------------------------------------------------- AI settings
from ..ai import llm  # noqa: E402


def _mask(key: str) -> str:
    return "" if not key else (key[:7] + "…" + key[-4:] if len(key) > 14 else "••••")


def _ai_view() -> dict:
    c = llm._cfg()
    saved = (store.data.get("settings") or {}).get("ai", {})
    return {"provider": c["provider"], "active": llm.status(), "openrouter_model": c["openrouter_model"], "anthropic_model": c["anthropic_model"],
            "openrouter_key": _mask(c["openrouter_key"]), "anthropic_key": _mask(c["anthropic_key"]),
            "key_source": {"openrouter": "app" if saved.get("openrouter_key") else ("env" if c["openrouter_key"] else "none"),
                           "anthropic": "app" if saved.get("anthropic_key") else ("env" if c["anthropic_key"] else "none")}}


@router.get("/ai")
def ai_settings(user: dict = Depends(admin)):
    return _ai_view()


@router.put("/ai")
def save_ai_settings(body: dict[str, Any], user: dict = Depends(admin)):
    with store.tx() as db:
        ai = db.setdefault("settings", {}).setdefault("ai", {})
        if body.get("provider") in ("auto", "openrouter", "anthropic", "offline"):
            ai["provider"] = body["provider"]
        for field, prefix in (("openrouter_key", "sk-or-"), ("anthropic_key", "sk-ant-")):
            if field in body:
                v = str(body[field] or "").strip()
                if v and not v.startswith(prefix):
                    raise HTTPException(400, f"That does not look like a valid key (it should start with {prefix}…)")
                if v == "" and body.get("clear_" + field):
                    ai.pop(field, None)
                elif v and "…" not in v:
                    ai[field] = v
        for field in ("openrouter_model", "anthropic_model"):
            if field in body and str(body[field]).strip():
                ai[field] = str(body[field]).strip()[:120]
        audit(db, "AI settings updated", user)
    return _ai_view()


@router.post("/ai/test")
def test_ai(user: dict = Depends(admin)):
    return llm.test_connection()
