import pytest

from backend import config

pytestmark = pytest.mark.api
BODY = {"name": "New Person", "email": "new@example.com", "password": "Passw0rdOK", "role": "job seeker"}


def test_full_signup_verification_and_login(client):
    r = client.post("/api/auth/register", json=BODY)
    assert r.status_code == 200 and len(r.json()["preview_code"]) == 6
    blocked = client.post("/api/auth/login", json={"email": BODY["email"], "password": BODY["password"]})
    assert blocked.status_code == 403 and blocked.json()["detail"]["needs_verification"]
    code = blocked.json()["detail"]["preview_code"]                       # signing in re-sends a fresh code
    assert client.post("/api/auth/verify", json={"email": BODY["email"], "code": "000000"}).status_code == 400
    ok = client.post("/api/auth/verify", json={"email": BODY["email"], "code": code})
    assert ok.status_code == 200 and ok.json()["user"]["role"] == "job seeker" and "password_hash" not in ok.text
    assert client.get("/api/auth/me").status_code == 200
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401


def test_remember_me_sets_a_persistent_cookie(new_user, client):
    new_user(email="r@example.com")
    remembered = client.post("/api/auth/login", json={"email": "r@example.com", "password": "Passw0rdOK", "remember": True})
    session_only = client.post("/api/auth/login", json={"email": "r@example.com", "password": "Passw0rdOK"})
    assert "max-age" in remembered.headers["set-cookie"].lower() and "max-age" not in session_only.headers["set-cookie"].lower()
    assert "httponly" in remembered.headers["set-cookie"].lower() and "samesite=lax" in remembered.headers["set-cookie"].lower()


@pytest.mark.parametrize("patch,status", [({"password": "weak"}, 400), ({"email": "not-an-email"}, 400), ({"role": "administrator"}, 400), ({"name": "x"}, 422), ({"role": "recruiter"}, 400)])
def test_registration_validation(client, patch, status):
    assert client.post("/api/auth/register", json={**BODY, **patch}).status_code == status


def test_duplicate_verified_email_is_refused(new_user, client):
    new_user(email="dup@example.com")
    assert client.post("/api/auth/register", json={**BODY, "email": "dup@example.com"}).status_code == 409


def test_wrong_password_and_unknown_user_look_identical(client):
    a = client.post("/api/auth/login", json={"email": "amina.demo@career.navigator", "password": "wrong-password1"})
    b = client.post("/api/auth/login", json={"email": "ghost@example.com", "password": "wrong-password1"})
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_login_is_rate_limited(client):
    codes = [client.post("/api/auth/login", json={"email": "amina.demo@career.navigator", "password": "bad-password1"}).status_code for _ in range(12)]
    assert codes[0] == 401 and codes[-1] == 429


def test_password_reset_flow_invalidates_old_password_and_sessions(new_user, client):
    c, email = new_user(email="reset@example.com")
    code = client.post("/api/auth/forgot-password", json={"email": email}).json()["preview_code"]
    assert client.post("/api/auth/reset-password", json={"email": email, "code": code, "password": "weak"}).status_code == 400
    assert client.post("/api/auth/reset-password", json={"email": email, "code": code, "password": "Another1Pass"}).status_code == 200
    assert c.get("/api/auth/me").status_code == 401                                    # the old session was revoked
    assert client.post("/api/auth/login", json={"email": email, "password": "Passw0rdOK"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": email, "password": "Another1Pass"}).status_code == 200


def test_forgot_password_does_not_reveal_whether_an_account_exists(client):
    r = client.post("/api/auth/forgot-password", json={"email": "ghost@example.com"})
    assert r.status_code == 200 and "preview_code" not in r.json()


def test_change_password_requires_current_password(new_user, client):
    c, email = new_user(email="cp@example.com")
    assert c.post("/api/auth/change-password", json={"current_password": "nope", "new_password": "Another1Pass"}).status_code == 400
    assert c.post("/api/auth/change-password", json={"current_password": "Passw0rdOK", "new_password": "Another1Pass"}).status_code == 200
    assert client.post("/api/auth/login", json={"email": email, "password": "Another1Pass"}).status_code == 200


def test_deactivation_needs_password_and_blocks_login(new_user, client):
    c, email = new_user(email="bye@example.com")
    assert c.request("DELETE", "/api/auth/account", json={"password": "wrong"}).status_code == 400
    assert c.request("DELETE", "/api/auth/account", json={"password": "Passw0rdOK"}).status_code == 200
    assert client.post("/api/auth/login", json={"email": email, "password": "Passw0rdOK"}).status_code == 401


def test_demo_accounts_cannot_be_deactivated(seeker):
    assert seeker.request("DELETE", "/api/auth/account", json={"password": config.DEMO_PASSWORD}).status_code == 400


def test_suspended_users_cannot_sign_in(client, admin):
    uid = next(u["id"] for u in admin.get("/api/admin/users?q=samuel").json())
    admin.patch(f"/api/admin/users/{uid}", json={"status": "suspended"})
    assert client.post("/api/auth/login", json={"email": "samuel.n@example.com", "password": config.DEMO_PASSWORD}).status_code == 403


def test_guest_session_is_limited(guest):
    assert guest.get("/api/auth/me").json()["user"]["role"] == "guest"
    assert guest.get("/api/jobs").status_code == 200 and guest.get("/api/mentors").status_code == 200
    for denied in (guest.put("/api/saved-jobs/job-1"), guest.post("/api/applications", json={"job_id": "job-1"}), guest.get("/api/profile"), guest.get("/api/threads"), guest.get("/api/resumes")):
        assert denied.status_code == 403
    guest.post("/api/auth/logout")
    assert guest.get("/api/auth/me").status_code == 401


def test_protected_routes_require_a_session(client):
    for path in ("/api/auth/me", "/api/jobs", "/api/dashboard", "/api/threads", "/api/admin/users", "/api/notifications"):
        assert client.get(path).status_code == 401, path
