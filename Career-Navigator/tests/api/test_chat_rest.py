import pytest

from backend import config, messaging
from backend.store import store

pytestmark = pytest.mark.api


@pytest.fixture
def tid(seeker):
    return next(t["id"] for t in seeker.get("/api/threads").json() if t["other"]["role"] == "mentor")


def test_thread_listing_has_preview_and_unread(seeker, mentor):
    t = next(t for t in seeker.get("/api/threads").json() if t["other"]["role"] == "mentor")
    assert t["last_message"]["text"] and set(t["other"]) >= {"id", "name", "online"} and t["unread"] == 0
    mentor.post(f"/api/threads/{t['id']}/messages", json={"text": "ping"})
    assert next(x for x in seeker.get("/api/threads").json() if x["id"] == t["id"])["unread"] == 1
    seeker.post(f"/api/threads/{t['id']}/read")
    assert next(x for x in seeker.get("/api/threads").json() if x["id"] == t["id"])["unread"] == 0


def test_starting_threads_follows_chat_permissions(recruiter, seeker, mentor):
    samuel = next(u for u in store.data["users"] if u["email"] == "samuel.n@example.com")
    assert recruiter.post("/api/threads", json={"user_id": samuel["id"]}).status_code == 200           # visible candidate
    assert mentor.post("/api/threads", json={"user_id": samuel["id"]}).status_code == 403             # no accepted mentorship
    assert seeker.post("/api/threads", json={"user_id": samuel["id"]}).status_code == 403             # seekers cannot DM each other
    assert seeker.post("/api/threads", json={"user_id": "nope"}).status_code == 404


def test_only_members_can_read_or_write_a_thread(tid, recruiter):
    assert recruiter.get(f"/api/threads/{tid}/messages").status_code == 404
    assert recruiter.post(f"/api/threads/{tid}/messages", json={"text": "intruder"}).status_code == 404


def test_message_validation_and_rate_limit(seeker, tid):
    assert seeker.post(f"/api/threads/{tid}/messages", json={"text": "   "}).status_code == 400
    assert seeker.post(f"/api/threads/{tid}/messages", json={"location": {"lat": 120, "lon": 0}}).status_code == 400
    codes = [seeker.post(f"/api/threads/{tid}/messages", json={"text": f"m{i}"}).status_code for i in range(63)]
    assert codes[0] == 200 and codes[-1] == 429


def test_replies_reactions_and_unknown_emoji(seeker, mentor, tid):
    m = seeker.post(f"/api/threads/{tid}/messages", json={"text": "original"}).json()
    r = mentor.post(f"/api/threads/{tid}/messages", json={"text": "answer", "reply_to": m["id"]}).json()
    assert r["reply_to"]["text"] == "original"
    assert list(mentor.post(f"/api/threads/{tid}/messages/{m['id']}/react", json={"emoji": "🔥"}).json()["reactions"]) == ["🔥"]
    assert mentor.post(f"/api/threads/{tid}/messages/{m['id']}/react", json={"emoji": "🔥"}).json()["reactions"] == {}     # toggles off
    assert mentor.post(f"/api/threads/{tid}/messages/{m['id']}/react", json={"emoji": "🤡"}).status_code == 400


def test_edit_window_and_ownership(seeker, mentor, tid, monkeypatch):
    m = seeker.post(f"/api/threads/{tid}/messages", json={"text": "typo"}).json()
    assert seeker.patch(f"/api/threads/{tid}/messages/{m['id']}", json={"text": "fixed"}).json()["edited_at"]
    assert mentor.patch(f"/api/threads/{tid}/messages/{m['id']}", json={"text": "hijack"}).status_code == 403
    assert seeker.patch(f"/api/threads/{tid}/messages/{m['id']}", json={"text": " "}).status_code == 400
    monkeypatch.setattr("backend.routers.chat.EDIT_WINDOW_S", -1)
    assert seeker.patch(f"/api/threads/{tid}/messages/{m['id']}", json={"text": "too late"}).status_code == 403


def test_delete_is_soft_and_hides_content(seeker, mentor, tid):
    m = seeker.post(f"/api/threads/{tid}/messages", json={"text": "secret"}).json()
    assert mentor.delete(f"/api/threads/{tid}/messages/{m['id']}").status_code == 403
    assert seeker.delete(f"/api/threads/{tid}/messages/{m['id']}").status_code == 200
    row = next(x for x in mentor.get(f"/api/threads/{tid}/messages").json()["messages"] if x["id"] == m["id"])
    assert row["deleted"] and row["text"] == "" and seeker.patch(f"/api/threads/{tid}/messages/{m['id']}", json={"text": "x"}).status_code == 404


def test_media_types_sizes_and_access(seeker, mentor, recruiter, tid, png, monkeypatch):
    photo = seeker.post(f"/api/threads/{tid}/media", files={"file": ("p.png", png, "image/png")}).json()
    assert photo["kind"] == "image" and photo["media"]["size"] == len(png)
    url = photo["media"]["url"]
    assert mentor.get(url).content == png and recruiter.get(url).status_code == 404 and mentor.get(url).headers["x-content-type-options"] == "nosniff"
    assert seeker.post(f"/api/threads/{tid}/media", files={"file": ("v.webm", b"\x1aE\xdf\xa3fake", "audio/webm;codecs=opus")}, data={"duration": "9999"}).json()["media"]["duration"] == 3600
    assert seeker.post(f"/api/threads/{tid}/media", files={"file": ("x.exe", b"MZ", "application/x-msdownload")}).status_code == 415
    assert seeker.post(f"/api/threads/{tid}/media", files={"file": ("fake.png", b"not an image", "image/png")}).status_code == 400
    assert seeker.post(f"/api/threads/{tid}/media", files={"file": ("e.png", b"", "image/png")}).status_code == 400
    monkeypatch.setattr(config, "MAX_UPLOAD_MB", 0)
    assert seeker.post(f"/api/threads/{tid}/media", files={"file": ("p.png", png, "image/png")}).status_code == 413


def test_deleting_a_media_message_removes_the_file(seeker, mentor, tid, png):
    photo = seeker.post(f"/api/threads/{tid}/media", files={"file": ("p.png", png, "image/png")}).json()
    seeker.delete(f"/api/threads/{tid}/messages/{photo['id']}")
    assert mentor.get(photo["media"]["url"]).status_code == 404 and not any(u["name"] == photo["media"]["url"].rsplit("/", 1)[-1] for u in store.data["uploads"])


def test_pdf_documents_download_as_attachments(seeker, mentor, tid):
    doc = seeker.post(f"/api/threads/{tid}/media", files={"file": ("cv.pdf", b"%PDF-1.4 hello", "application/pdf")}).json()
    r = mentor.get(doc["media"]["url"])
    assert r.headers["content-disposition"].startswith("attachment") and r.content.startswith(b"%PDF")


def test_rtc_config_has_stun_and_optional_turn(seeker):
    plain = seeker.get("/api/rtc/config").json()
    assert plain["iceServers"][0]["urls"] and plain["turn"] is False
    config.TURN_URLS, config.TURN_SECRET = ["turn:t.example.com:3478"], "s3cret"
    turn = seeker.get("/api/rtc/config").json()
    cred = turn["iceServers"][-1]
    assert turn["turn"] and cred["urls"] == ["turn:t.example.com:3478"] and cred["username"].split(":")[0].isdigit() and cred["credential"]


def test_presence_and_call_history_are_private(seeker, mentor):
    assert seeker.get("/api/presence").json() == {"online": []}
    assert seeker.get("/api/calls").json() == []
