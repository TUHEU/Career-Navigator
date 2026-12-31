"""Career Studio: CV analysis, learning paths, study plans, job fit, interview coach, courses."""
from __future__ import annotations

import asyncio
import base64
import re
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from ..ai import llm
from ..compute import call
from ..security import current_user
from ..store import store
from ..utils import education_level, norm, total_years

router = APIRouter(prefix="/career", tags=["career"])


@router.get("/meta")
def meta(user: dict = Depends(current_user)):
    return {**call("career_meta"), "ai": llm.status()}


def _have_raw(body: dict, user: dict) -> list[str]:
    raw = body.get("have")
    return list(user["profile"].get("skills", [])) if raw is None else list(raw)


@router.post("/analyze")
def analyze(body: dict[str, Any], user: dict = Depends(current_user)):
    return call("career_analyze", {"text": str(body.get("text", ""))})


@router.post("/upload")
async def upload(file: UploadFile = File(...), user: dict = Depends(current_user)):
    data = await file.read(5_000_001)
    if len(data) > 5_000_000:
        raise HTTPException(413, "CV upload must be under 5 MB")
    return await asyncio.to_thread(call, "career_upload", {"data_b64": base64.b64encode(data).decode()})


@router.post("/path")
def path(body: dict[str, Any], user: dict = Depends(current_user)):
    return call("career_path", {"have": _have_raw(body, user), "role": body.get("role")})


@router.post("/plan")
def plan(body: dict[str, Any], user: dict = Depends(current_user)):
    return call("career_plan", {"have": _have_raw(body, user), "weeks": body.get("weeks", 8)})


@router.post("/fit")
def fit(body: dict[str, Any], user: dict = Depends(current_user)):
    p = user["profile"]
    try:
        years = float(body.get("years", total_years(p)))
    except (TypeError, ValueError):
        raise HTTPException(400, "Years must be a number")
    edu = body.get("education") if body.get("education") in ("secondary", "bachelor", "master") else education_level(p)
    return call("career_fit", {"have": _have_raw(body, user), "years": years, "education": edu})


# --------------------------------------------------------------------- interview
@router.post("/interview/question")
def question(body: dict[str, Any], user: dict = Depends(current_user)):
    return call("interview_question", {"have": _have_raw({}, user), "role": body.get("role"), "kind": body.get("kind", "behavioral"), "previous": body.get("previous")})


@router.post("/interview/feedback")
def feedback(body: dict[str, Any], user: dict = Depends(current_user)):
    answer = str(body.get("answer", "")).strip()
    if len(answer) < 20:
        raise HTTPException(400, "Write at least 20 characters so the coach can give useful feedback")
    words = re.findall(r"[\w']+", answer.casefold())
    action = any(w in words for w in ("built", "created", "led", "designed", "implemented", "fixed", "solved", "organized", "organised", "analysed", "analyzed", "developed", "wrote", "tested", "deployed", "learned", "j'ai", "conçu", "développé"))
    result = bool(re.search(r"\d+\s*%?", answer)) or any(w in words for w in ("result", "improved", "reduced", "increased", "delivered", "completed", "saved", "learned", "résultat"))
    situation = any(w in words for w in ("when", "during", "while", "project", "team", "company", "school", "university", "lors", "pendant"))
    first_person = words.count("i") + words.count("my") + words.count("je") + words.count("mon")
    score = min(100, 30 + min(25, len(words) // 4) + (15 if action else 0) + (15 if result else 0) + (8 if situation else 0) + (7 if first_person >= 3 else 0))
    strengths, tips = [], []
    (strengths if len(words) >= 45 else tips).append("You gave enough detail to explain your example." if len(words) >= 45 else "Add more context: where, when and what was at stake (aim for 60+ words).")
    (strengths if action else tips).append("You described concrete actions you took." if action else "Name the specific steps you took, using “I” statements and action verbs.")
    (strengths if result else tips).append("You included an outcome or lesson." if result else "Finish with the result — a number, a decision or what you learned.")
    if not situation:
        tips.append("Start by setting the scene (the situation and your task).")
    if user["role"] != "guest":
        with store.tx():
            st = user["profile"].setdefault("stats", {}); st["interviews"] = st.get("interviews", 0) + 1
    out = {"score": score, "strengths": strengths, "suggestions": tips, "framework": ["Situation", "Task", "Action", "Result"], "source": "career-engine"}
    if llm.provider_name() != "offline":
        text = llm.complete("You are a kind, concrete interview coach. Give feedback in 4 short bullet points (strength, improvement, improved opening sentence, final tip). Do not invent facts.",
                            [{"role": "user", "content": f"Question: {body.get('question', '')}\nAnswer: {answer[:2500]}"}], max_tokens=350)
        if text:
            out.update({"coach": text, "source": llm.status()["provider"]})
    return out


# ------------------------------------------------------------------------ courses
COURSES = [
    {"id": "c1", "title": "Python for Everybody", "platform": "Coursera", "level": "Beginner", "skills": ["Python"], "url": "https://www.coursera.org/specializations/python"},
    {"id": "c2", "title": "SQL for Data Analysis", "platform": "Mode / Udacity", "level": "Beginner", "skills": ["SQL"], "url": "https://mode.com/sql-tutorial/"},
    {"id": "c3", "title": "freeCodeCamp: JavaScript Algorithms & Data Structures", "platform": "freeCodeCamp", "level": "Beginner", "skills": ["JavaScript"], "url": "https://www.freecodecamp.org/learn/javascript-algorithms-and-data-structures-v8/"},
    {"id": "c4", "title": "React — Official Learn Guide", "platform": "react.dev", "level": "Beginner", "skills": ["React", "JavaScript"], "url": "https://react.dev/learn"},
    {"id": "c5", "title": "Flutter — Write your first app", "platform": "flutter.dev", "level": "Beginner", "skills": ["Flutter", "Dart"], "url": "https://docs.flutter.dev/get-started/codelab"},
    {"id": "c6", "title": "Flask Mega-Tutorial", "platform": "Miguel Grinberg", "level": "Intermediate", "skills": ["Flask", "Python", "REST APIs"], "url": "https://blog.miguelgrinberg.com/post/the-flask-mega-tutorial-part-i-hello-world"},
    {"id": "c7", "title": "Docker Getting Started", "platform": "docs.docker.com", "level": "Beginner", "skills": ["Docker"], "url": "https://docs.docker.com/get-started/"},
    {"id": "c8", "title": "Pro Git (free book)", "platform": "git-scm.com", "level": "Beginner", "skills": ["Git"], "url": "https://git-scm.com/book/en/v2"},
    {"id": "c9", "title": "Linux Journey", "platform": "linuxjourney.com", "level": "Beginner", "skills": ["Linux", "Bash scripting"], "url": "https://linuxjourney.com/"},
    {"id": "c10", "title": "Machine Learning Crash Course", "platform": "Google", "level": "Intermediate", "skills": ["Machine Learning", "Python"], "url": "https://developers.google.com/machine-learning/crash-course"},
    {"id": "c11", "title": "Google UX Design Certificate", "platform": "Coursera", "level": "Beginner", "skills": ["UI/UX design", "Figma"], "url": "https://www.coursera.org/professional-certificates/google-ux-design"},
    {"id": "c12", "title": "Odoo Developer Documentation", "platform": "odoo.com", "level": "Intermediate", "skills": ["Odoo development", "Python", "ERP concepts"], "url": "https://www.odoo.com/documentation/17.0/developer.html"},
    {"id": "c13", "title": "TryHackMe — Pre-Security path", "platform": "TryHackMe", "level": "Beginner", "skills": ["Cybersecurity basics", "Networking", "Linux"], "url": "https://tryhackme.com/path/outline/presecurity"},
    {"id": "c14", "title": "Microsoft Learn: Power BI", "platform": "Microsoft Learn", "level": "Beginner", "skills": ["Power BI", "Data visualisation", "Excel"], "url": "https://learn.microsoft.com/training/powerplatform/power-bi"},
    {"id": "c15", "title": "Career communication & interview skills", "platform": "Coursera", "level": "All levels", "skills": ["Professional communication"], "url": "https://www.coursera.org/search?query=job%20interview"},
    {"id": "c16", "title": "Spring Boot Guides", "platform": "spring.io", "level": "Intermediate", "skills": ["Java", "Spring Boot", "REST APIs"], "url": "https://spring.io/guides"},
    {"id": "c17", "title": "TypeScript Handbook", "platform": "typescriptlang.org", "level": "Intermediate", "skills": ["TypeScript", "JavaScript"], "url": "https://www.typescriptlang.org/docs/handbook/intro.html"},
    {"id": "c18", "title": "Kubernetes Basics", "platform": "kubernetes.io", "level": "Intermediate", "skills": ["Kubernetes", "Docker", "Cloud (AWS/Azure)"], "url": "https://kubernetes.io/docs/tutorials/kubernetes-basics/"},
]


@router.get("/courses")
def courses(q: str = "", user: dict = Depends(current_user)):
    mine = {norm(s) for s in user["profile"].get("skills", [])}
    terms = [t for t in norm(q).split() if t]
    out = []
    for c in COURSES:
        hay = norm(" ".join([c["title"], c["platform"], *c["skills"]]))
        if any(t not in hay for t in terms):
            continue
        out.append({**c, "recommended": bool(c["skills"]) and not all(norm(s) in mine for s in c["skills"]) and any(norm(s) in mine or True for s in c["skills"]), "known": sum(1 for s in c["skills"] if norm(s) in mine)})
    # recommend courses that extend what the user already partly knows, else beginners
    for c in out:
        c["recommended"] = 0 < c["known"] < len(c["skills"]) or (c["known"] == 0 and c["level"] in ("Beginner", "All levels") and bool(mine))
    return sorted(out, key=lambda c: (not c["recommended"], -c["known"], c["title"]))
