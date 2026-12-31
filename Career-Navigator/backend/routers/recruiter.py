"""Recruiter tools: talent search and explainable CV ranking."""
from __future__ import annotations

import asyncio
import base64
import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from ..ai import cvgen, exports
from ..compute import call
from ..security import require
from ..store import store
from ..utils import education_level, job_match, norm, public_user, skill_ids, total_years

router = APIRouter(prefix="/recruiter", tags=["recruiter"])


@router.get("/talent")
def talent(q: str = "", skill: str = "", location: str = "", job_id: str = "", user: dict = Depends(require("recruiter", "administrator"))):
    job = store.find("jobs", id=job_id) if job_id else None
    terms = [t for t in norm(q).split() if t]
    want_skills = [norm(s) for s in skill.split(",") if s.strip()]
    out = []
    for u in store.data["users"]:
        if u["role"] != "job seeker" or u["status"] != "active" or not u.get("verified") or not u["profile"].get("visible_to_recruiters", True):
            continue
        p = u["profile"]
        have = {norm(s) for s in p.get("skills", [])}
        hay = norm(" ".join([u["name"], p.get("headline", ""), p.get("desired_role", ""), p.get("location", ""), *p.get("skills", [])]))
        if any(t not in hay for t in terms) or any(s not in have for s in want_skills):
            continue
        if location and norm(location) not in norm(p.get("location", "")):
            continue
        row = {**public_user(u), "skills": p.get("skills", []), "years": total_years(p), "education_level": education_level(p), "desired_role": p.get("desired_role", ""),
               "open_to_work": p.get("open_to_work", True), "verified_skills": [v["skill"] for v in p.get("verified_skills", [])]}
        if job:
            row["match"] = job_match(p, job)
        out.append(row)
    out.sort(key=lambda r: -(r.get("match", {}).get("score", 0)))
    return out[:100]


def _profile_text(u: dict) -> str:
    return exports.to_text(cvgen.resume_from_profile(u))


@router.post("/rank")
async def rank(job_id: str = Form(""), title: str = Form(""), must: str = Form(""), nice: str = Form(""), min_years: float = Form(0),
               include_applicants: bool = Form(True), lang: str = Form("en"), files: list[UploadFile] = File(default=[]),
               user: dict = Depends(require("recruiter", "administrator"))):
    """Rank uploaded CVs (PDF/DOCX/TXT/image) and/or the platform applicants against a job."""
    job_spec: dict
    candidates: list[dict] = []
    if job_id:
        job = store.find("jobs", id=job_id)
        if not job or (user["role"] != "administrator" and job["posted_by"] != user["id"]):
            raise HTTPException(404, "Job not found")
        must_ids, nice_ids = skill_ids(job["skills"]), skill_ids(job.get("nice_skills", []))
        if not must_ids:
            raise HTTPException(400, "This job's skills are not in the AI skill list yet. Add standard skills such as Python, SQL or React, or rank with custom criteria.")
        job_spec = {"title": job["title"], "must": must_ids, "nice": nice_ids, "min_years": job.get("min_years", 0),
                    "min_degree": {"any": 0, "bachelor": "bachelor", "master": "master"}[job.get("education", "any")], "text": job["description"]}
        if include_applicants:
            for a in store.data["applications"]:
                if a["job_id"] == job_id:
                    u = store.find("users", id=a["user_id"])
                    if u:
                        candidates.append({"id": f"applicant:{u['id']}", "filename": f"{u['name']} (applicant)", "text": _profile_text(u), "name": u["name"], "email": u["email"]})
    else:
        must_ids = skill_ids([s for s in must.split(",") if s.strip()])
        if not title.strip() or not must_ids:
            raise HTTPException(400, "Choose one of your jobs, or give a title and at least one known required skill")
        job_spec = {"title": title.strip(), "must": must_ids, "nice": skill_ids([s for s in nice.split(",") if s.strip()]), "min_years": min_years}
    for f in files[:30]:
        data = await f.read(5_000_001)
        if len(data) > 5_000_000:
            raise HTTPException(413, f"{f.filename}: file larger than 5 MB")
        candidates.append({"id": f"file:{f.filename}", "filename": f.filename, "data": data})
    if not candidates:
        raise HTTPException(400, "Upload CV files, or pick a job that already has applicants")
    payload = {"job": job_spec, "lang": lang if lang in ("en", "fr") else "en", "actor": user["email"],
               "candidates": [{**{k: v for k, v in c.items() if k != "data"}, **({"data_b64": base64.b64encode(c["data"]).decode()} if c.get("data") else {})} for c in candidates]}
    result = await asyncio.to_thread(call, "rank", payload)
    for r in result["ranking"]:
        if r["id"].startswith("applicant:"):
            r["user_id"] = r["id"].split(":", 1)[1]
    return result


@router.post("/rank/report")
async def rank_report(body: dict, user: dict = Depends(require("recruiter", "administrator"))):
    result, fmt = body.get("ranking"), body.get("format", "pdf")
    if not (isinstance(result, dict) and isinstance(result.get("ranking"), list) and isinstance(result.get("job"), dict)) or fmt not in ("pdf", "csv"):
        raise HTTPException(400, "Send the ranking returned by /recruiter/rank and a format of pdf or csv")
    out = await asyncio.to_thread(call, "rank_report", {"ranking": result, "format": fmt})
    return Response(base64.b64decode(out["content_b64"]), media_type=out["media"], headers={"Content-Disposition": f'attachment; filename="{out["name"]}"'})
