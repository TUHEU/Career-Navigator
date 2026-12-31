"""Innovation features: verified skills (quizzes), career score & badges, public profile with QR/PDF, smart mentor matching, job-post writer."""
from __future__ import annotations

import random
import re
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from ..ai import cvgen, exports, jobtext
from ..ai.quizbank import BANK
from ..security import current_user, member, now_iso, optional_user, require, uid
from ..store import store
from ..utils import completeness, norm, public_user

router = APIRouter(tags=["innovation"])
seeker = require("job seeker")
PASS_SCORE = 4  # out of 5


# ----------------------------------------------------------------- verified skills
@router.get("/skills/quiz/catalog")
def quiz_catalog(user: dict = Depends(seeker)):
    mine = {v["skill"]: v for v in user["profile"].get("verified_skills", [])}
    return [{"skill": s, "questions": len(q), "verified": mine.get(s)} for s, q in BANK.items()]


@router.post("/skills/quiz/start")
def quiz_start(body: dict[str, Any], user: dict = Depends(seeker)):
    skill = body.get("skill")
    if skill not in BANK:
        raise HTTPException(404, "No quiz is available for this skill yet")
    now = datetime.now(timezone.utc)
    recent = [a for a in store.data["quiz_attempts"] if a["user_id"] == user["id"] and a["skill"] == skill and not a["passed"] and a.get("submitted_at")]
    if recent and datetime.fromisoformat(max(a["submitted_at"] for a in recent)) > now - timedelta(minutes=5):
        raise HTTPException(429, "Take a short break and review the topic — you can retry in 5 minutes")
    rng = random.Random()
    questions, answers = [], []
    for q, opts, correct in rng.sample(BANK[skill], len(BANK[skill])):
        order = list(range(len(opts))); rng.shuffle(order)
        questions.append({"question": q, "options": [opts[i] for i in order]}); answers.append(order.index(correct))
    with store.tx() as db:
        attempt = {"id": uid(), "user_id": user["id"], "skill": skill, "answers": answers, "created_at": now_iso(), "submitted_at": None, "passed": False}
        db["quiz_attempts"].append(attempt)
        del db["quiz_attempts"][:-500]
    return {"attempt_id": attempt["id"], "skill": skill, "questions": questions, "pass_score": PASS_SCORE}


@router.post("/skills/quiz/submit")
def quiz_submit(body: dict[str, Any], user: dict = Depends(seeker)):
    with store.tx() as db:
        a = next((x for x in db["quiz_attempts"] if x["id"] == body.get("attempt_id") and x["user_id"] == user["id"]), None)
        if not a or a["submitted_at"]:
            raise HTTPException(404, "This quiz attempt is no longer available")
        given = body.get("answers")
        if not isinstance(given, list) or len(given) != len(a["answers"]):
            raise HTTPException(400, "Answer every question")
        score = sum(1 for g, c in zip(given, a["answers"]) if g == c)
        a["submitted_at"], a["passed"], a["score"] = now_iso(), score >= PASS_SCORE, score
        result = {"score": score, "total": len(a["answers"]), "passed": a["passed"], "correct": a["answers"]}
        if a["passed"]:
            p = user["profile"]
            ver = [v for v in p.get("verified_skills", []) if v["skill"] != a["skill"]]
            ver.append({"skill": a["skill"], "score": score, "total": len(a["answers"]), "date": now_iso()[:10]})
            p["verified_skills"] = ver
            if a["skill"].casefold() not in {s.casefold() for s in p.get("skills", [])}:
                p.setdefault("skills", []).append(a["skill"])
            from ..security import notify
            notify(db, user["id"], "Skill verified ✔", f"You verified {a['skill']} with {score}/{len(a['answers'])}. Recruiters can see the badge.", "info", "studio")
    return result


# --------------------------------------------------------------- career score
@router.get("/me/progress")
def progress(user: dict = Depends(seeker)):
    p, db, uid_ = user["profile"], store.data, user["id"]
    comp = completeness(user)["percent"]
    apps = sum(1 for a in db["applications"] if a["user_id"] == uid_)
    cvs = sum(1 for r in db["resumes"] if r["user_id"] == uid_)
    mentored = sum(1 for r in db["mentor_requests"] if r["requester_id"] == uid_ and r["status"] in ("Accepted", "Completed"))
    posts = sum(1 for x in db["posts"] if x["author_id"] == uid_)
    verified = len(p.get("verified_skills", []))
    practices = p.get("stats", {}).get("interviews", 0)
    public = bool(p.get("public_enabled"))
    parts = [("Profile completeness", round(comp * 0.30), 30, "profile"), ("Verified skills", min(15, 5 * verified), 15, "studio"), ("A saved CV", 10 if cvs else 0, 10, "resume"),
             ("Applications sent", min(10, 5 * apps), 10, "jobs"), ("Mentorship", 10 if mentored else 0, 10, "mentors"), ("Interview practice", min(10, 2 * practices), 10, "studio"),
             ("Community", 5 if posts else 0, 5, "community"), ("Public profile", 10 if public else 0, 10, "profile")]
    score = sum(x[1] for x in parts)
    level = ("Explorer", 0) if score < 25 else ("Navigator", 25) if score < 50 else ("Pathfinder", 50) if score < 75 else ("Captain", 75)
    nxt = {"Explorer": 25, "Navigator": 50, "Pathfinder": 75, "Captain": 100}[level[0]]
    badges = [("profile-pro", "Profile pro", "Complete 90% of your profile", comp >= 90), ("first-cv", "CV maker", "Save your first CV", cvs > 0), ("first-app", "First step", "Send your first application", apps > 0),
              ("verified", "Verified", "Pass a skill quiz", verified > 0), ("mentored", "Mentored", "Get a mentor to accept you", mentored > 0), ("interview", "Interview ready", "Practise 5 interview answers", practices >= 5),
              ("shared", "Visible", "Turn on your public profile", public), ("voice", "Community voice", "Write a community post", posts > 0)]
    todo = sorted((x for x in parts if x[1] < x[2]), key=lambda x: -(x[2] - x[1]))[:3]
    return {"score": score, "level": level[0], "next_level_at": nxt, "parts": [{"label": a, "points": b, "max": c, "page": d} for a, b, c, d in parts],
            "badges": [{"id": a, "name": b, "hint": c, "earned": d} for a, b, c, d in badges],
            "next_actions": [{"label": a, "gain": c - b, "page": d} for a, b, c, d in todo]}


# ---------------------------------------------------------------- public profile
def _slug(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", norm(name)).strip("-")[:30] or "member"
    while True:
        s = f"{base}-{uid()[:4]}"
        if not any(u["profile"].get("public_slug") == s for u in store.data["users"]):
            return s


@router.put("/profile/public")
def set_public(body: dict[str, Any], user: dict = Depends(seeker)):
    with store.tx():
        p = user["profile"]
        p["public_enabled"] = bool(body.get("enabled", p.get("public_enabled", False)))
        if "show_contact" in body:
            p["public_show_contact"] = bool(body["show_contact"])
        if body.get("template") in exports.TEMPLATES:
            p["public_template"] = body["template"]
        if p["public_enabled"] and not p.get("public_slug"):
            p["public_slug"] = _slug(user["name"])
    p = user["profile"]
    return {"enabled": p.get("public_enabled", False), "slug": p.get("public_slug"), "show_contact": p.get("public_show_contact", False), "template": p.get("public_template", "modern"),
            "views": p.get("public_views", 0)}


def _by_slug(slug: str) -> dict:
    u = next((u for u in store.data["users"] if u["profile"].get("public_slug") == slug and u["profile"].get("public_enabled") and u["status"] == "active"), None)
    if not u:
        raise HTTPException(404, "This profile is not public")
    return u


@router.get("/public/{slug}")
def public_profile(slug: str):
    u = _by_slug(slug)
    p = u["profile"]
    with store.tx():
        p["public_views"] = p.get("public_views", 0) + 1
    out = {"name": u["name"], "headline": p.get("headline", ""), "about": p.get("about", ""), "location": p.get("location", ""), "picture": p.get("picture", ""), "skills": p.get("skills", []),
           "verified_skills": p.get("verified_skills", []), "education": p.get("education", []), "experience": p.get("experience", []), "projects": p.get("projects", []),
           "languages": p.get("languages", []), "certifications": p.get("certifications", []), "links": p.get("links", {}), "template": p.get("public_template", "modern"), "spec": {"id": p.get("public_template", "modern"), **exports.TEMPLATES.get(p.get("public_template", "modern"), exports.TEMPLATES["modern"])}, "open_to_work": p.get("open_to_work", True)}
    if p.get("public_show_contact"):
        out["email"], out["phone"] = u["email"], p.get("personal_phone", "")
    return out


@router.get("/public/{slug}/cv.pdf")
def public_cv(slug: str, template: str = ""):
    u = _by_slug(slug)
    p = u["profile"]
    data = cvgen.resume_from_profile(u)
    if not p.get("public_show_contact"):
        data["email"] = data["phone"] = ""
    tpl = template if template in exports.TEMPLATES else p.get("public_template", "modern")
    if p.get("picture"):
        data["photo"] = p["picture"]
    return Response(exports.to_pdf(data, tpl, photo=bool(p.get("picture"))), media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{slug}-CV.pdf"'})


# ------------------------------------------------------------ smart mentor match
@router.get("/mentors/recommend")
def recommend_mentors(user: dict = Depends(seeker)):
    p = user["profile"]
    want = set(norm(" ".join([*(p.get("skills") or []), p.get("desired_role", ""), p.get("headline", "")])).split()) - {"and", "the", "of", "developer"}
    taken = {r["mentor_id"] for r in store.data["mentor_requests"] if r["requester_id"] == user["id"] and r["status"] in ("Pending", "Accepted")}
    out = []
    for m in store.data["users"]:
        if m["role"] != "mentor" or m["status"] != "active" or not m.get("verified") or m["id"] in taken:
            continue
        mp = m["profile"]
        focus = norm(" ".join(mp.get("focus", [])))
        text = norm(" ".join([mp.get("title", ""), mp.get("bio", ""), focus]))
        shared_focus = sorted({w for w in want if w in set(focus.split())})
        shared_text = sorted({w for w in want if len(w) > 3 and w in text} - set(shared_focus))
        mentees = sum(1 for r in store.data["mentor_requests"] if r["mentor_id"] == m["id"] and r["status"] == "Accepted")
        score = min(100, 40 * min(2, len(shared_focus)) + 12 * min(3, len(shared_text)) + (8 if mp.get("availability") else 0) + min(6, mentees * 2) + min(10, mp.get("years_experience", 0)))
        reasons = ([f"Focus areas you share: {', '.join(shared_focus[:3])}"] if shared_focus else []) + ([f"Mentions {', '.join(shared_text[:3])} in their profile"] if shared_text else []) \
            + ([f"{mp['years_experience']} years of experience"] if mp.get("years_experience", 0) >= 8 else []) + ([f"Available: {mp['availability']}"] if mp.get("availability") else [])
        out.append({**public_user(m), "match": score, "reasons": reasons[:3]})
    return sorted(out, key=lambda x: -x["match"])[:4]


# ------------------------------------------------------------- AI job-post writer
@router.post("/jobs/generate-description")
def generate_description(body: dict[str, Any], user: dict = Depends(require("recruiter", "administrator"))):
    title = str(body.get("title", "")).strip()
    if len(title) < 3:
        raise HTTPException(400, "Enter the job title first")
    skills = [str(s) for s in (body.get("skills") or [])][:12]
    return jobtext.generate(title, skills, str(body.get("level", "Junior")), str(body.get("type", "Full-time")), str(body.get("company") or user["profile"].get("company", "Our company")), str(body.get("language", "en")))
