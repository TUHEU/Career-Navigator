import pytest

from backend.store import store

pytestmark = pytest.mark.api
JOB = {"title": "Test Engineer", "company": "Camtech Solutions", "location": "Yaoundé", "type": "Internship", "level": "Intern", "skills": ["Python", "Testing"], "nice_skills": ["Git"], "description": "Test things"}


def open_job_for(client):
    return next(j for j in client.get("/api/jobs").json() if not j["application"])


def test_listing_filters_and_sorting(seeker):
    allj = seeker.get("/api/jobs").json()
    assert len(allj) >= 20 and all(j["status"] == "open" for j in allj)
    assert all("Internship" == j["type"] for j in seeker.get("/api/jobs?type=Internship").json())
    py = seeker.get("/api/jobs?q=python").json()
    assert py and all("python" in (j["title"] + " " + " ".join(j["skills"] + j["nice_skills"]) + j["company"]).lower() for j in py)
    by_match = seeker.get("/api/jobs?sort=match").json()
    assert [j["match"]["score"] for j in by_match] == sorted((j["match"]["score"] for j in by_match), reverse=True)
    assert seeker.get("/api/jobs?q=zzzznomatch").json() == []


def test_job_detail_includes_personal_match_and_404(seeker):
    j = seeker.get("/api/jobs/job-1").json()
    assert 0 <= j["match"]["score"] <= 100 and set(j["match"]) >= {"matched", "missing", "level"}
    assert seeker.get("/api/jobs/does-not-exist").status_code == 404


def test_save_and_unsave_jobs(seeker):
    j = open_job_for(seeker)
    assert seeker.put(f"/api/saved-jobs/{j['id']}").json()["saved"] is True
    assert seeker.put(f"/api/saved-jobs/{j['id']}").status_code == 200                           # idempotent
    assert [x["id"] for x in seeker.get("/api/saved-jobs").json()].count(j["id"]) == 1
    seeker.delete(f"/api/saved-jobs/{j['id']}")
    assert j["id"] not in [x["id"] for x in seeker.get("/api/saved-jobs").json()] and seeker.put("/api/saved-jobs/nope").status_code == 404


def test_apply_withdraw_and_duplicate_protection(seeker, recruiter):
    j = open_job_for(seeker)
    a = seeker.post("/api/applications", json={"job_id": j["id"], "cover_note": "Hire me"})
    assert a.status_code == 200 and a.json()["status"] == "Application sent"
    assert seeker.post("/api/applications", json={"job_id": j["id"]}).status_code == 409
    assert seeker.get(f"/api/jobs/{j['id']}").json()["application"]["status"] == "Application sent"
    assert seeker.delete(f"/api/applications/{a.json()['id']}").status_code == 200 and seeker.delete(f"/api/applications/{a.json()['id']}").status_code == 404


def test_applying_requires_skills_and_an_open_job(new_user, seeker, recruiter):
    c, _ = new_user(email="noskills@example.com")
    assert c.post("/api/applications", json={"job_id": "job-1"}).status_code == 400
    mine = recruiter.get("/api/my/jobs").json()[0]
    recruiter.patch(f"/api/jobs/{mine['id']}/status", json={"status": "closed"})
    assert seeker.post("/api/applications", json={"job_id": mine["id"]}).status_code == 400


def test_recruiter_cannot_apply_and_seeker_cannot_post(recruiter, seeker):
    assert recruiter.post("/api/applications", json={"job_id": "job-1"}).status_code == 403
    assert seeker.post("/api/jobs", json=JOB).status_code == 403


def test_recruiter_creates_edits_closes_and_deletes_a_job(recruiter, seeker):
    j = recruiter.post("/api/jobs", json=JOB).json()
    assert j["status"] == "open" and j["currency"] == "XAF"
    assert recruiter.put(f"/api/jobs/{j['id']}", json={**JOB, "title": "Senior Tester", "level": "Senior"}).json()["title"] == "Senior Tester"
    assert seeker.post("/api/applications", json={"job_id": j["id"]}).status_code == 200
    assert recruiter.patch(f"/api/jobs/{j['id']}/status", json={"status": "closed"}).json()["status"] == "closed"
    assert recruiter.patch(f"/api/jobs/{j['id']}/status", json={"status": "weird"}).status_code == 400
    assert recruiter.delete(f"/api/jobs/{j['id']}").status_code == 200
    assert any("no longer available" in n["body"] for n in seeker.get("/api/notifications").json()["items"])     # applicants are told


@pytest.mark.parametrize("patch,status", [({"title": "ab"}, 400), ({"skills": []}, 400), ({"type": "Hobby"}, 400), ({"salary_min": 500, "salary_max": 100}, 400), ({"min_years": "many"}, 400)])
def test_job_validation(recruiter, patch, status):
    assert recruiter.post("/api/jobs", json={**JOB, **patch}).status_code == status


def test_recruiters_cannot_edit_other_recruiters_jobs(recruiter):
    others = next(j for j in store.data["jobs"] if j["posted_by"] != next(u["id"] for u in store.data["users"] if u["email"] == "recruiter.demo@career.navigator"))
    assert recruiter.put(f"/api/jobs/{others['id']}", json=JOB).status_code == 403
    assert recruiter.delete(f"/api/jobs/{others['id']}").status_code == 403


def test_application_status_workflow_notifies_the_candidate(recruiter, seeker):
    apps = recruiter.get("/api/applications").json()
    target = next(a for a in apps if a["candidate_name"] == "Amina Tchoumi")
    assert recruiter.patch(f"/api/applications/{target['id']}", json={"status": "Interview"}).json()["history"][-1]["status"] == "Interview"
    assert recruiter.patch(f"/api/applications/{target['id']}", json={"status": "Teleported"}).status_code == 400
    assert any("Interview" in n["body"] for n in seeker.get("/api/notifications").json()["items"])
    assert seeker.patch(f"/api/applications/{target['id']}", json={"status": "Hired"}).status_code == 403


def test_recruiters_only_see_applications_to_their_own_jobs(recruiter, login):
    other = login("recruiter")                                    # same demo account → same view
    assert {a["id"] for a in recruiter.get("/api/applications").json()} == {a["id"] for a in other.get("/api/applications").json()}
    mine = {j["id"] for j in store.data["jobs"] if j["posted_by"] == next(u["id"] for u in store.data["users"] if u["email"] == "recruiter.demo@career.navigator")}
    assert all(a["job_id"] in mine for a in recruiter.get("/api/applications").json())
