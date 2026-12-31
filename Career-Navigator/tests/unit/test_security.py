import pytest
from fastapi import HTTPException

from backend import security
from backend.store import store

pytestmark = pytest.mark.unit


def test_password_hash_roundtrip_and_salting():
    h1, h2 = security.password_hash("Secret123"), security.password_hash("Secret123")
    assert h1 != h2 and h1.startswith("scrypt$")
    assert security.password_matches("Secret123", h1) and not security.password_matches("secret123", h1)
    assert not security.password_matches("x", "garbage") and not security.password_matches("x", "")


@pytest.mark.parametrize("pw", ["short1", "nonumbersatall", "12345678901", "a" * 129 + "1"])
def test_weak_passwords_are_rejected(pw):
    with pytest.raises(HTTPException) as e:
        security.check_password_strength(pw)
    assert e.value.status_code == 400


def test_strong_password_accepted():
    security.check_password_strength("Passw0rdOK")


@pytest.mark.parametrize("raw,ok", [("A@b.co", True), ("  USER@Example.COM ", True), ("nope", False), ("a@b", False), ("", False)])
def test_normal_email(raw, ok):
    if ok:
        assert security.normal_email(raw) == raw.strip().casefold()
    else:
        with pytest.raises(HTTPException):
            security.normal_email(raw)


def test_codes_are_single_use_limited_and_expire():
    u = {}
    code = security.issue_code(u, "c")
    assert len(code) == 6 and code != u["c"]["hash"]
    assert not security.code_valid(u, "c", "000000") or code == "000000"
    assert security.code_valid(u, "c", code) and u["c"] is None          # consumed
    assert not security.code_valid(u, "c", code)
    code = security.issue_code(u, "c")
    u["c"]["expires_at"] = "2000-01-01T00:00:00+00:00"
    assert not security.code_valid(u, "c", code)                         # expired
    code = security.issue_code(u, "c")
    for _ in range(5):
        security.code_valid(u, "c", "bad")
    assert not security.code_valid(u, "c", code)                         # too many tries


def test_rate_limit_blocks_after_limit():
    for _ in range(3):
        security.rate_limit("k", limit=3, window=60)
    with pytest.raises(HTTPException) as e:
        security.rate_limit("k", limit=3, window=60)
    assert e.value.status_code == 429


def test_notify_and_audit_are_capped_and_stamped():
    db = store.data
    security.notify(db, "u1", "T" * 300, "B" * 900, "info", "x")
    n = db["notifications"][0]
    assert len(n["title"]) == 120 and len(n["body"]) == 400 and n["read"] is False
    security.audit(db, "Something", {"email": "a@b.c"}, "subject")
    assert db["audit_log"][-1]["actor"] == "a@b.c"
