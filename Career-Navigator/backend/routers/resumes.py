"""CV builder: saved resumes, AI generation, polishing, cover letters and exports."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from ..ai import cvgen, exports
from ..security import member, now_iso, require, uid
from ..store import store

router = APIRouter(tags=["resumes"])
seeker = require("job seeker")


def _mine(rid: str, user: dict) -> dict:
    r = next((r for r in store.data["resumes"] if r["id"] == rid and r["user_id"] == user["id"]), None)
    if not r:
        raise HTTPException(404, "Resume not found")
    return r


def _style(body: dict) -> dict:
    st = body.get("style") or {}
    return {"accent": st.get("accent") if exports.ACCENT_RE.match(str(st.get("accent", ""))) else None, "font": st.get("font") if st.get("font") in exports.FONTS else None, "photo": bool(st.get("photo"))}


def _clean(data: dict) -> dict:
    keep = ("name", "email", "phone", "location", "headline", "summary", "skills", "experience", "education", "projects", "languages", "certifications", "links", "photo")
    out = {k: data.get(k) for k in keep if k in data}
    if len(str(out)) > 80_000:
        raise HTTPException(413, "This resume is too large")
    return out


@router.get("/resumes")
def list_resumes(user: dict = Depends(seeker)):
    return sorted((r for r in store.data["resumes"] if r["user_id"] == user["id"]), key=lambda r: r["updated_at"], reverse=True)


@router.post("/resumes")
def save_resume(body: dict[str, Any], user: dict = Depends(seeker)):
    template = body.get("template", "classic")
    if template not in exports.TEMPLATES:
        raise HTTPException(400, "Choose a resume template")
    title = str(body.get("title", "My resume")).strip()[:100] or "My resume"
    with store.tx() as db:
        if body.get("id"):
            r = _mine(body["id"], user)
            r.update({"title": title, "template": template, "style": _style(body), "data": _clean(body.get("data") or {}), "job_id": body.get("job_id"), "updated_at": now_iso()})
            return r
        if sum(1 for r in db["resumes"] if r["user_id"] == user["id"]) >= 20:
            raise HTTPException(400, "You can keep up to 20 resumes. Delete one first.")
        r = {"id": uid(), "user_id": user["id"], "title": title, "template": template, "style": _style(body), "data": _clean(body.get("data") or cvgen.resume_from_profile(user)),
             "job_id": body.get("job_id"), "created_at": now_iso(), "updated_at": now_iso()}
        db["resumes"].insert(0, r)
    return r


@router.delete("/resumes/{rid}")
def delete_resume(rid: str, user: dict = Depends(seeker)):
    with store.tx() as db:
        db["resumes"].remove(_mine(rid, user))
    return {"ok": True}


@router.post("/resumes/generate")
def generate(body: dict[str, Any], user: dict = Depends(seeker)):
    """Build a tailored resume from the profile (optionally targeted at a job), with an ATS check."""
    job = store.find("jobs", id=body.get("job_id")) if body.get("job_id") else None
    return cvgen.generate_resume(user, job, str(body.get("language", "en")), str(body.get("target_role", ""))[:100], str(body.get("tone", "professional")))


@router.post("/resumes/ats")
def ats(body: dict[str, Any], user: dict = Depends(seeker)):
    job = store.find("jobs", id=body.get("job_id")) if body.get("job_id") else None
    return cvgen.ats_check(_clean(body.get("data") or {}), job)


@router.post("/ai/improve")
def improve(body: dict[str, Any], user: dict = Depends(member)):
    text = str(body.get("text", "")).strip()
    if len(text) < 5:
        raise HTTPException(400, "Write a few words first")
    return cvgen.improve_text(text[:3000], "bullets" if body.get("kind") == "bullets" else "summary", str(body.get("language", "en")))


@router.post("/ai/cover-letter")
def cover(body: dict[str, Any], user: dict = Depends(seeker)):
    job = store.find("jobs", id=body.get("job_id"))
    if not job:
        raise HTTPException(404, "Job not found")
    return cvgen.cover_letter(user, job, str(body.get("language", "en")), str(body.get("tone", "professional")))


@router.get("/resumes/templates")
def templates(user: dict = Depends(member)):
    return {"templates": [{"id": k, **v} for k, v in exports.TEMPLATES.items()], "fonts": list(exports.FONTS)}


@router.post("/resumes/export")
def export(body: dict[str, Any], user: dict = Depends(seeker)):
    """Download a resume as pdf, docx or txt. Accepts a saved resume id or raw data."""
    fmt = body.get("format", "pdf")
    template = body.get("template", "classic")
    data = _mine(body["id"], user)["data"] if body.get("id") else _clean(body.get("data") or {})
    accent, font, photo = body.get("accent"), body.get("font"), bool(body.get("photo"))
    if accent and not exports.ACCENT_RE.match(str(accent)) or font and font not in exports.FONTS:
        raise HTTPException(400, "Invalid colour or font")
    if template not in exports.TEMPLATES or fmt not in ("pdf", "docx", "txt") or not data.get("name"):
        raise HTTPException(400, "Choose a valid template and format")
    base = "".join(c if c.isalnum() else "-" for c in data["name"]).strip("-") or "cv"
    if fmt == "pdf":
        content, media = exports.to_pdf(data, template, accent, font, photo), "application/pdf"
    elif fmt == "docx":
        content, media = exports.to_docx(data, template, accent, font, photo), "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    else:
        content, media = exports.to_text(data).encode("utf-8"), "text/plain; charset=utf-8"
    return Response(content, media_type=media, headers={"Content-Disposition": f'attachment; filename="{base}-CV.{fmt}"'})
