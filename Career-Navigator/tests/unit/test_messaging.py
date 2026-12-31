import pytest

from backend import messaging
from backend.store import store
from tests.conftest import user_by_email

pytestmark = pytest.mark.unit
U = user_by_email


def test_can_chat_rules():
    amina, mentor = U("amina.demo@career.navigator"), U("mentor.demo@career.navigator")
    samuel, recruiter, admin = U("samuel.n@example.com"), U("recruiter.demo@career.navigator"), U("admin.demo@career.navigator")
    assert messaging.can_chat(amina, mentor) and messaging.can_chat(mentor, amina)      # accepted mentorship
    assert not messaging.can_chat(samuel, mentor)                                        # request still pending
    assert messaging.can_chat(recruiter, amina)                                          # visible candidate
    amina["profile"]["visible_to_recruiters"] = False
    assert messaging.can_chat(recruiter, amina)                                          # …she applied to this recruiter's job
    samuel["profile"]["visible_to_recruiters"] = False
    other = U("sandrine@douala-digital.example")
    assert not messaging.can_chat(other, samuel)                                         # hidden and never applied to her jobs
    assert messaging.can_chat(admin, samuel) and not messaging.can_chat(amina, samuel)   # admins talk to anyone; seekers not to each other
    assert not messaging.can_chat({"role": "guest"}, amina)


def test_msg_view_hides_deleted_content():
    live = {"id": "1", "thread_id": "t", "sender_id": "u", "kind": "text", "text": "hi", "created_at": "x", "reactions": {"👍": ["u"]}}
    gone = {**live, "deleted": True}
    assert messaging.msg_view(live)["text"] == "hi" and messaging.msg_view(live)["reactions"]
    assert messaging.msg_view(gone) == {"id": "1", "thread_id": "t", "sender_id": "u", "kind": "deleted", "text": "", "created_at": "x", "deleted": True, "reactions": {}}


@pytest.mark.parametrize("m,expected", [({"kind": "audio"}, "Voice message"), ({"kind": "image"}, "Photo"), ({"kind": "location"}, "Location"), ({"kind": "text", "text": "hello"}, "hello"),
                                         ({"kind": "call", "call": {"status": "missed", "video": False}}, "Missed call"), ({"kind": "call", "call": {"status": "ended", "video": True, "duration": 75}}, "1:15"),
                                         ({"deleted": True}, "deleted")])
def test_preview(m, expected):
    assert expected in messaging.preview(m)


def test_add_message_notifies_only_offline_recipients_once():
    thread = next(t for t in store.data["threads"])
    a, b = thread["member_ids"]
    before = len(store.data["notifications"])
    messaging.add_message(store.data, thread, a, text="one", online={b})
    assert len(store.data["notifications"]) == before                  # recipient is online → no notification
    messaging.add_message(store.data, thread, a, text="two", online=set())
    messaging.add_message(store.data, thread, a, text="three", online=set())
    assert len(store.data["notifications"]) == before + 1              # one unread notification per conversation
    assert thread["last_read"][a] == thread["last_at"]


def test_reply_snapshot_and_other_member():
    thread = next(iter(store.data["threads"]))
    a, b = thread["member_ids"]
    first = messaging.add_message(store.data, thread, a, text="original", notify_others=False)
    second = messaging.add_message(store.data, thread, b, text="answer", reply_to=first["id"], notify_others=False)
    assert second["reply_to"]["text"] == "original" and second["reply_to"]["sender_id"] == a
    assert messaging.other_member(thread, a) == b and messaging.get_thread("nope", a) is None and messaging.get_thread(thread["id"], "stranger") is None
