import pytest

from backend.store import store

pytestmark = pytest.mark.api


def test_community_post_like_comment_flag_delete(seeker, mentor, admin):
    p = seeker.post("/api/community", json={"text": "Hello community!"}).json()
    assert p["author"]["name"] and p["likes"] == 0
    assert mentor.post(f"/api/community/{p['id']}/like").json()["liked"] is True
    assert mentor.post(f"/api/community/{p['id']}/like").json()["liked"] is False            # toggle
    assert mentor.post(f"/api/community/{p['id']}/comments", json={"text": "Welcome"}).json()["author"]["name"]
    assert len(seeker.get(f"/api/community/{p['id']}/comments").json()) == 1
    assert mentor.post(f"/api/community/{p['id']}/flag").status_code == 200
    assert any(x["id"] == p["id"] and x["flagged"] for x in admin.get("/api/admin/posts").json())
    assert mentor.delete(f"/api/community/{p['id']}").status_code == 403
    assert admin.delete(f"/api/community/{p['id']}").status_code == 200 and not any(x["id"] == p["id"] for x in seeker.get("/api/community").json())


@pytest.mark.parametrize("text,status", [("hi", 400), ("x" * 801, 400), ("A fine post", 200)])
def test_post_length_rules(seeker, text, status):
    assert seeker.post("/api/community", json={"text": text}).status_code == status


def test_guests_can_read_but_not_write_the_feed(guest):
    assert guest.get("/api/community").status_code == 200 and guest.post("/api/community", json={"text": "Hello!"}).status_code == 403


# ------------------------------------------------------------------ admin
def test_admin_area_is_closed_to_other_roles(seeker, recruiter, mentor):
    for c in (seeker, recruiter, mentor):
        for path in ("/api/admin/users", "/api/admin/audit", "/api/admin/feedback", "/api/admin/ai", "/api/admin/jobs"):
            assert c.get(path).status_code == 403, path


def test_admin_filters_users_and_updates_roles_and_status(admin):
    assert all(u["role"] == "mentor" for u in admin.get("/api/admin/users?role=mentor").json())
    sam = admin.get("/api/admin/users?q=samuel").json()[0]
    assert admin.patch(f"/api/admin/users/{sam['id']}", json={"role": "recruiter"}).json()["role"] == "recruiter"
    assert admin.patch(f"/api/admin/users/{sam['id']}", json={"role": "emperor"}).status_code == 400
    assert admin.patch(f"/api/admin/users/{sam['id']}", json={"status": "suspended"}).json()["status"] == "suspended"
    assert any(a["subject"] == "samuel.n@example.com" for a in admin.get("/api/admin/audit").json())


def test_admin_cannot_modify_self_or_disable_demo_accounts(admin):
    me = next(u for u in admin.get("/api/admin/users").json() if u["email"] == "admin.demo@career.navigator")
    assert admin.patch(f"/api/admin/users/{me['id']}", json={"status": "suspended"}).status_code == 400
    demo = next(u for u in admin.get("/api/admin/users").json() if u["email"] == "mentor.demo@career.navigator")
    assert admin.patch(f"/api/admin/users/{demo['id']}", json={"status": "suspended"}).status_code == 400


def test_announcements_reach_the_right_audience(admin, seeker, recruiter):
    sent = admin.post("/api/admin/announce", json={"title": "Maintenance", "text": "Short downtime tonight", "audience": "job seeker"}).json()["sent"]
    assert sent >= 5
    assert any(n["title"] == "Maintenance" for n in seeker.get("/api/notifications").json()["items"])
    assert not any(n["title"] == "Maintenance" for n in recruiter.get("/api/notifications").json()["items"])
    assert admin.post("/api/admin/announce", json={"title": "x", "text": "y"}).status_code == 400


def test_feedback_review_workflow(seeker, admin):
    seeker.post("/api/feedback", json={"text": "Please add dark mode", "category": "Feature request"})
    f = admin.get("/api/admin/feedback").json()[0]
    assert f["status"] == "new" and admin.patch(f"/api/admin/feedback/{f['id']}", json={"status": "resolved"}).json()["status"] == "resolved"
    assert admin.patch(f"/api/admin/feedback/{f['id']}", json={"status": "bogus"}).status_code == 400


def test_ai_settings_never_expose_the_key(admin, seeker):
    assert admin.put("/api/admin/ai", json={"openrouter_key": "nope"}).status_code == 400
    v = admin.put("/api/admin/ai", json={"provider": "auto", "openrouter_key": "sk-or-v1-TESTKEY0123456789xyz", "openrouter_model": "openai/gpt-4o-mini"}).json()
    assert "TESTKEY0123456789" not in str(v) and v["openrouter_key"].startswith("sk-or-") and v["active"]["provider"] == "openrouter" and v["key_source"]["openrouter"] == "app"
    assert "TESTKEY0123456789" not in admin.get("/api/admin/ai").text
    assert admin.put("/api/admin/ai", json={"provider": "offline"}).json()["active"]["online"] is False
    assert seeker.get("/api/ai/status").json()["online"] is False
