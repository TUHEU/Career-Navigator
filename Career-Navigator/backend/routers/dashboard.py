"""Role-specific dashboards."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends

from ..security import current_user
from ..store import store
from ..utils import completeness, job_match, public_user
from .jobs import STATUSES, _job_view

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard")
def dashboard(user: dict = Depends(current_user)):
    db, role = store.data, user["role"]
    open_jobs = [j for j in db["jobs"] if j["status"] == "open"]
    if role == "guest":
        return {"role": role, "stats": {"jobs": len(open_jobs), "mentors": sum(1 for u in db["users"] if u["role"] == "mentor" and u["status"] == "active"),
                                       "companies": len({j["company"] for j in open_jobs})},
                "featured": [{k: j[k] for k in ("id", "title", "company", "location", "type", "level", "skills")} for j in open_jobs[:5]]}
    if role == "job seeker":
        apps = [a for a in db["applications"] if a["user_id"] == user["id"]]
        applied = {a["job_id"]: a for a in apps}
        saved = {s["job_id"] for s in db["saved_jobs"] if s["user_id"] == user["id"]}
        ranked = sorted(((job_match(user["profile"], j), j) for j in open_jobs if j["id"] not in applied), key=lambda t: -t[0]["score"])[:5]
        reqs = [r for r in db["mentor_requests"] if r["requester_id"] == user["id"]]
        comp = completeness(user)
        steps = []
        if comp["percent"] < 100:
            steps.append({"text": "Complete your profile to unlock better matches", "page": "profile"})
        if not user["profile"].get("skills"):
            steps.append({"text": "Add your skills so we can match you with jobs", "page": "profile"})
        if not any(r["user_id"] == user["id"] for r in db["resumes"]):
            steps.append({"text": "Generate your first CV with AI", "page": "resume"})
        if not apps:
            steps.append({"text": "Apply to your first job or internship", "page": "jobs"})
        if not reqs:
            steps.append({"text": "Ask a mentor for guidance", "page": "mentors"})
        return {"role": role, "completeness": comp,
                "stats": {"applications": len(apps), "active": sum(1 for a in apps if a["status"] in ("Under review", "Shortlisted", "Interview", "Offer")), "saved": len(saved),
                          "interviews": sum(1 for a in apps if a["status"] == "Interview"), "mentorships": sum(1 for r in reqs if r["status"] == "Accepted")},
                "recommended": [{**_job_view(j, user, applied, saved)} for _, j in ranked], "next_steps": steps[:4],
                "recent_applications": sorted(apps, key=lambda a: a["updated_at"], reverse=True)[:4]}
    if role == "recruiter":
        mine = [j for j in db["jobs"] if j["posted_by"] == user["id"]]
        ids = {j["id"] for j in mine}
        apps = [a for a in db["applications"] if a["job_id"] in ids]
        week = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
        recent = []
        for a in sorted(apps, key=lambda a: a["created_at"], reverse=True)[:6]:
            u = store.find("users", id=a["user_id"]); job = store.find("jobs", id=a["job_id"])
            if u and job:
                recent.append({**a, "applicant": {**public_user(u), "skills": u["profile"].get("skills", [])[:5], "match": job_match(u["profile"], job)}})
        return {"role": role, "completeness": completeness(user),
                "stats": {"open_jobs": sum(1 for j in mine if j["status"] == "open"), "applicants": len(apps), "new_this_week": sum(1 for a in apps if a["created_at"] > week),
                          "shortlisted": sum(1 for a in apps if a["status"] in ("Shortlisted", "Interview", "Offer")), "hired": sum(1 for a in apps if a["status"] == "Hired")},
                "pipeline": {s: sum(1 for a in apps if a["status"] == s) for s in STATUSES}, "recent_applications": recent,
                "top_jobs": sorted(({"id": j["id"], "title": j["title"], "status": j["status"], "applicants": sum(1 for a in apps if a["job_id"] == j["id"])} for j in mine), key=lambda j: -j["applicants"])[:5]}
    if role == "mentor":
        reqs = [r for r in db["mentor_requests"] if r["mentor_id"] == user["id"]]
        pending = []
        for r in reqs:
            if r["status"] == "Pending":
                m = store.find("users", id=r["requester_id"])
                pending.append({**r, "mentee": public_user(m) if m else None})
        mentees = []
        for r in reqs:
            if r["status"] == "Accepted":
                m = store.find("users", id=r["requester_id"])
                if m:
                    mentees.append({**public_user(m), "thread_id": r.get("thread_id"), "skills": m["profile"].get("skills", [])[:5], "desired_role": m["profile"].get("desired_role", "")})
        return {"role": role, "completeness": completeness(user),
                "stats": {"pending": len(pending), "mentees": len(mentees), "completed": sum(1 for r in reqs if r["status"] == "Completed"), "total": len(reqs)},
                "pending": pending[:5], "mentees": mentees[:6]}
    users = db["users"]
    return {"role": role, "stats": {"users": sum(1 for u in users if not u.get("guest")), "job seekers": sum(1 for u in users if u["role"] == "job seeker"),
                                   "recruiters": sum(1 for u in users if u["role"] == "recruiter"), "mentors": sum(1 for u in users if u["role"] == "mentor"),
                                   "open jobs": len(open_jobs), "applications": len(db["applications"]), "posts": len(db["posts"]),
                                   "feedback": sum(1 for f in db["feedback"] if f["status"] == "new"), "flagged": sum(1 for p in db["posts"] if p.get("flagged"))},
            "recent_users": [public_user(u) | {"created_at": u["created_at"]} for u in sorted((u for u in users if not u.get("guest")), key=lambda u: u["created_at"], reverse=True)[:6]],
            "audit": db["audit_log"][-8:][::-1]}
