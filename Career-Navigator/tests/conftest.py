"""Shared fixtures. Environment variables are set BEFORE the application is imported so every test works on a throw-away database."""
from __future__ import annotations

import copy
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_tmp = tempfile.mkdtemp(prefix="career-tests-")
os.environ.update({"DB_PATH": f"{_tmp}/store.json", "TRIPS_PATH": f"{_tmp}/trips.json", "UPLOAD_DIR": f"{_tmp}/uploads", "APP_ENV": "development",
                   "LLM_PROVIDER": "offline", "ENGINE_URL": "", "OPENROUTER_API_KEY": "", "ANTHROPIC_API_KEY": "", "TURN_URLS": "", "TURN_SECRET": ""})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend import compute, config, realtime, security  # noqa: E402
from backend.main import app as _app  # noqa: E402
from backend.store import store  # noqa: E402

BASELINE = copy.deepcopy(store.data)   # the seeded database, built once per test session
PW = config.DEMO_PASSWORD
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360000002000001e221bc330000000049454e44ae426082")


@pytest.fixture(autouse=True)
def clean_state():
    """Every test starts from the same seeded data and with all in-memory state (hub, breaker, rate limits, config overrides) reset."""
    store.data = copy.deepcopy(BASELINE)
    security._attempts.clear()
    compute.reset_state()
    realtime.hub.conns.clear(); realtime.live_calls.clear()
    saved = (config.ENGINE_URL, config.TURN_URLS, config.TURN_SECRET, config.CALL_RING_SECONDS, config.LLM_PROVIDER)
    yield
    config.ENGINE_URL, config.TURN_URLS, config.TURN_SECRET, config.CALL_RING_SECONDS, config.LLM_PROVIDER = saved


@pytest.fixture
def app():
    return _app


@pytest.fixture
def client():
    return TestClient(_app)


@pytest.fixture
def login():
    """login('mentor') -> a TestClient signed in as that role's demo account."""
    def make(role: str) -> TestClient:
        c = TestClient(_app)
        r = c.post("/api/auth/demo", json={"role": role})
        assert r.status_code == 200, r.text
        return c
    return make


@pytest.fixture
def seeker(login): return login("job seeker")
@pytest.fixture
def recruiter(login): return login("recruiter")
@pytest.fixture
def mentor(login): return login("mentor")
@pytest.fixture
def admin(login): return login("administrator")


@pytest.fixture
def guest(client):
    assert client.post("/api/auth/guest").status_code == 200
    return client


def user_by_email(email: str) -> dict:
    return next(u for u in store.data["users"] if u["email"] == email)


@pytest.fixture
def png(): return PNG


@pytest.fixture
def new_user():
    """new_user(role='job seeker', email=..., **extra) -> (signed-in TestClient, email) for a freshly registered and verified account."""
    def make(role="job seeker", email="new.person@example.com", password="Passw0rdOK", **extra):
        c = TestClient(_app)
        body = {"name": "New Person", "email": email, "password": password, "role": role, **extra}
        if role == "recruiter":
            body.setdefault("company", "Fresh Co")
        r = c.post("/api/auth/register", json=body)
        assert r.status_code == 200, r.text
        v = c.post("/api/auth/verify", json={"email": email, "code": r.json()["preview_code"]})
        assert v.status_code == 200, v.text
        return c, email
    return make
