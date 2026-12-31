import pytest

from backend.ai import cvgen
from tests.conftest import user_by_email
from backend.store import store

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("raw,expected", [("worked on login page", "Built login page."), ("Responsible for deployments.", "Owned deployments."), ("helped fix bugs", "Helped fix bugs."),
                                          ("- did the reports", "Delivered the reports."), ("Led a team of 4.", "Led a team of 4.")])
def test_strengthen_bullet(raw, expected):
    assert cvgen.strengthen_bullet(raw) == expected


def test_bullets_of_splits_lines_and_sentences():
    assert len(cvgen.bullets_of("one thing\nsecond thing\n\n")) == 2
    assert len(cvgen.bullets_of("Built an API. Wrote tests. Fixed bugs.")) == 3
    assert cvgen.bullets_of("") == [] and len(cvgen.bullets_of("\n".join(["x"] * 20))) == 8


def test_summary_mentions_role_skills_and_company():
    profile = {"skills": ["Python", "SQL"], "desired_role": "data analyst", "education": [{"degree": "Bachelor", "field": "Statistics", "school": "UY1"}]}
    en = cvgen.build_summary(profile, {"title": "Data Intern", "company": "Acme", "skills": ["Python"], "nice_skills": [], "min_years": 0}, False)
    fr = cvgen.build_summary(profile, None, True)
    assert "Data Intern" in en and "Acme" in en and "Python" in en
    assert "Formation" in fr or "expérience" in fr


def test_ats_check_flags_missing_sections_and_keywords():
    weak = cvgen.ats_check({"name": "X"}, {"skills": ["Python"], "nice_skills": []})
    assert weak["score"] < 60 and weak["missing_keywords"] == ["Python"] and any("summary" in t for t in weak["tips"])
    amina = cvgen.resume_from_profile(user_by_email("amina.demo@career.navigator"))
    strong = cvgen.ats_check(amina)
    assert strong["score"] > weak["score"] and all(strong["sections"].values())


def test_generate_resume_offline_tailors_skill_order():
    amina = user_by_email("amina.demo@career.navigator")
    job = next(j for j in store.data["jobs"] if "Flutter" in j["skills"])
    out = cvgen.generate_resume(amina, job, "en")
    assert out["source"] == "career-engine" and out["data"]["skills"][0] in job["skills"] and out["ats"]["score"] > 0
    assert cvgen.generate_resume(amina, None, "fr")["data"]["summary"]


def test_cover_letter_is_personal_in_both_languages():
    amina, job = user_by_email("amina.demo@career.navigator"), store.data["jobs"][0]
    en, fr = cvgen.cover_letter(amina, job, "en")["text"], cvgen.cover_letter(amina, job, "fr")["text"]
    assert "Amina Tchoumi" in en and job["company"] in en and "Dear Hiring Team" in en
    assert "Amina Tchoumi" in fr and "Madame, Monsieur" in fr


def test_improve_text_modes():
    assert cvgen.improve_text("worked on login. helped fix bugs", "bullets")["text"].count("\n") == 1
    assert "very" not in cvgen.improve_text("a very good dev", "summary")["text"]
