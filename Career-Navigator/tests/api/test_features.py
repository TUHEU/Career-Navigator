"""Resumes, career studio, AI assistant, Cameroon services, innovations and dashboards."""
import base64
import io
import zipfile

import pytest

from backend.ai.quizbank import BANK
from backend.store import store

pytestmark = pytest.mark.api


# ---------------------------------------------------------------- CV builder
def test_templates_endpoint_and_generation(seeker):
    t = seeker.get("/api/resumes/templates").json()
    assert len(t["templates"]) == 10 and set(t["fonts"]) == {"sans", "serif", "mono"}
    g = seeker.post("/api/resumes/generate", json={"job_id": "job-1", "language": "fr"}).json()
    assert g["data"]["summary"] and g["ats"]["score"] > 0 and g["data"]["name"] == "Amina Tchoumi"


def test_save_update_list_and_delete_resume(seeker):
    data = seeker.post("/api/resumes/generate", json={}).json()["data"]
    r = seeker.post("/api/resumes", json={"title": "CV 1", "template": "modern", "style": {"accent": "#ff0000", "font": "serif", "photo": True}, "data": data}).json()
    assert r["style"] == {"accent": "#ff0000", "font": "serif", "photo": True}
    upd = seeker.post("/api/resumes", json={"id": r["id"], "title": "CV 1b", "template": "bold", "style": {"accent": "javascript:alert(1)"}, "data": data}).json()
    assert upd["title"] == "CV 1b" and upd["style"]["accent"] is None
    assert len(seeker.get("/api/resumes").json()) == 1
    assert seeker.post("/api/resumes", json={"title": "x", "template": "nope"}).status_code == 400
    assert seeker.delete(f"/api/resumes/{r['id']}").status_code == 200 and seeker.get("/api/resumes").json() == []


def test_resumes_are_private_to_their_owner(seeker, mentor, new_user):
    r = seeker.post("/api/resumes", json={"title": "mine", "template": "classic"}).json()
    stranger, _ = new_user(email="stranger@example.com")
    assert stranger.get("/api/resumes").json() == []
    assert stranger.post("/api/resumes/export", json={"id": r["id"], "format": "pdf"}).status_code == 404
    assert stranger.delete(f"/api/resumes/{r['id']}").status_code == 404
    assert mentor.get("/api/resumes").status_code == 403


@pytest.mark.parametrize("fmt,magic", [("pdf", b"%PDF"), ("docx", b"PK"), ("txt", b"AMINA")])
def test_export_formats(seeker, fmt, magic):
    data = seeker.post("/api/resumes/generate", json={}).json()["data"]
    r = seeker.post("/api/resumes/export", json={"data": data, "format": fmt, "template": "creative"})
    assert r.status_code == 200 and r.content.startswith(magic) and "filename" in r.headers["content-disposition"]


def test_export_validation_and_photo(seeker, png):
    data = seeker.post("/api/resumes/generate", json={}).json()["data"]
    assert seeker.post("/api/resumes/export", json={"data": data, "format": "pdf", "accent": "red"}).status_code == 400
    assert seeker.post("/api/resumes/export", json={"data": data, "format": "exe"}).status_code == 400
    assert seeker.post("/api/resumes/export", json={"data": {}, "format": "pdf"}).status_code == 400
    data["photo"] = "data:image/png;base64," + base64.b64encode(png).decode()
    assert seeker.post("/api/resumes/export", json={"data": data, "format": "pdf", "template": "bold", "photo": True}).status_code == 200


def test_ats_improve_and_cover_letter(seeker):
    data = seeker.post("/api/resumes/generate", json={}).json()["data"]
    assert seeker.post("/api/resumes/ats", json={"data": data, "job_id": "job-1"}).json()["score"] > 0
    assert "\n" in seeker.post("/api/ai/improve", json={"text": "worked on login. helped fix bugs", "kind": "bullets"}).json()["text"]
    assert seeker.post("/api/ai/improve", json={"text": "hi"}).status_code == 400
    cl = seeker.post("/api/ai/cover-letter", json={"job_id": "job-1", "language": "fr"}).json()
    assert "Amina Tchoumi" in cl["text"] and seeker.post("/api/ai/cover-letter", json={"job_id": "nope"}).status_code == 404


# ---------------------------------------------------------------- career studio
def test_cv_analysis_text_and_file(seeker):
    text = "Python developer with 3 years of experience in Flask, SQL and Docker. Bachelor in Computer Science."
    a = seeker.post("/api/career/analyze", json={"text": text}).json()
    assert {"python", "flask", "sql"} <= {s["id"] for s in a["skills"]} and a["top_matches"]
    assert seeker.post("/api/career/analyze", json={"text": "short"}).status_code == 400
    up = seeker.post("/api/career/upload", files={"file": ("cv.txt", text.encode(), "text/plain")})
    assert up.status_code == 200 and up.json()["skills"]
    assert seeker.post("/api/career/upload", files={"file": ("big.txt", b"x" * 5_100_000, "text/plain")}).status_code == 413


def test_path_plan_fit_and_meta(seeker, guest):
    meta = seeker.get("/api/career/meta").json()
    assert len(meta["roles"]) >= 20 and meta["ai"]["online"] is False
    path = seeker.post("/api/career/path", json={"role": "devops_engineer", "have": ["Linux", "Git"]}).json()
    assert path["steps"] and path["total_weeks"] <= path["naive_weeks"]
    assert seeker.post("/api/career/path", json={"role": "wizard"}).status_code == 400
    plan = seeker.post("/api/career/plan", json={"weeks": 6}).json()
    assert plan["used_weeks"] <= 6 and seeker.post("/api/career/plan", json={"weeks": 6, "have": []}).json()["skills"]
    fit = seeker.post("/api/career/fit", json={}).json()
    assert fit["matches"] and len({m["title"] for m in fit["matches"]}) == len(fit["matches"])
    assert guest.post("/api/career/plan", json={"weeks": 4, "have": ["Python"]}).status_code == 200        # guests can try the tools


def test_interview_coach_scores_structure_and_counts_practice(seeker):
    q = seeker.post("/api/career/interview/question", json={"kind": "technical"}).json()
    assert q["question"] and q["kind"] in ("technical", "behavioral")
    weak = seeker.post("/api/career/interview/feedback", json={"answer": "I do not know really, I guess maybe it works somehow."}).json()
    strong = seeker.post("/api/career/interview/feedback", json={"answer": "When I built a Flask API during my internship at Camtech, I reduced the response time by 30% after adding caching and wrote tests for the main endpoints."}).json()
    assert strong["score"] > weak["score"] and strong["framework"] == ["Situation", "Task", "Action", "Result"]
    assert seeker.post("/api/career/interview/feedback", json={"answer": "too short"}).status_code == 400
    assert store.data["users"][1]["profile"].get("stats", {}).get("interviews", 0) == 2


def test_courses_are_searchable_and_personalised(seeker):
    assert any(c["skills"] and "Python" in c["skills"] for c in seeker.get("/api/career/courses?q=python").json())
    assert seeker.get("/api/career/courses?q=zzzzz").json() == []


# ---------------------------------------------------------------- assistant
def test_assistant_history_and_guest_limit(seeker, guest):
    r = seeker.post("/api/ai/chat", json={"message": "How do I improve my CV?"}).json()
    assert r["source"] == "career-engine" and r["suggestions"] and len(seeker.get("/api/ai/history").json()) == 2
    assert seeker.delete("/api/ai/history").status_code == 200 and seeker.get("/api/ai/history").json() == []
    assert seeker.post("/api/ai/chat", json={"message": " "}).status_code == 400 and seeker.post("/api/ai/chat", json={"message": "x" * 2001}).status_code == 400
    codes = [guest.post("/api/ai/chat", json={"message": "jobs"}).status_code for _ in range(10)]
    assert codes[:8] == [200] * 8 and codes[8] == 403


# ---------------------------------------------------------------- innovations
def _answers(client, skill):
    q = client.post("/api/skills/quiz/start", json={"skill": skill}).json()
    truth = {x[0]: x[1][x[2]] for x in BANK[skill]}
    return q, [x["options"].index(truth[x["question"]]) for x in q["questions"]]


def test_skill_quiz_verifies_and_never_leaks_answers(seeker):
    assert len(seeker.get("/api/skills/quiz/catalog").json()) == 8
    q, right = _answers(seeker, "Git")
    assert "answers" not in q and "correct" not in str(q)
    r = seeker.post("/api/skills/quiz/submit", json={"attempt_id": q["attempt_id"], "answers": right}).json()
    assert r["passed"] and r["score"] == 5
    assert any(v["skill"] == "Git" for v in seeker.get("/api/profile").json()["verified_skills"])
    assert seeker.post("/api/skills/quiz/submit", json={"attempt_id": q["attempt_id"], "answers": right}).status_code == 404     # single use


def test_failed_quiz_has_a_cooldown_and_validates_answers(seeker):
    q, _ = _answers(seeker, "SQL")
    assert seeker.post("/api/skills/quiz/submit", json={"attempt_id": q["attempt_id"], "answers": [0, 1]}).status_code == 400
    bad = seeker.post("/api/skills/quiz/submit", json={"attempt_id": q["attempt_id"], "answers": [9, 9, 9, 9, 9]}).json()
    assert bad["passed"] is False and bad["score"] == 0
    assert seeker.post("/api/skills/quiz/start", json={"skill": "SQL"}).status_code == 429
    assert seeker.post("/api/skills/quiz/start", json={"skill": "Cobol"}).status_code == 404


def test_career_score_and_badges_grow_with_activity(seeker):
    before = seeker.get("/api/me/progress").json()
    seeker.post("/api/portfolio", json={"title": "Proj", "description": "x"})
    seeker.put("/api/profile/public", json={"enabled": True})
    after = seeker.get("/api/me/progress").json()
    assert after["score"] > before["score"] and any(b["id"] == "shared" and b["earned"] for b in after["badges"]) and after["next_actions"]
    assert 0 <= after["score"] <= 100 and after["level"] in ("Explorer", "Navigator", "Pathfinder", "Captain")


def test_public_profile_privacy_and_pdf(seeker, client):
    pub = seeker.put("/api/profile/public", json={"enabled": True, "show_contact": False, "template": "elegant"}).json()
    page = client.get(f"/api/public/{pub['slug']}").json()
    assert page["name"] == "Amina Tchoumi" and "email" not in page and "phone" not in page and page["spec"]["id"] == "elegant"
    assert client.get(f"/api/public/{pub['slug']}/cv.pdf").content[:4] == b"%PDF"
    seeker.put("/api/profile/public", json={"show_contact": True})
    assert client.get(f"/api/public/{pub['slug']}").json()["email"] == "amina.demo@career.navigator"
    assert seeker.get("/api/profile").json()["public_views"] >= 2
    seeker.put("/api/profile/public", json={"enabled": False})
    assert client.get(f"/api/public/{pub['slug']}").status_code == 404 and client.get("/api/public/unknown-slug").status_code == 404


def test_mentor_recommendations_are_explained(seeker):
    rec = seeker.get("/api/mentors/recommend").json()
    assert rec and rec[0]["match"] >= rec[-1]["match"] and all(isinstance(r["reasons"], list) for r in rec)
    assert all(not r.get("request") for r in rec)


def test_job_post_writer(recruiter, seeker):
    out = recruiter.post("/api/jobs/generate-description", json={"title": "Data Intern", "skills": ["Python", "SQL"], "level": "Intern", "type": "Internship", "language": "fr"}).json()
    assert out["description"] and len(out["responsibilities"]) >= 3 and "Python" in " ".join(out["requirements"])
    assert recruiter.post("/api/jobs/generate-description", json={"title": "x"}).status_code == 400 and seeker.post("/api/jobs/generate-description", json={"title": "Data Intern"}).status_code == 403


# ---------------------------------------------------------------- dashboards
@pytest.mark.parametrize("role,keys", [("job seeker", {"stats", "recommended", "next_steps", "completeness"}), ("recruiter", {"stats", "pipeline", "recent_applications"}), ("mentor", {"stats", "pending", "mentees"}), ("administrator", {"stats", "recent_users", "audit"})])
def test_every_role_gets_its_own_dashboard(login, role, keys):
    d = login(role).get("/api/dashboard").json()
    assert d["role"] == role and keys <= set(d)


def test_guest_dashboard_is_public_marketing_data(guest):
    d = guest.get("/api/dashboard").json()
    assert d["role"] == "guest" and d["stats"]["jobs"] > 10 and d["featured"]
