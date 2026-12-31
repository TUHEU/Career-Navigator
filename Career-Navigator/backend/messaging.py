"""Shared messaging helpers (used by the REST chat API and the real-time WebSocket hub)."""
from __future__ import annotations

from typing import Any

from .security import notify, now_iso, uid
from .store import store

EDIT_WINDOW_S = 300
REACTIONS = ("👍", "❤️", "😂", "😮", "😢", "🙏", "🎉", "🔥")
KIND_LABEL = {"image": "📷 Photo", "audio": "🎤 Voice message", "video": "🎬 Video", "file": "📎 File", "location": "📍 Location"}


def can_chat(a: dict, b: dict) -> bool:
    """Who may talk (and therefore call) whom: accepted mentorships, recruiter↔visible candidates, administrators with anyone."""
    roles = {a["role"], b["role"]}
    if "guest" in roles:
        return False
    if "administrator" in roles:
        return True
    if roles == {"mentor", "job seeker"}:
        m, s = (a, b) if a["role"] == "mentor" else (b, a)
        return any(r["mentor_id"] == m["id"] and r["requester_id"] == s["id"] and r["status"] in ("Accepted", "Completed") for r in store.data["mentor_requests"])
    if roles == {"recruiter", "job seeker"}:
        r, s = (a, b) if a["role"] == "recruiter" else (b, a)
        if s["profile"].get("visible_to_recruiters", True):
            return True
        mine = {j["id"] for j in store.data["jobs"] if j["posted_by"] == r["id"]}
        return any(x["user_id"] == s["id"] and x["job_id"] in mine for x in store.data["applications"])
    return False


def get_thread(tid: str, user_id: str) -> dict | None:
    t = store.find("threads", id=tid)
    return t if t and user_id in t["member_ids"] else None


def other_member(thread: dict, user_id: str) -> str | None:
    return next((m for m in thread["member_ids"] if m != user_id), None)


def msg_view(m: dict) -> dict[str, Any]:
    """Public representation of a message (deleted messages keep their slot but lose their content)."""
    if m.get("deleted"):
        return {"id": m["id"], "thread_id": m["thread_id"], "sender_id": m["sender_id"], "kind": "deleted", "text": "", "created_at": m["created_at"], "deleted": True, "reactions": {}}
    return {"id": m["id"], "thread_id": m["thread_id"], "sender_id": m["sender_id"], "kind": m.get("kind", "text"), "text": m.get("text", ""), "media": m.get("media"),
            "location": m.get("location"), "reply_to": m.get("reply_to"), "reactions": m.get("reactions", {}), "edited_at": m.get("edited_at"), "call": m.get("call"),
            "created_at": m["created_at"], "deleted": False}


def preview(m: dict | None) -> str:
    if not m:
        return ""
    if m.get("deleted"):
        return "Message deleted"
    k = m.get("kind", "text")
    if k == "call":
        c = m.get("call") or {}
        return ("📞 " if not c.get("video") else "🎥 ") + {"missed": "Missed call", "declined": "Declined call", "cancelled": "Cancelled call"}.get(c.get("status"), f"Call · {c.get('duration', 0) // 60}:{c.get('duration', 0) % 60:02d}")
    return KIND_LABEL.get(k) or (m.get("text") or "")[:120]


def add_message(db: dict, thread: dict, sender_id: str, *, kind: str = "text", text: str = "", media: dict | None = None, location: dict | None = None,
                reply_to: str | None = None, call: dict | None = None, notify_others: bool = True, online: set[str] | None = None) -> dict:
    """Store a message, bump the thread and (for offline recipients) create one unread notification per conversation."""
    reply = None
    if reply_to:
        orig = next((x for x in db["messages"] if x["id"] == reply_to and x["thread_id"] == thread["id"]), None)
        if orig and not orig.get("deleted"):
            who = store.find("users", id=orig["sender_id"])
            reply = {"id": orig["id"], "sender_id": orig["sender_id"], "sender_name": who["name"] if who else "", "kind": orig.get("kind", "text"), "text": preview(orig)}
    m = {"id": uid(), "thread_id": thread["id"], "sender_id": sender_id, "kind": kind, "text": text[:2000], "media": media, "location": location, "reply_to": reply, "reactions": {},
         "created_at": now_iso(), "call": call}
    db["messages"].append(m)
    thread["last_at"] = m["created_at"]
    thread.setdefault("last_read", {})[sender_id] = m["created_at"]
    if notify_others:
        sender = store.find("users", id=sender_id)
        for rid in thread["member_ids"]:
            if rid != sender_id and (online is None or rid not in online):
                if not any(n["user_id"] == rid and n["kind"] == "message" and not n["read"] and n["link"] == f"messages:{thread['id']}" for n in db["notifications"]):
                    notify(db, rid, "New message", f"{sender['name'] if sender else 'Someone'}: {preview(m)[:80]}", "message", f"messages:{thread['id']}")
    return m
