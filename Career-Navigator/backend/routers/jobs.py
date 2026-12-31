"""Job board, saved jobs and applications."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from ..security import current_user, member, notify, now_iso, optional_user, require, uid, audit
from ..store import store
from ..utils import clean_list, job_match, public_user, total_years, education_level

router = APIRouter(tags=["jobs"])

STATUSES = ("Application sent", "Under review", "Shortlisted", "Interview", "Offer", "Hired", "Not selected")
JOB_TYPES = ("Full-time", "Part-time", "Internship", "Contract", "Freelance")
LEVELS = ("Intern", "Junior", "Mid-level", "Senior", "Lead")


def _job_view(job: dict, user: dict, apps_by_job: dict, saved: set) -> dict:
    out = dict(job)
    owner = store.find("users", id=job["posted_by"])
    out["recruiter"] = {"id": owner["id"], "name": owner["name"], "picture": owner["profile"].get("picture", "")} if owner else None
    out["saved"] = job["id"] in saved
    app = apps_by_job.get(job["id"])
    out["application"] = {"id": app["id"], "status": app["status"]} if app else None
    if user["role"] == "job seeker":
        out["match"] = job_match(user["profile"], job)
    if user["role"] in ("administrator",) or job["posted_by"] == user["id"]:
        out["applicants"] = sum(1 for a in store.data["applications"] if a["job_id"] == job["id"])
    return out


def _owned_job(job_id: str, user: dict) -> dict:
    job = store.find("jobs", id=job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    if user["role"] != "administrator" and job["posted_by"] != user["id"]:
        raise HTTPException(403, "This job belongs to another employer")
    return job


def _read_job_body(body: dict[str, Any], user: dict, base: dict | None = None) -> dict:
    job = dict(base or {})
    title = str(body.get("title", job.get("title", ""))).strip()
    company = str(body.get("company", job.get("company") or user["profile"].get("company", ""))).strip()
    if len(title) < 3 or len(company) < 2:
        raise HTTPException(400, "Add a job title and a company name")
    jtype, level = body.get("type", job.get("type", "Full-time")), body.get("level", job.get("level", "Junior"))
    if jtype not in JOB_TYPES or level not in LEVELS:
        raise HTTPException(400, "Choose a valid job type and level")

    def num(key, default=0, hi=100_000_000):
        try:
            return max(0, min(hi, int(body.get(key, job.get(key, default)) or 0)))
        except (TypeError, ValueError):
            raise HTTPException(400, f"{key.replace('_', ' ').capitalize()} must be a number")
    skills = clean_list(body.get("skills", job.get("skills", [])), 20, 50)
    if not skills:
        raise HTTPException(400, "List at least one required skill")
    description = str(body.get("description", job.get("description", ""))).strip()[:5000]
    job.update({"title": title[:140], "company": company[:120], "location": str(body.get("location", job.get("location", "Remote")))[:100] or "Remote",
                "remote": bool(body.get("remote", job.get("remote", False))), "type": jtype, "level": level, "salary_min": num("salary_min"),
                "salary_max": num("salary_max"), "currency": "XAF", "min_years": num("min_years", 0, 40),
                "education": body.get("education", job.get("education", "any")) if body.get("education", job.get("education", "any")) in ("any", "bachelor", "master") else "any",
                "skills": skills, "nice_skills": clean_list(body.get("nice_skills", job.get("nice_skills", [])), 20, 50),
                "summary": str(body.get("summary", job.get("summary") or description[:160])).strip()[:240],
                "description": description, "responsibilities": clean_list(body.get("responsibilities", job.get("responsibilities", [])), 12, 240),
                "requirements": clean_list(body.get("requirements", job.get("requirements", [])), 12, 240),
                "deadline": str(body.get("deadline", job.get("deadline", "")))[:10]})
    if job["salary_max"] and job["salary_min"] > job["salary_max"]:
        raise HTTPException(400, "Minimum salary cannot exceed maximum salary")
    return job


@router.get("/jobs")
def list_jobs(q: str = "", location: str = "", type: str = "", level: str = "", remote: bool = False, sort: str = "recent", status: str = "open",
              user: dict = Depends(current_user)):
    apps = {a["job_id"]: a for a in store.data["applications"] if a["user_id"] == user["id"]}
    saved = {s["job_id"] for s in store.data["saved_jobs"] if s["user_id"] == user["id"]}
    terms = [t for t in q.casefold().split() if t]
    out = []
    for j in store.data["jobs"]:
        if status != "all" and j["status"] != status:
            continue
        hay = " ".join([j["title"], j["company"], j["location"], j["type"], j["level"], *j["skills"], *j["nice_skills"]]).casefold()
        if any(t not in hay for t in terms):
            continue
        if location and location.casefold() not in j["location"].casefold() and not (j["remote"] and location.casefold() == "remote"):
            continue
        if type and j["type"] != type or level and j["level"] != level or remote and not j["remote"]:
            continue
        out.append(_job_view(j, user, apps, saved))
    if sort == "match" and user["role"] == "job seeker":
        out.sort(key=lambda j: -j["match"]["score"])
    else:
        out.sort(key=lambda j: (not j.get("featured"), j["created_at"]), reverse=False)
        out.sort(key=lambda j: j["created_at"], reverse=True)
    return out[:200]


@router.get("/jobs/{job_id}")
def get_job(job_id: str, user: dict = Depends(current_user)):
    job = store.find("jobs", id=job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    apps = {a["job_id"]: a for a in store.data["applications"] if a["user_id"] == user["id"]}
    saved = {s["job_id"] for s in store.data["saved_jobs"] if s["user_id"] == user["id"]}
    return _job_view(job, user, apps, saved)


@router.post("/jobs")
def create_job(body: dict[str, Any], user: dict = Depends(require("recruiter", "administrator"))):
    with store.tx() as db:
        job = _read_job_body(body, user)
        job.update({"id": uid(), "status": "open", "featured": False, "posted_by": user["id"], "created_at": now_iso()})
        db["jobs"].insert(0, job)
        audit(db, "Job posted", user, job["title"])
    return job


@router.put("/jobs/{job_id}")
def update_job(job_id: str, body: dict[str, Any], user: dict = Depends(require("recruiter", "administrator"))):
    with store.tx() as db:
        job = _owned_job(job_id, user)
        job.update(_read_job_body(body, user, job))
        if user["role"] == "administrator" and "featured" in body:
            job["featured"] = bool(body["featured"])
    return job


@router.patch("/jobs/{job_id}/status")
def job_status(job_id: str, body: dict[str, str], user: dict = Depends(require("recruiter", "administrator"))):
    if body.get("status") not in ("open", "closed"):
        raise HTTPException(400, "Status must be open or closed")
    with store.tx() as db:
        job = _owned_job(job_id, user)
        job["status"] = body["status"]
        audit(db, f"Job {body['status']}", user, job["title"])
    return job


@router.delete("/jobs/{job_id}")
def delete_job(job_id: str, user: dict = Depends(require("recruiter", "administrator"))):
    with store.tx() as db:
        job = _owned_job(job_id, user)
        db["jobs"] = [j for j in db["jobs"] if j["id"] != job_id]
        db["saved_jobs"] = [s for s in db["saved_jobs"] if s["job_id"] != job_id]
        for a in db["applications"]:
            if a["job_id"] == job_id and a["status"] not in ("Hired", "Not selected"):
                a["status"] = "Not selected"; a["history"].append({"status": "Not selected", "at": now_iso()})
                notify(db, a["user_id"], "Job closed", f"{job['title']} at {job['company']} is no longer available.", "application", "applications")
        audit(db, "Job deleted", user, job["title"])
    return {"ok": True}


@router.get("/my/jobs")
def my_jobs(user: dict = Depends(require("recruiter", "administrator"))):
    mine = [j for j in store.data["jobs"] if user["role"] == "administrator" or j["posted_by"] == user["id"]]
    out = []
    for j in mine:
        apps = [a for a in store.data["applications"] if a["job_id"] == j["id"]]
        out.append({**j, "applicants": len(apps), "by_status": {s: sum(1 for a in apps if a["status"] == s) for s in STATUSES if any(a["status"] == s for a in apps)}})
    return sorted(out, key=lambda j: j["created_at"], reverse=True)


# ------------------------------------------------------------------ saved jobs
@router.get("/saved-jobs")
def saved_jobs(user: dict = Depends(member)):
    ids = {s["job_id"] for s in store.data["saved_jobs"] if s["user_id"] == user["id"]}
    apps = {a["job_id"]: a for a in store.data["applications"] if a["user_id"] == user["id"]}
    return [_job_view(j, user, apps, ids) for j in store.data["jobs"] if j["id"] in ids]


@router.put("/saved-jobs/{job_id}")
def save_job(job_id: str, user: dict = Depends(member)):
    with store.tx() as db:
        if not store.find("jobs", id=job_id):
            raise HTTPException(404, "Job not found")
        if not any(s["job_id"] == job_id and s["user_id"] == user["id"] for s in db["saved_jobs"]):
            db["saved_jobs"].append({"user_id": user["id"], "job_id": job_id, "saved_at": now_iso()})
    return {"saved": True}


@router.delete("/saved-jobs/{job_id}")
def unsave_job(job_id: str, user: dict = Depends(member)):
    with store.tx() as db:
        db["saved_jobs"] = [s for s in db["saved_jobs"] if not (s["job_id"] == job_id and s["user_id"] == user["id"])]
    return {"saved": False}


# ---------------------------------------------------------------- applications
def _applicant_summary(u: dict, job: dict | None = None) -> dict:
    p = u["profile"]
    out = {**public_user(u), "email": u["email"], "phone": p.get("personal_phone", ""), "skills": p.get("skills", []), "years": total_years(p),
           "education_level": education_level(p), "desired_role": p.get("desired_role", ""), "verified_skills": [v["skill"] for v in p.get("verified_skills", [])]}
    if job:
        out["match"] = job_match(p, job)
    return out


@router.post("/applications")
def apply(body: dict[str, Any], user: dict = Depends(require("job seeker"))):
    note = str(body.get("cover_note", "")).strip()[:3000]
    with store.tx() as db:
        job = store.find("jobs", id=body.get("job_id"))
        if not job:
            raise HTTPException(404, "Job not found")
        if job["status"] != "open":
            raise HTTPException(400, "This job is no longer accepting applications")
        if any(a["job_id"] == job["id"] and a["user_id"] == user["id"] for a in db["applications"]):
            raise HTTPException(409, "You already applied to this role")
        if not user["profile"].get("skills"):
            raise HTTPException(400, "Add your skills to your profile before applying so recruiters can assess your fit")
        item = {"id": uid(), "user_id": user["id"], "job_id": job["id"], "job_title": job["title"], "company": job["company"], "candidate_name": user["name"],
                "status": "Application sent", "cover_note": note, "created_at": now_iso(), "updated_at": now_iso(),
                "history": [{"status": "Application sent", "at": now_iso()}]}
        db["applications"].append(item)
        notify(db, user["id"], "Application received", f"Your application for {job['title']} at {job['company']} has been sent.", "application", "applications")
        notify(db, job["posted_by"], "New application", f"{user['name']} applied for {job['title']}.", "application", "applicants")
    return item


@router.get("/applications")
def applications(job_id: str = "", status: str = "", user: dict = Depends(member)):
    rows = store.data["applications"]
    if user["role"] == "job seeker":
        rows = [a for a in rows if a["user_id"] == user["id"]]
    elif user["role"] in ("recruiter", "administrator"):
        owned = {j["id"] for j in store.data["jobs"] if user["role"] == "administrator" or j["posted_by"] == user["id"]}
        rows = [a for a in rows if a["job_id"] in owned]
    else:
        raise HTTPException(403, "This action is not available for your account role")
    if job_id:
        rows = [a for a in rows if a["job_id"] == job_id]
    if status:
        rows = [a for a in rows if a["status"] == status]
    out = []
    for a in sorted(rows, key=lambda r: r["updated_at"], reverse=True):
        job = store.find("jobs", id=a["job_id"])
        view = {**a, "job": {k: job[k] for k in ("id", "title", "company", "location", "type", "status")} if job else None}
        if user["role"] != "job seeker":
            applicant = store.find("users", id=a["user_id"])
            if applicant:
                view["applicant"] = _applicant_summary(applicant, job)
        out.append(view)
    return out


@router.patch("/applications/{app_id}")
def update_application(app_id: str, body: dict[str, str], user: dict = Depends(require("recruiter", "administrator"))):
    status = body.get("status")
    if status not in STATUSES[1:]:
        raise HTTPException(400, "Choose a valid application status")
    with store.tx() as db:
        item = store.find("applications", id=app_id)
        if not item:
            raise HTTPException(404, "Application not found")
        job = _owned_job(item["job_id"], user)
        item["status"] = status
        item["updated_at"] = now_iso()
        item["history"].append({"status": status, "at": now_iso()})
        notify(db, item["user_id"], "Application update", f"Your application for {job['title']} at {job['company']} is now: {status}.", "application", "applications")
    return item


@router.delete("/applications/{app_id}")
def withdraw(app_id: str, user: dict = Depends(require("job seeker"))):
    with store.tx() as db:
        item = next((a for a in db["applications"] if a["id"] == app_id and a["user_id"] == user["id"]), None)
        if not item:
            raise HTTPException(404, "Application not found")
        db["applications"].remove(item)
    return {"ok": True}


@router.get("/applicants/{user_id}")
def applicant_profile(user_id: str, user: dict = Depends(require("recruiter", "administrator"))):
    """Full seeker profile for a recruiter — only if they applied to one of the recruiter's jobs or opted in to be found."""
    target = store.find("users", id=user_id)
    if not target or target["role"] != "job seeker" or target["status"] != "active":
        raise HTTPException(404, "Candidate not found")
    mine = {j["id"] for j in store.data["jobs"] if user["role"] == "administrator" or j["posted_by"] == user["id"]}
    applied = any(a["user_id"] == user_id and a["job_id"] in mine for a in store.data["applications"])
    if not applied and not target["profile"].get("visible_to_recruiters", True):
        raise HTTPException(403, "This candidate keeps their profile private")
    p = target["profile"]
    return {**_applicant_summary(target), "about": p.get("about", ""), "education": p.get("education", []), "experience": p.get("experience", []),
            "languages": p.get("languages", []), "certifications": p.get("certifications", []), "links": p.get("links", {}), "projects": p.get("projects", []),
            "applied": applied, "email": target["email"] if applied else ""}
