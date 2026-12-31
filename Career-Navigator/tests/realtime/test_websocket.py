import time

import pytest

from tests.realtime.conftest import until, until_where

pytestmark = pytest.mark.realtime


def test_socket_is_refused_for_anonymous_visitors_and_guests(live):
    live.client.post("/api/auth/guest"); guest = live.client.cookies.get("career_navigator_session"); live.client.cookies.clear()
    for headers in ({}, live.H(guest), live.H("not-a-real-token")):
        with pytest.raises(Exception):
            with live.client.websocket_connect("/api/ws", headers=headers) as ws:
                ws.receive_json()


def test_presence_is_shared_with_contacts_only(live):
    s, m, r = live.token("job seeker"), live.token("mentor"), live.token("recruiter")
    with live.socket(s) as ws_s:
        assert until(ws_s, "hello")["online"] == []
        with live.socket(m) as ws_m:
            assert until(ws_m, "hello")["online"]                              # the seeker is already online for the mentor
            ev = until(ws_s, "presence"); assert ev["online"] is True
            with live.socket(r) as ws_r:                                       # the recruiter shares no conversation with either of them
                until(ws_r, "hello")
        ws_s.send_json({"type": "ping"}); assert until(ws_s, "pong")["type"] == "pong"
    # leaving tells the remaining contacts
    with live.socket(s) as ws_s:
        until(ws_s, "hello")


def test_live_delivery_typing_and_read_receipts(live):
    s, m = live.token("job seeker"), live.token("mentor"); tid = live.mentor_thread(s)
    with live.socket(s) as ws_s, live.socket(m) as ws_m:
        until(ws_s, "hello"); until(ws_m, "hello")
        sent = live.client.post(f"/api/threads/{tid}/messages", json={"text": "Hello live!"}, headers=live.H(s)).json()
        got = until(ws_m, "message")["message"]
        assert got["id"] == sent["id"] and got["text"] == "Hello live!" and got["sender_id"] == sent["sender_id"]
        ws_m.send_json({"type": "typing", "thread_id": tid}); assert until(ws_s, "typing")["thread_id"] == tid
        live.client.post(f"/api/threads/{tid}/read", headers=live.H(m)); assert until(ws_s, "read")["user_id"] != sent["sender_id"]


def test_typing_is_throttled_and_limited_to_conversation_members(live):
    s, m, r = live.token("job seeker"), live.token("mentor"), live.token("recruiter"); tid = live.mentor_thread(s)
    with live.socket(s) as ws_s, live.socket(m) as ws_m, live.socket(r) as ws_r:
        for w in (ws_s, ws_m, ws_r): until(w, "hello")
        ws_r.send_json({"type": "typing", "thread_id": tid})              # not a member → silently ignored
        for _ in range(5): ws_s.send_json({"type": "typing", "thread_id": tid})
        assert until(ws_m, "typing")["thread_id"] == tid
        ws_m.send_json({"type": "ping"}); ev = ws_m.receive_json()
        assert ev["type"] == "pong", "flood of typing events must collapse into one"


def test_edits_reactions_and_deletes_are_pushed(live):
    s, m = live.token("job seeker"), live.token("mentor"); tid = live.mentor_thread(s)
    with live.socket(s) as ws_s, live.socket(m) as ws_m:
        until(ws_s, "hello"); until(ws_m, "hello")
        msg = live.client.post(f"/api/threads/{tid}/messages", json={"text": "v1"}, headers=live.H(s)).json(); until(ws_m, "message")
        live.client.patch(f"/api/threads/{tid}/messages/{msg['id']}", json={"text": "v2"}, headers=live.H(s)); assert until(ws_m, "message_updated")["message"]["text"] == "v2"
        live.client.post(f"/api/threads/{tid}/messages/{msg['id']}/react", json={"emoji": "👍"}, headers=live.H(m))
        assert until_where(ws_s, "message_updated", lambda e: e["message"]["reactions"])["message"]["reactions"]["👍"]     # skips the sender's own edit echo
        live.client.delete(f"/api/threads/{tid}/messages/{msg['id']}", headers=live.H(s)); ev = until_where(ws_m, "message_updated", lambda e: e["message"]["deleted"])["message"]
        assert ev["deleted"] and ev["text"] == "" and ev["kind"] == "deleted"


def test_media_messages_are_pushed_and_protected(live, png):
    s, m, r = live.token("job seeker"), live.token("mentor"), live.token("recruiter"); tid = live.mentor_thread(s)
    with live.socket(m) as ws_m:
        until(ws_m, "hello")
        note = live.client.post(f"/api/threads/{tid}/media", files={"file": ("v.webm", b"\x1aE\xdf\xa3fake", "audio/webm")}, data={"duration": "3"}, headers=live.H(s)).json()
        ev = until(ws_m, "message")["message"]
        assert ev["kind"] == "audio" and ev["media"]["duration"] == 3
    assert live.client.get(ev["media"]["url"], headers=live.H(m)).status_code == 200
    assert live.client.get(ev["media"]["url"], headers=live.H(r)).status_code == 404 and live.client.get(ev["media"]["url"]).status_code == 401
