"""Shared helpers: skill matching, public profiles, profile completeness."""
from __future__ import annotations

import re
import unicodedata
from datetime import date
from functools import lru_cache
from typing import Any

from .engine import get_engine


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9+#.]+", " ", text.casefold()).strip()


@lru_cache(maxsize=1)
def _alias_index() -> dict[str, str]:
    index: dict[str, str] = {}
    for sid, s in get_engine().career.skills.items():
        index[norm(s["name"])] = sid
        index[norm(sid.replace("_", " "))] = sid
        for a in s.get("aliases", []):
            index[norm(a)] = sid
    return index


def skill_ids(names) -> list[str]:
    idx = _alias_index()
    out: list[str] = []
    for n in names or []:
        sid = idx.get(norm(n))
        if sid and sid not in out:
            out.append(sid)
    return out


def skill_name(sid: str) -> str:
    return get_engine().career.skills.get(sid, {}).get("name", sid)


def skills_in_text(text: str) -> list[str]:
    """Skill ids mentioned in free text (uses the engine's CV reader)."""
    try:
        return [s["id"] for s in get_engine().cv.analyze(text)["skills"] if not s.get("implied")]
    except Exception:
        return []


def total_years(profile: dict) -> float:
    years = 0.0
    for e in profile.get("experience") or []:
        try:
            start = int(str(e.get("start", ""))[:4]); end = int(str(e.get("end", ""))[:4]) if e.get("end") and not e.get("current") else date.today().year
            years += max(0, end - start)
        except ValueError:
            continue
    return years


def education_level(profile: dict) -> str:
    text = " ".join(f"{e.get('degree', '')} {e.get('field', '')}" for e in profile.get("education") or []).casefold()
    if any(k in text for k in ("master", "msc", "m.sc", "ingenieur", "engineer", "mba", "phd", "doctor")):
        return "master"
    if any(k in text for k in ("bachelor", "licence", "bsc", "b.sc", "degree", "bts", "hnd", "level 4", "niveau 4")):
        return "bachelor"
    return "bachelor" if text.strip() else "secondary"


def job_match(profile: dict, job: dict) -> dict[str, Any]:
    """Transparent skill-overlap match between a seeker profile and a job posting."""
    have_names = {norm(s) for s in profile.get("skills") or []}
    have_ids = set(skill_ids(profile.get("skills") or []))
    career = get_engine().career
    implied = career.closure(have_ids) if have_ids else set()

    def covered(name: str) -> bool:
        n = norm(name)
        if n in have_names:
            return True
        sid = skill_ids([name])
        return bool(sid and sid[0] in implied)

    required = job.get("skills") or []
    nice = job.get("nice_skills") or []
    matched = [s for s in required if covered(s)]
    missing = [s for s in required if s not in matched]
    req_ratio = len(matched) / len(required) if required else 0.5
    nice_ratio = (sum(1 for s in nice if covered(s)) / len(nice)) if nice else 0.0
    score = 100 * (0.8 * req_ratio + 0.2 * nice_ratio) if nice else 100 * req_ratio
    years = total_years(profile)
    min_years = job.get("min_years", 0) or 0
    if min_years and years < min_years:
        score -= min(15, 7 * (min_years - years))
    verified = [v["skill"] for v in profile.get("verified_skills", []) if norm(v["skill"]) in {norm(m) for m in matched}]
    score += min(6, 2 * len(verified))  # small, transparent bonus for skills proven by a quiz
    score = int(max(0, min(100, round(score))))
    return {"score": score, "matched": matched, "missing": missing, "verified": verified,
            "level": "Strong" if score >= 75 else "Good" if score >= 50 else "Developing"}


COMPLETENESS_FIELDS = {
    "job seeker": [("headline", 10), ("about", 10), ("location", 5), ("personal_phone", 5), ("skills", 20), ("education", 15),
                   ("experience", 15), ("languages", 5), ("desired_role", 5), ("picture", 5), ("links", 5)],
    "recruiter": [("company", 25), ("position", 10), ("company_about", 20), ("company_website", 10), ("industry", 10),
                  ("location", 10), ("personal_phone", 5), ("picture", 10)],
    "mentor": [("title", 15), ("company", 10), ("focus", 20), ("bio", 20), ("years_experience", 10), ("availability", 10),
               ("location", 5), ("linkedin", 5), ("picture", 5)],
}


def completeness(user: dict) -> dict[str, Any]:
    fields = COMPLETENESS_FIELDS.get(user["role"], [("picture", 100)])
    p = user.get("profile", {})
    total = sum(w for _, w in fields)
    got, todo = 0, []
    for key, weight in fields:
        v = p.get(key)
        if key == "links":
            v = any((p.get("links") or {}).values())
        if v:
            got += weight
        else:
            todo.append(key)
    return {"percent": round(100 * got / total) if total else 100, "todo": todo}


def public_user(u: dict) -> dict[str, Any]:
    p = u.get("profile", {})
    base = {"id": u["id"], "name": u["name"], "role": u["role"], "picture": p.get("picture", ""), "location": p.get("location", ""),
            "headline": p.get("headline", "")}
    if u["role"] == "mentor":
        base.update({"title": p.get("title", ""), "company": p.get("company", ""), "focus": p.get("focus", []),
                     "bio": p.get("bio", ""), "years_experience": p.get("years_experience", 0),
                     "availability": p.get("availability", ""), "linkedin": p.get("linkedin", "")})
    if u["role"] == "recruiter":
        base.update({"company": p.get("company", ""), "position": p.get("position", ""), "industry": p.get("industry", ""),
                     "company_website": p.get("company_website", ""), "company_about": p.get("company_about", "")})
    return base


def safe_user(u: dict) -> dict[str, Any]:
    keys = ("id", "name", "email", "role", "verified", "status", "demo", "guest", "profile", "preferences", "created_at", "last_login_at")
    return {k: u.get(k) for k in keys}


def initials(name: str) -> str:
    parts = [p for p in re.split(r"\s+", name.strip()) if p]
    return (parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")).upper() if parts else "?"


def clean_list(value, limit=40, maxlen=80) -> list[str]:
    if isinstance(value, str):
        value = [v for v in re.split(r"[,\n;]", value)]
    out: list[str] = []
    for v in value or []:
        s = str(v).strip()[:maxlen]
        if s and s.casefold() not in {x.casefold() for x in out}:
            out.append(s)
    return out[:limit]
