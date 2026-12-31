import asyncio
import time

import pytest

from backend import config, realtime
from backend.store import store
from tests.realtime.conftest import until

pytestmark = pytest.mark.realtime


@pytest.fixture
def pair(live):
    s, m = live.token("job seeker"), live.token("mentor")
    tid = live.mentor_thread(s)
    with live.socket(s) as ws_s, live.socket(m) as ws_m:
        until(ws_s, "hello"); until(ws_m, "hello"); until(ws_s, "presence")
        yield live, s, m, tid, ws_s, ws_m


def ring(pair, video=True):
    live, s, m, tid, ws_s, ws_m = pair
    ws_s.send_json({"type": "call_invite", "thread_id": tid, "video": video})
    r = until(ws_s, "call_ringing"); inc = until(ws_m, "call_incoming")
    assert inc["call_id"] == r["call_id"]
    return inc


def test_accepted_call_relays_signalling_and_logs_the_outcome(pair):
    live, s, m, tid, ws_s, ws_m = pair
    inc = ring(pair)
    assert inc["video"] is True and inc["from"]["name"] == "Amina Tchoumi"
    ws_m.send_json({"type": "call_accept", "call_id": inc["call_id"]})
    assert until(ws_s, "call_accepted")["call_id"] == inc["call_id"] and until(ws_m, "call_handled")
    ws_s.send_json({"type": "call_signal", "call_id": inc["call_id"], "data": {"sdp": {"type": "offer", "sdp": "x"}}}); assert until(ws_m, "call_signal")["data"]["sdp"]["type"] == "offer"
    ws_m.send_json({"type": "call_signal", "call_id": inc["call_id"], "data": {"candidate": {"candidate": "c"}}}); assert until(ws_s, "call_signal")["data"]["candidate"]
    time.sleep(1.1)
    ws_m.send_json({"type": "call_end", "call_id": inc["call_id"]})
    ended = until(ws_s, "call_ended"); assert ended["status"] == "ended" and ended["duration"] >= 1
    bubble = until(ws_m, "message")["message"]
    assert bubble["kind"] == "call" and bubble["call"]["status"] == "ended" and bubble["call"]["video"] is True
    rec = next(c for c in store.data["calls"] if c["id"] == inc["call_id"])
    assert rec["status"] == "ended" and rec["duration"] >= 1 and rec["answered_at"]


def test_declined_call_is_logged_for_both_sides(pair):
    live, s, m, tid, ws_s, ws_m = pair
    inc = ring(pair, video=False)
    ws_m.send_json({"type": "call_decline", "call_id": inc["call_id"]})
    assert until(ws_s, "call_ended")["status"] == "declined"
    assert until(ws_m, "call_ended")["status"] == "declined"
    assert any(c["status"] == "declined" and not c["video"] for c in live.client.get("/api/calls", headers=live.H(s)).json())


def test_caller_can_cancel_while_ringing(pair):
    live, s, m, tid, ws_s, ws_m = pair
    inc = ring(pair)
    ws_s.send_json({"type": "call_cancel", "call_id": inc["call_id"]})
    assert until(ws_m, "call_ended")["status"] == "cancelled"


def test_second_call_while_busy_is_rejected(pair):
    live, s, m, tid, ws_s, ws_m = pair
    ring(pair)
    ws_s.send_json({"type": "call_invite", "thread_id": tid}); assert until(ws_s, "call_failed")["reason"] == "busy"


def test_unanswered_call_times_out_as_missed(pair):
    live, s, m, tid, ws_s, ws_m = pair
    config.CALL_RING_SECONDS = 1
    inc = ring(pair)
    assert until(ws_s, "call_ended")["status"] == "missed"
    assert any(n["title"] == "Missed call" for n in live.client.get("/api/notifications", headers=live.H(m)).json()["items"])


def test_calling_someone_offline_is_logged_as_a_missed_call(live):
    s, m = live.token("job seeker"), live.token("mentor"); tid = live.mentor_thread(s)
    with live.socket(s) as ws_s:
        until(ws_s, "hello")
        ws_s.send_json({"type": "call_invite", "thread_id": tid}); assert until(ws_s, "call_failed")["reason"] == "offline"
    assert any(c["status"] == "missed" for c in live.client.get("/api/calls", headers=live.H(m)).json())
    assert any(n["title"] == "Missed call" for n in live.client.get("/api/notifications", headers=live.H(m)).json()["items"])


def test_calls_follow_chat_permissions(pair):
    live, s, m, tid, ws_s, ws_m = pair
    for r in store.data["mentor_requests"]:
        r["status"] = "Withdrawn"                                       # the mentorship is over → no more calls on that thread
    ws_s.send_json({"type": "call_invite", "thread_id": tid}); assert until(ws_s, "call_failed")["reason"] == "not_allowed"


def test_third_parties_cannot_inject_signals_or_hang_up_calls(live):
    s, m, r = live.token("job seeker"), live.token("mentor"), live.token("recruiter"); tid = live.mentor_thread(s)
    with live.socket(s) as ws_s, live.socket(m) as ws_m, live.socket(r) as ws_r:
        for w in (ws_s, ws_m, ws_r): until(w, "hello")
        ws_s.send_json({"type": "call_invite", "thread_id": tid}); inc = until(ws_m, "call_incoming")
        ws_m.send_json({"type": "call_accept", "call_id": inc["call_id"]}); until(ws_s, "call_accepted"); until(ws_m, "call_handled")
        ws_r.send_json({"type": "call_signal", "call_id": inc["call_id"], "data": {"sdp": "evil"}})
        ws_r.send_json({"type": "call_end", "call_id": inc["call_id"]})
        ws_m.send_json({"type": "ping"}); assert ws_m.receive_json()["type"] == "pong"       # nothing was forwarded to the mentor
        assert inc["call_id"] in realtime.live_calls                                          # and the call is still running


def test_closing_the_socket_ends_an_active_call(live):
    s, m = live.token("job seeker"), live.token("mentor"); tid = live.mentor_thread(s)
    with live.socket(m) as ws_m:
        until(ws_m, "hello")
        with live.socket(s) as ws_s:
            until(ws_s, "hello")
            ws_s.send_json({"type": "call_invite", "thread_id": tid}); inc = until(ws_m, "call_incoming")
            ws_m.send_json({"type": "call_accept", "call_id": inc["call_id"]}); until(ws_s, "call_accepted")
        assert until(ws_m, "call_ended")["status"] == "ended"
        assert inc["call_id"] not in realtime.live_calls
