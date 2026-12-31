import pytest

from backend.store import store

pytestmark = pytest.mark.api


# ------------------------------------------------------------------ recruiter tools
def test_talent_search_filters_and_ranks_for_a_job(recruiter):
    job = recruiter.get("/api/my/jobs").json()[0]
    everyone = recruiter.get("/api/recruiter/talent").json()
    assert everyone and all(r["role"] == "job seeker" and "email" not in r for r in everyone)
    py = recruiter.get("/api/recruiter/talent?skill=Python").json()
    assert py and all("Python" in r["skills"] for r in py)
    ranked = recruiter.get(f"/api/recruiter/talent?job_id={job['id']}").json()
    assert [r["match"]["score"] for r in ranked] == sorted((r["match"]["score"] for r in ranked), reverse=True)
    assert recruiter.get("/api/recruiter/talent?q=zzzz").json() == []


def test_hidden_candidates_are_not_listed(recruiter):
    for u in store.data["users"]:
        if u["email"] == "samuel.n@example.com":
            u["profile"]["visible_to_recruiters"] = False
    assert "Samuel Ndongo" not in [r["name"] for r in recruiter.get("/api/recruiter/talent").json()]


def test_talent_tools_are_for_recruiters_only(seeker, mentor):
    assert seeker.get("/api/recruiter/talent").status_code == 403 and mentor.get("/api/recruiter/talent").status_code == 403


def test_applicant_profile_privacy(recruiter):
    amina = next(u for u in store.data["users"] if u["email"] == "amina.demo@career.navigator")
    full = recruiter.get(f"/api/applicants/{amina['id']}").json()
    assert full["email"] == amina["email"] and full["applied"] is True                           # applied to this recruiter → contact visible
    other = next(u for u in store.data["users"] if u["email"] == "brice.o@example.com")
    visible = recruiter.get(f"/api/applicants/{other['id']}").json()
    assert visible["email"] == "" and visible["applied"] is False                                # discoverable but not applied → no contact details
    other["profile"]["visible_to_recruiters"] = False
    assert recruiter.get(f"/api/applicants/{other['id']}").status_code == 403


def test_cv_ranking_with_uploads_and_applicants(recruiter):
    job = next(j for j in recruiter.get("/api/my/jobs").json() if j["applicants"])
    cv = b"John Doe\nPython and Flask developer, 3 years. SQL, Git, REST APIs. Bachelor in Computer Science."
    r = recruiter.post("/api/recruiter/rank", data={"job_id": job["id"], "include_applicants": "true"}, files=[("files", ("john.txt", cv, "text/plain"))])
    assert r.status_code == 200
    ranking = r.json()["ranking"]
    assert any(x["id"].startswith("file:") for x in ranking) and any(x["id"].startswith("applicant:") and x["user_id"] for x in ranking)
    assert all("reasons" in x for x in ranking)
    for fmt, magic in (("pdf", b"%PDF"), ("csv", b"\xef\xbb\xbf")):
        rep = recruiter.post("/api/recruiter/rank/report", json={"ranking": r.json(), "format": fmt})
        assert rep.status_code == 200 and rep.content.startswith(magic)


def test_custom_ranking_criteria_and_validation(recruiter):
    cv = b"Jane\nPython Flask SQL developer with 4 years experience. Bachelor of Science."
    ok = recruiter.post("/api/recruiter/rank", data={"title": "Backend dev", "must": "Python,SQL", "nice": "Docker", "min_years": "2"}, files=[("files", ("jane.txt", cv, "text/plain"))])
    assert ok.status_code == 200 and ok.json()["ranking"][0]["score"] > 0
    assert recruiter.post("/api/recruiter/rank", data={"title": "x", "must": "notaskillxyz"}, files=[("files", ("a.txt", cv, "text/plain"))]).status_code == 400
    assert recruiter.post("/api/recruiter/rank", data={"title": "Backend", "must": "Python"}).status_code == 400            # nothing to rank
    assert recruiter.post("/api/recruiter/rank/report", json={"ranking": {}, "format": "pdf"}).status_code == 400
    assert recruiter.post("/api/recruiter/rank", data={"job_id": "nope"}).status_code == 404


# ------------------------------------------------------------------ mentors
def test_mentor_directory_is_searchable(seeker):
    m = seeker.get("/api/mentors").json()
    assert len(m) >= 4 and all(x["role"] == "mentor" and "email" not in x for x in m)
    assert [x["name"] for x in seeker.get("/api/mentors?q=devops").json()] == ["Nadine Ebong"]
    assert seeker.get("/api/mentors?focus=Flutter").json()[0]["name"] == "Jean-Paul Tchana"


def test_mentorship_request_accept_chat_and_complete(seeker, mentor):
    target = next(m for m in seeker.get("/api/mentors").json() if not m["request"])
    assert seeker.post("/api/mentor-requests", json={"mentor_id": target["id"], "message": "short"}).status_code == 400
    r = seeker.post("/api/mentor-requests", json={"mentor_id": target["id"], "message": "Please mentor me on backend design."})
    assert r.status_code == 200 and r.json()["status"] == "Pending"
    assert seeker.post("/api/mentor-requests", json={"mentor_id": target["id"], "message": "Please mentor me again!"}).status_code == 409
    # only the addressed mentor can answer
    pending = next(x for x in mentor.get("/api/mentor-requests").json() if x["status"] == "Pending")
    assert seeker.patch(f"/api/mentor-requests/{pending['id']}", json={"status": "Accepted"}).status_code == 403     # someone else's request
    accepted = mentor.patch(f"/api/mentor-requests/{pending['id']}", json={"status": "Accepted"}).json()
    assert accepted["thread_id"] and mentor.patch(f"/api/mentor-requests/{pending['id']}", json={"status": "Declined"}).status_code == 400
    assert mentor.patch(f"/api/mentor-requests/{pending['id']}", json={"status": "Completed"}).json()["status"] == "Completed"


def test_declined_request_blocks_chat_and_requester_can_withdraw(login):
    s, m = login("job seeker"), login("mentor")
    pending = next(x for x in m.get("/api/mentor-requests").json() if x["status"] == "Pending")
    assert m.patch(f"/api/mentor-requests/{pending['id']}", json={"status": "Declined"}).json()["status"] == "Declined"
    uid = pending["requester_id"]
    assert m.post("/api/threads", json={"user_id": uid}).status_code == 403
    other = next(x for x in s.get("/api/mentor-requests").json() if x["status"] == "Pending")
    assert s.patch(f"/api/mentor-requests/{other['id']}", json={"status": "Withdrawn"}).json()["status"] == "Withdrawn"


def test_only_seekers_can_request_mentors(recruiter, mentor):
    mid = next(u["id"] for u in store.data["users"] if u["role"] == "mentor")
    assert recruiter.post("/api/mentor-requests", json={"mentor_id": mid, "message": "A long enough message."}).status_code == 403
    assert mentor.post("/api/mentor-requests", json={"mentor_id": mid, "message": "A long enough message."}).status_code == 403
