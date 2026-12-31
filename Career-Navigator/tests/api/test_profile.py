import pytest

pytestmark = pytest.mark.api


def test_seeker_updates_structured_profile(seeker):
    r = seeker.put("/api/profile", json={"headline": "Dev", "skills": "Python, SQL, python", "education": [{"school": "UY1", "degree": "Master", "field": "Stats"}, {"school": "", "degree": ""}],
                                       "experience": [{"title": "Intern", "company": "Acme", "start": "2024", "end": "2025", "description": "Did things"}], "links": {"github": "https://g.co/x", "evil": "x"}})
    p = r.json()
    assert r.status_code == 200 and p["skills"] == ["Python", "SQL"] and len(p["education"]) == 1 and p["education"][0]["id"]
    assert p["links"] == {"linkedin": "", "github": "https://g.co/x", "website": ""} and p["completeness"]["percent"] > 0


def test_name_is_validated_and_synced(seeker):
    assert seeker.put("/api/profile", json={"name": "x"}).status_code == 400
    assert seeker.put("/api/profile", json={"name": "Amina T."}).status_code == 200
    assert seeker.get("/api/auth/me").json()["user"]["name"] == "Amina T."


def test_role_specific_fields_are_isolated(recruiter, mentor):
    assert recruiter.put("/api/profile", json={"company": "NewCo", "skills": ["Hack"]}).json().get("company") == "NewCo"
    assert "skills" not in recruiter.get("/api/profile").json() or recruiter.get("/api/profile").json().get("skills") in (None, [])
    m = mentor.put("/api/profile", json={"title": "CTO", "focus": "Cloud, DevOps", "years_experience": "12"}).json()
    assert m["focus"] == ["Cloud", "DevOps"] and m["years_experience"] == 12
    assert mentor.put("/api/profile", json={"years_experience": "abc"}).status_code == 400


def test_photo_upload_validation(seeker, png):
    assert seeker.post("/api/profile/photo", files={"file": ("a.png", png, "image/png")}).json()["picture"].startswith("data:image/png;base64,")
    assert seeker.post("/api/profile/photo", files={"file": ("a.gif", b"GIF89a", "image/gif")}).status_code == 415
    assert seeker.post("/api/profile/photo", files={"file": ("big.png", b"0" * 2_100_000, "image/png")}).status_code == 413
    assert seeker.delete("/api/profile/photo").json()["picture"] == ""


@pytest.mark.parametrize("body,status", [({"language": "French", "theme": "light"}, 200), ({"language": "Klingon"}, 400), ({"theme": "neon"}, 400)])
def test_preferences_validation(seeker, body, status):
    assert seeker.put("/api/preferences", json=body).status_code == status


def test_portfolio_crud_and_limits(seeker):
    p = seeker.post("/api/portfolio", json={"title": "My app", "description": "Cool", "skills": ["React", "react"]}).json()
    assert p["skills"] == ["React"] and seeker.put(f"/api/portfolio/{p['id']}", json={"title": "Renamed"}).json()["title"] == "Renamed"
    assert seeker.post("/api/portfolio", json={"title": "x"}).status_code == 400
    assert seeker.delete(f"/api/portfolio/{p['id']}").status_code == 200 and seeker.delete(f"/api/portfolio/{p['id']}").status_code == 404


def test_portfolio_is_for_job_seekers_only(recruiter):
    assert recruiter.get("/api/portfolio").status_code == 403


def test_notifications_lifecycle(seeker):
    items = seeker.get("/api/notifications").json()
    assert items["unread"] >= 1
    nid = items["items"][0]["id"]
    assert seeker.patch(f"/api/notifications/{nid}", json={"read": True}).json()["read"] is True
    assert seeker.post("/api/notifications/read-all").status_code == 200 and seeker.get("/api/notifications").json()["unread"] == 0
    assert seeker.delete(f"/api/notifications/{nid}").status_code == 200 and seeker.patch(f"/api/notifications/{nid}", json={"read": True}).status_code == 404


def test_users_cannot_touch_each_others_notifications(seeker, mentor):
    nid = mentor.get("/api/notifications").json()["items"][0]["id"]
    assert seeker.patch(f"/api/notifications/{nid}", json={"read": True}).status_code == 404


@pytest.mark.parametrize("body,status", [({"text": "Great app!", "category": "General"}, 200), ({"text": "ok", "category": "General"}, 400), ({"text": "Great app!", "category": "Spam"}, 400)])
def test_feedback_validation(seeker, body, status):
    assert seeker.post("/api/feedback", json=body).status_code == status
