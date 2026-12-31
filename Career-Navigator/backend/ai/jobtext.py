"""Job-post writing helper (LLM when configured, template otherwise)."""
from __future__ import annotations

import json

from . import llm


def generate(title: str, skills: list[str], level: str, jtype: str, company: str, language: str = "en") -> dict:
    fr = language.startswith("fr")
    if llm.provider_name() != "offline":
        out = llm.complete("You write clear, inclusive job posts. Reply with JSON only: {\"summary\": str, \"description\": str, \"responsibilities\": [4 items], \"requirements\": [4-5 items]}. "
                           + ("Write in French. " if fr else "Write in English. ") + "No salary, no discriminatory wording, do not invent facts about the company.",
                           [{"role": "user", "content": json.dumps({"title": title, "skills": skills, "level": level, "type": jtype, "company": company}, ensure_ascii=False)}], max_tokens=800, temperature=0.5)
        if out:
            try:
                d = json.loads(out[out.index("{"): out.rindex("}") + 1])
                if isinstance(d.get("description"), str) and isinstance(d.get("responsibilities"), list):
                    return {"summary": str(d.get("summary", ""))[:240], "description": d["description"][:2500], "responsibilities": [str(x)[:200] for x in d["responsibilities"]][:8],
                            "requirements": [str(x)[:200] for x in d.get("requirements", [])][:8], "source": llm.status()["provider"]}
            except (ValueError, json.JSONDecodeError):
                pass
    s3 = ", ".join(skills[:3]) or ("les outils du poste" if fr else "the tools of the role")
    entry = level in ("Intern", "Junior")
    if fr:
        return {"summary": f"{company} recrute un(e) {title} ({jtype.lower()}).", "source": "career-engine",
                "description": f"{company} recherche un(e) {title} pour rejoindre une équipe collaborative. Vous travaillerez sur des projets concrets avec {s3} et progresserez avec l’appui de collègues expérimentés.",
                "responsibilities": [f"Concevoir et maintenir des fonctionnalités avec {s3}.", "Collaborer avec l’équipe produit et technique en itérations courtes.", "Écrire un travail clair, testé et documenté.", "Partager vos apprentissages avec l’équipe."],
                "requirements": [f"Maîtrise de {s}." for s in skills[:4]] + (["Aucune expérience professionnelle exigée : projets et stages comptent."] if entry else ["Expérience pertinente sur des projets similaires."])}
    return {"summary": f"{company} is hiring a {title} ({jtype.lower()}).", "source": "career-engine",
            "description": f"{company} is looking for a {title} to join a collaborative team. You will work on real products using {s3} and grow with support from experienced colleagues.",
            "responsibilities": [f"Design, build and maintain features using {s3}.", "Work with product and engineering teammates in short iterations.", "Write clear, tested and documented work.", "Share what you learn with the team."],
            "requirements": [f"Working knowledge of {s}." for s in skills[:4]] + (["No professional experience required — projects and internships count."] if entry else ["Proven experience on comparable projects."])}
