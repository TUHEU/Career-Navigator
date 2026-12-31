"""AI resume, cover-letter and text-polishing helpers (LLM when configured, rule-based otherwise)."""
from __future__ import annotations

import json
import re
from typing import Any

from ..utils import education_level, job_match, norm, total_years
from . import llm

WEAK_STARTS = [
    (r"^(was|were) responsible for\b", "Owned"), (r"^responsible for\b", "Owned"), (r"^(i )?worked on\b", "Built"), (r"^(i )?worked with\b", "Collaborated with"),
    (r"^(i )?did\b", "Delivered"), (r"^(i )?made\b", "Created"), (r"^(i )?was part of\b", "Contributed to"),
    (r"^(i )?participated in\b", "Contributed to"), (r"^(i )?used\b", "Applied"), (r"^(i )?fixed\b", "Resolved"), (r"^(i )?handled\b", "Managed"),
    (r"^(je )?(ai )?travaill[ée] sur\b", "Développé"), (r"^(j'ai )?aid[ée]\b", "Soutenu"),
]
ACTION_VERBS = ("built", "created", "developed", "designed", "led", "improved", "reduced", "increased", "automated", "launched", "implemented",
                "delivered", "optimised", "optimized", "managed", "analysed", "analyzed", "migrated", "integrated", "tested", "documented", "resolved",
                "mentored", "organised", "organized", "wrote", "deployed", "owned", "supported", "contributed", "collaborated", "applied", "développé",
                "conçu", "créé", "dirigé", "amélioré", "réduit", "automatisé")


def strengthen_bullet(text: str) -> str:
    t = re.sub(r"^[\-•*·▪\s]+", "", text.strip())
    if not t:
        return ""
    for pattern, repl in WEAK_STARTS:
        if re.match(pattern, t, flags=re.I):
            t = re.sub(pattern, repl, t, count=1, flags=re.I).strip()
            break
    t = t[0].upper() + t[1:]
    return t.rstrip(" ;,") if t.endswith(("..", ",", ";")) else t if t.endswith((".", "!")) else t + "."


def bullets_of(text: str) -> list[str]:
    parts = [p for p in re.split(r"[\n\r]+", text or "") if p.strip()]
    if len(parts) == 1:
        sentences = re.split(r"(?<=[.!?])\s+", parts[0].strip())
        if len(sentences) > 1:
            parts = sentences
    return [strengthen_bullet(p) for p in parts if p.strip()][:8]


def _years_phrase(years: float, fr: bool) -> str:
    if years >= 1:
        n = int(years)
        return (f"{n} an{'s' if n > 1 else ''} d’expérience" if fr else f"{n}+ year{'s' if n > 1 else ''} of experience")
    return "profil junior motivé" if fr else "motivated early-career profile"


def build_summary(profile: dict, job: dict | None, fr: bool, target: str = "") -> str:
    skills = profile.get("skills") or []
    if job:
        m = job_match(profile, job)
        top = (m["matched"] + [s for s in skills if s not in m["matched"]])[:4]
    else:
        top = skills[:4]
    role = target or (job or {}).get("title") or profile.get("desired_role") or profile.get("headline") or ("professionnel IT" if fr else "technology professional")
    years = total_years(profile)
    edu = (profile.get("education") or [{}])[0]
    studies = ""
    if edu.get("field") or edu.get("degree"):
        studies = (f" Formation : {edu.get('degree', '')} {edu.get('field', '')} ({edu.get('school', '')}).".replace("  ", " ") if fr else
                   f" Studied {edu.get('field') or edu.get('degree')} at {edu.get('school')}." if edu.get("school") else f" Background in {edu.get('field') or edu.get('degree')}.")
    skill_txt = ", ".join(top)
    if fr:
        s = f"{role.capitalize()} — {_years_phrase(years, True)}" + (f", spécialisé en {skill_txt}" if skill_txt else "") + "."
        s += studies + (f" Souhaite contribuer chez {job['company']} en apportant rigueur, esprit d’équipe et envie d’apprendre." if job else " Orienté résultats, collaboratif et en apprentissage continu.")
    else:
        s = f"{role[0].upper() + role[1:]} — {_years_phrase(years, False)}" + (f", skilled in {skill_txt}" if skill_txt else "") + "."
        s += studies + (f" Eager to contribute to {job['company']} with strong ownership, teamwork and a fast-learning mindset." if job else " Results-oriented, collaborative and always learning.")
    return s.strip()


def ats_check(data: dict, job: dict | None = None) -> dict[str, Any]:
    text = norm(json.dumps(data, ensure_ascii=False))
    tips, score = [], 25
    sections = {"summary": bool(data.get("summary")), "skills": bool(data.get("skills")), "experience": bool(data.get("experience")),
                "education": bool(data.get("education")), "contact": bool(data.get("email") and (data.get("phone") or data.get("location")))}
    score += 6 * sum(sections.values())
    for k, ok in sections.items():
        if not ok:
            tips.append(f"Add a {k} section.")
    bullets = [b for e in data.get("experience", []) for b in e.get("bullets", [])]
    if bullets:
        with_num = sum(1 for b in bullets if re.search(r"\d", b))
        score += 8 if with_num >= max(1, len(bullets) // 3) else 3
        if with_num < max(1, len(bullets) // 3):
            tips.append("Quantify results in your bullets (%, time saved, users, revenue).")
        verbs = sum(1 for b in bullets if b.split()[0].casefold().strip(",.") in ACTION_VERBS)
        score += 6 if verbs >= len(bullets) * 0.6 else 2
        if verbs < len(bullets) * 0.6:
            tips.append("Start each bullet with an action verb (built, improved, automated…).")
    else:
        tips.append("Add 2–4 bullets per experience describing what you achieved.")
    missing: list[str] = []
    if job:
        req = job.get("skills", []) + job.get("nice_skills", [])
        hit = [s for s in req if norm(s) in text]
        missing = [s for s in job.get("skills", []) if norm(s) not in text]
        score += round(30 * len(hit) / len(req)) if req else 15
        if missing:
            tips.append("Mention these required skills if you have them: " + ", ".join(missing[:5]) + ".")
    else:
        score += 15
    words = len(text.split())
    if words > 900:
        tips.append("Your CV is long — keep it to 1–2 pages."); score -= 5
    return {"score": max(0, min(100, score)), "sections": sections, "missing_keywords": missing, "tips": tips[:6]}


def resume_from_profile(user: dict, job: dict | None = None, fr: bool = False, target: str = "") -> dict[str, Any]:
    p = user.get("profile", {})
    skills = list(p.get("skills") or [])
    if job:
        m = job_match(p, job)
        skills = m["matched"] + [s for s in skills if s not in m["matched"]]
    exp = [{"id": e.get("id"), "title": e.get("title", ""), "company": e.get("company", ""), "location": e.get("location", ""), "start": e.get("start", ""),
            "end": e.get("end", ""), "current": bool(e.get("current")), "bullets": bullets_of(e.get("description", ""))} for e in p.get("experience") or []]
    data = {"name": user["name"], "email": user["email"], "phone": p.get("personal_phone", ""), "location": p.get("location", ""),
            "headline": target or (job or {}).get("title") or p.get("desired_role") or p.get("headline", ""),
            "summary": build_summary(p, job, fr, target), "skills": skills[:20], "experience": exp,
            "education": [{k: e.get(k, "") for k in ("school", "degree", "field", "start", "end", "details")} for e in p.get("education") or []],
            "projects": [{"title": x.get("title", ""), "description": x.get("description", ""), "url": x.get("url", ""), "skills": x.get("skills", [])} for x in p.get("projects") or []][:4],
            "languages": p.get("languages") or [], "certifications": p.get("certifications") or [], "links": p.get("links") or {}}
    return data


def generate_resume(user: dict, job: dict | None, language: str = "en", target: str = "", tone: str = "professional") -> dict[str, Any]:
    fr = language.startswith("fr")
    data = resume_from_profile(user, job, fr, target)
    source = "career-engine"
    if llm.provider_name() != "offline":
        polished = _llm_polish(data, job, fr, tone)
        if polished:
            data["summary"] = polished.get("summary") or data["summary"]
            for e, new in zip(data["experience"], polished.get("experience") or []):
                if isinstance(new, list) and new:
                    e["bullets"] = [str(b)[:240] for b in new][:6]
            source = llm.status()["provider"]
    return {"data": data, "ats": ats_check(data, job), "source": source}


def _llm_polish(data: dict, job: dict | None, fr: bool, tone: str) -> dict | None:
    system = ("You are an expert CV writer. Improve the candidate's professional summary and experience bullets. Keep every fact true: never invent employers, dates, tools or numbers. "
              "Write in " + ("French" if fr else "English") + f", {tone} tone, bullets start with action verbs. Reply with JSON only: "
              '{"summary": "...", "experience": [["bullet", ...], ...]} where experience has one list per experience in the same order.')
    payload = {"headline": data["headline"], "summary": data["summary"], "skills": data["skills"],
               "experience": [{"title": e["title"], "company": e["company"], "bullets": e["bullets"]} for e in data["experience"]],
               "target_job": {"title": job["title"], "skills": job["skills"]} if job else None}
    out = llm.complete(system, [{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}], max_tokens=900, temperature=0.3)
    if not out:
        return None
    try:
        return json.loads(out[out.index("{"): out.rindex("}") + 1])
    except (ValueError, json.JSONDecodeError):
        return None


def improve_text(text: str, kind: str, language: str = "en") -> dict[str, Any]:
    fr = language.startswith("fr")
    if llm.provider_name() != "offline":
        out = llm.complete("You improve CV text. Keep facts unchanged, never invent numbers. Return only the improved text, " + ("in French." if fr else "in English.") +
                           (" Use short bullet lines starting with action verbs." if kind == "bullets" else " Maximum 3 sentences."),
                           [{"role": "user", "content": text[:3000]}], max_tokens=500, temperature=0.3)
        if out:
            return {"text": out.strip(), "source": llm.status()["provider"]}
    if kind == "bullets":
        return {"text": "\n".join(bullets_of(text)), "source": "career-engine"}
    t = re.sub(r"\s+", " ", text).strip()
    t = re.sub(r"\b(very|really|just|basically|quite)\s+", "", t, flags=re.I)
    t = re.sub(r"^I am a\b", "", t).strip() or t
    return {"text": (t[0].upper() + t[1:]) if t else t, "source": "career-engine"}


def cover_letter(user: dict, job: dict, language: str = "en", tone: str = "professional") -> dict[str, Any]:
    fr = language.startswith("fr")
    p = user.get("profile", {})
    m = job_match(p, job)
    exp = (p.get("experience") or [{}])[0]
    skills = ", ".join((m["matched"] or p.get("skills") or [])[:4])
    if llm.provider_name() != "offline":
        out = llm.complete("Write a concise cover letter (max 220 words, 3 short paragraphs) in " + ("French" if fr else "English") + f", {tone} tone. Use only facts provided. No placeholders except the closing name.",
                           [{"role": "user", "content": json.dumps({"candidate": user["name"], "headline": p.get("headline"), "skills": p.get("skills"), "experience": p.get("experience"),
                                                                    "education": p.get("education"), "job": {k: job.get(k) for k in ("title", "company", "skills", "summary", "location")}}, ensure_ascii=False)}],
                           max_tokens=600, temperature=0.5)
        if out:
            return {"text": out.strip(), "source": llm.status()["provider"]}
    if fr:
        body = (f"Madame, Monsieur,\n\nJe vous écris pour postuler au poste de {job['title']} chez {job['company']}. "
                f"{p.get('headline') or 'Passionné par la technologie'}, je suis attiré par votre mission et par la possibilité de contribuer à des produits utilisés au quotidien.\n\n"
                + (f"Mon expérience en tant que {exp['title']} chez {exp['company']} m’a appris à livrer des résultats concrets. " if exp.get("title") else "Mes projets académiques et personnels m’ont appris à livrer des résultats concrets. ")
                + (f"Je maîtrise notamment {skills}, des compétences au cœur de ce poste." if skills else "Je suis motivé pour monter rapidement en compétences.")
                + f"\n\nJe serais ravi(e) d’échanger sur la façon dont je peux contribuer à l’équipe de {job['company']}. Merci de votre attention.\n\nCordialement,\n{user['name']}")
    else:
        body = (f"Dear Hiring Team,\n\nI am excited to apply for the {job['title']} position at {job['company']}. "
                f"{('As a ' + p['headline'].lower() + ', ') if p.get('headline') else ''}I am drawn to your mission and to building products that people use every day.\n\n"
                + (f"In my role as {exp['title']} at {exp['company']}, I learned to deliver concrete results and work closely with a team. " if exp.get("title") else "Through my academic and personal projects I have learned to deliver concrete results and work closely with a team. ")
                + (f"I bring hands-on experience with {skills}, which are central to this role." if skills else "I am eager to grow quickly and add value from day one.")
                + f"\n\nI would welcome the chance to discuss how I can contribute to the {job['company']} team. Thank you for your time and consideration.\n\nSincerely,\n{user['name']}")
    return {"text": body, "source": "career-engine"}
