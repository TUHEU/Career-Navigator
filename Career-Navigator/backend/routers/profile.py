"""Profiles, photo, portfolio, preferences, notifications and feedback."""
from __future__ import annotations

import base64
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from ..security import current_user, member, now_iso, require, uid
from ..store import store
from ..utils import clean_list, completeness, safe_user

router = APIRouter(tags=["profile"])

COMMON = ("name", "personal_phone", "location", "headline", "about")
BY_ROLE = {
    "job seeker": ("desired_role",),
    "recruiter": ("company", "position", "industry", "company_website", "company_about", "company_size"),
    "mentor": ("title", "company", "bio", "availability", "linkedin"),
}
LIMITS = {"about": 1500, "bio": 1500, "company_about": 1500, "headline": 140}


def _items(value, fields: tuple[str, ...], limit=12, maxlen=600) -> list[dict]:
    out = []
    for raw in (value or [])[:limit]:
        if not isinstance(raw, dict):
            continue
        item = {k: str(raw.get(k, ""))[:maxlen].strip() for k in fields}
        if "current" in raw:
            item["current"] = bool(raw.get("current"))
        if not any(item.get(k) for k in fields[:2]):
            continue
        item["id"] = str(raw.get("id") or uid())
        out.append(item)
    return out


def _full(user: dict) -> dict:
    return {**user["profile"], "email": user["email"], "role": user["role"], "verified": user.get("verified"), "preferences": user.get("preferences", {}),
            "completeness": completeness(user)}


@router.get("/profile")
def get_profile(user: dict = Depends(member)):
    return _full(user)


@router.put("/profile")
def update_profile(body: dict[str, Any], user: dict = Depends(member)):
    p = user["profile"]
    with store.tx():
        for key in COMMON + BY_ROLE.get(user["role"], ()):
            if key in body:
                value = str(body[key] or "").strip()[: LIMITS.get(key, 200)]
                if key == "name":
                    if not 2 <= len(value) <= 100:
                        raise HTTPException(400, "Name must contain 2 to 100 characters")
                    user["name"] = value
                p[key] = value
        if user["role"] == "job seeker":
            if "skills" in body:
                p["skills"] = clean_list(body["skills"], 60)
            if "education" in body:
                p["education"] = _items(body["education"], ("school", "degree", "field", "start", "end", "details"))
            if "experience" in body:
                p["experience"] = _items(body["experience"], ("title", "company", "location", "start", "end", "description"))
            if "languages" in body:
                p["languages"] = [{"name": str(l.get("name", ""))[:40], "level": str(l.get("level", ""))[:30]} for l in (body["languages"] or [])[:8] if isinstance(l, dict) and l.get("name")]
            if "certifications" in body:
                p["certifications"] = clean_list(body["certifications"], 20, 120)
            if "links" in body and isinstance(body["links"], dict):
                p["links"] = {k: str(body["links"].get(k, ""))[:200] for k in ("linkedin", "github", "website")}
            for flag in ("open_to_work", "visible_to_recruiters"):
                if flag in body:
                    p[flag] = bool(body[flag])
        if user["role"] == "mentor":
            if "focus" in body:
                p["focus"] = clean_list(body["focus"], 12, 40)
            if "years_experience" in body:
                try:
                    p["years_experience"] = max(0, min(60, int(body["years_experience"] or 0)))
                except (TypeError, ValueError):
                    raise HTTPException(400, "Years of experience must be a number")
            if "title" in body and not body.get("headline"):
                p["headline"] = p.get("title", "")
        p["name"] = user["name"]
    return _full(user)


@router.post("/profile/photo")
async def upload_photo(file: UploadFile = File(...), user: dict = Depends(member)):
    if file.content_type not in ("image/jpeg", "image/png", "image/webp"):
        raise HTTPException(415, "Use a PNG, JPEG or WebP image")
    raw = await file.read(2_000_001)
    if len(raw) > 2_000_000:
        raise HTTPException(413, "Profile images must be under 2 MB")
    with store.tx():
        user["profile"]["picture"] = f"data:{file.content_type};base64," + base64.b64encode(raw).decode("ascii")
    return {"picture": user["profile"]["picture"], "completeness": completeness(user)}


@router.delete("/profile/photo")
def remove_photo(user: dict = Depends(member)):
    with store.tx():
        user["profile"]["picture"] = ""
    return {"picture": ""}


@router.put("/preferences")
def save_preferences(body: dict[str, Any], user: dict = Depends(current_user)):
    lang = body.get("language", user["preferences"].get("language", "English"))
    if lang not in ("English", "French"):
        raise HTTPException(400, "Choose English or French")
    theme = body.get("theme", user["preferences"].get("theme", "dark"))
    if theme not in ("dark", "light"):
        raise HTTPException(400, "Choose a dark or light theme")
    with store.tx():
        user["preferences"].update({"language": lang, "theme": theme,
                                    **{k: bool(body.get(k, user["preferences"].get(k, False))) for k in ("email_notifications", "push_notifications", "sms_notifications")}})
    return {"preferences": user["preferences"]}


# ------------------------------------------------------------------ portfolio
@router.get("/portfolio")
def portfolio(user: dict = Depends(require("job seeker"))):
    return user["profile"].get("projects", [])


@router.post("/portfolio")
def add_project(body: dict[str, Any], user: dict = Depends(require("job seeker"))):
    title, desc = str(body.get("title", "")).strip(), str(body.get("description", "")).strip()
    if not 2 <= len(title) <= 120 or len(desc) > 1500:
        raise HTTPException(400, "Add a project title (2–120 characters) and a description under 1,500 characters")
    with store.tx():
        items = user["profile"].setdefault("projects", [])
        if len(items) >= 30:
            raise HTTPException(400, "A portfolio can contain at most 30 projects")
        project = {"id": uid(), "title": title, "description": desc, "url": str(body.get("url", ""))[:300], "skills": clean_list(body.get("skills"), 12, 40), "created_at": now_iso()}
        items.insert(0, project)
    return project


@router.put("/portfolio/{project_id}")
def edit_project(project_id: str, body: dict[str, Any], user: dict = Depends(require("job seeker"))):
    with store.tx():
        project = next((p for p in user["profile"].get("projects", []) if p["id"] == project_id), None)
        if not project:
            raise HTTPException(404, "Project not found")
        for k, limit in (("title", 120), ("description", 1500), ("url", 300)):
            if k in body:
                project[k] = str(body[k]).strip()[:limit]
        if "skills" in body:
            project["skills"] = clean_list(body["skills"], 12, 40)
    return project


@router.delete("/portfolio/{project_id}")
def delete_project(project_id: str, user: dict = Depends(require("job seeker"))):
    with store.tx():
        before = len(user["profile"].get("projects", []))
        user["profile"]["projects"] = [p for p in user["profile"].get("projects", []) if p["id"] != project_id]
        if len(user["profile"]["projects"]) == before:
            raise HTTPException(404, "Project not found")
    return {"ok": True}


# -------------------------------------------------------------- notifications
@router.get("/notifications")
def notifications(user: dict = Depends(current_user)):
    items = [n for n in store.data["notifications"] if n["user_id"] == user["id"]][:100]
    return {"items": items, "unread": sum(1 for n in items if not n["read"])}


@router.patch("/notifications/{nid}")
def mark(nid: str, body: dict[str, Any], user: dict = Depends(current_user)):
    with store.tx():
        item = next((n for n in store.data["notifications"] if n["id"] == nid and n["user_id"] == user["id"]), None)
        if not item:
            raise HTTPException(404, "Notification not found")
        item["read"] = bool(body.get("read", True))
    return item


@router.post("/notifications/read-all")
def read_all(user: dict = Depends(current_user)):
    with store.tx() as db:
        for n in db["notifications"]:
            if n["user_id"] == user["id"]:
                n["read"] = True
    return {"ok": True}


@router.delete("/notifications/{nid}")
def delete_notification(nid: str, user: dict = Depends(current_user)):
    with store.tx() as db:
        db["notifications"] = [n for n in db["notifications"] if not (n["id"] == nid and n["user_id"] == user["id"])]
    return {"ok": True}


# ------------------------------------------------------------------- feedback
@router.post("/feedback")
def submit_feedback(body: dict[str, Any], user: dict = Depends(member)):
    text, category = str(body.get("text", "")).strip(), str(body.get("category", "General"))
    if not 5 <= len(text) <= 2000:
        raise HTTPException(400, "Feedback must contain 5 to 2,000 characters")
    if category not in ("General", "Feature request", "Bug report", "Accessibility"):
        raise HTTPException(400, "Choose a feedback category")
    with store.tx() as db:
        item = {"id": uid(), "user_id": user["id"], "name": user["name"], "role": user["role"], "category": category, "text": text, "status": "new", "created_at": now_iso()}
        db["feedback"].insert(0, item)
    return item
