"""Mentor directory and mentorship requests."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from ..security import audit, current_user, member, notify, now_iso, require, uid
from ..store import store
from ..utils import norm, public_user

router = APIRouter(tags=["mentors"])


def _mentee_summary(u: dict) -> dict:
    return {**public_user(u), "skills": u["profile"].get("skills", []), "desired_role": u["profile"].get("desired_role", "")}


@router.get("/mentors")
def mentors(q: str = "", focus: str = "", user: dict = Depends(current_user)):
    terms = [t for t in norm(q).split() if t]
    mine = {r["mentor_id"]: r for r in store.data["mentor_requests"] if r["requester_id"] == user["id"] and r["status"] in ("Pending", "Accepted")}
    out = []
    for u in store.data["users"]:
        if u["role"] != "mentor" or u["status"] != "active" or not u.get("verified"):
            continue
        p = u["profile"]
        hay = norm(" ".join([u["name"], p.get("title", ""), p.get("company", ""), p.get("bio", ""), *p.get("focus", [])]))
        if any(t not in hay for t in terms) or (focus and norm(focus) not in norm(" ".join(p.get("focus", [])))):
            continue
        accepted = sum(1 for r in store.data["mentor_requests"] if r["mentor_id"] == u["id"] and r["status"] == "Accepted")
        req = mine.get(u["id"])
        out.append({**public_user(u), "mentees": accepted, "request": {"id": req["id"], "status": req["status"], "thread_id": req.get("thread_id")} if req else None})
    return sorted(out, key=lambda m: -m["mentees"])


@router.post("/mentor-requests")
def request_mentor(body: dict[str, Any], user: dict = Depends(require("job seeker"))):
    message, goal = str(body.get("message", "")).strip(), str(body.get("goal", "")).strip()[:140]
    if len(message) < 10:
        raise HTTPException(400, "Introduce yourself in at least 10 characters so the mentor can respond")
    with store.tx() as db:
        mentor = store.find("users", id=body.get("mentor_id"))
        if not mentor or mentor["role"] != "mentor" or mentor["status"] != "active":
            raise HTTPException(404, "Mentor not found")
        if any(r["mentor_id"] == mentor["id"] and r["requester_id"] == user["id"] and r["status"] in ("Pending", "Accepted") for r in db["mentor_requests"]):
            raise HTTPException(409, "You already have an open request with this mentor")
        item = {"id": uid(), "mentor_id": mentor["id"], "mentor_name": mentor["name"], "requester_id": user["id"], "requester_name": user["name"], "goal": goal,
                "message": message[:1200], "status": "Pending", "thread_id": None, "created_at": now_iso(), "updated_at": now_iso()}
        db["mentor_requests"].insert(0, item)
        notify(db, mentor["id"], "Mentorship request", f"{user['name']} requested your mentorship.", "mentorship", "requests")
    return item


@router.get("/mentor-requests")
def my_requests(user: dict = Depends(member)):
    if user["role"] == "job seeker":
        rows = [r for r in store.data["mentor_requests"] if r["requester_id"] == user["id"]]
    elif user["role"] == "mentor":
        rows = [r for r in store.data["mentor_requests"] if r["mentor_id"] == user["id"]]
    elif user["role"] == "administrator":
        rows = store.data["mentor_requests"]
    else:
        raise HTTPException(403, "This action is not available for your account role")
    out = []
    for r in sorted(rows, key=lambda r: r["updated_at"], reverse=True):
        mentee = store.find("users", id=r["requester_id"])
        mentor = store.find("users", id=r["mentor_id"])
        out.append({**r, "mentee": _mentee_summary(mentee) if mentee else None, "mentor": public_user(mentor) if mentor else None})
    return out


@router.patch("/mentor-requests/{rid}")
def update_request(rid: str, body: dict[str, str], user: dict = Depends(member)):
    status = body.get("status")
    with store.tx() as db:
        item = store.find("mentor_requests", id=rid)
        if not item:
            raise HTTPException(404, "Mentorship request not found")
        if user["id"] == item["mentor_id"]:
            allowed = ("Accepted", "Declined", "Completed")
        elif user["id"] == item["requester_id"]:
            allowed = ("Withdrawn",)
        else:
            raise HTTPException(403, "This request belongs to another account")
        if status not in allowed:
            raise HTTPException(400, "That change is not allowed for your role")
        if status == "Completed" and item["status"] != "Accepted":
            raise HTTPException(400, "Only accepted mentorships can be completed")
        if status in ("Accepted", "Declined") and item["status"] != "Pending":
            raise HTTPException(400, "This request has already been answered")
        item["status"], item["updated_at"] = status, now_iso()
        other = item["requester_id"] if user["id"] == item["mentor_id"] else item["mentor_id"]
        if status == "Accepted":
            thread = next((t for t in db["threads"] if t["kind"] == "mentor" and set(t["member_ids"]) == {item["mentor_id"], item["requester_id"]}), None)
            if not thread:
                thread = {"id": uid(), "kind": "mentor", "member_ids": [item["mentor_id"], item["requester_id"]], "created_at": now_iso(), "last_at": now_iso(), "last_read": {}}
                db["threads"].append(thread)
                db["messages"].append({"id": uid(), "thread_id": thread["id"], "sender_id": item["mentor_id"], "created_at": now_iso(),
                                       "text": f"Hi {item['requester_name'].split()[0]}, I accepted your request. How can I help you?"})
                thread["last_at"] = now_iso()
            item["thread_id"] = thread["id"]
        notify(db, other, "Mentorship request updated", f"{user['name']} marked your mentorship request as {status.lower()}.", "mentorship", "messages" if status == "Accepted" else "mentors")
        audit(db, f"Mentorship {status.lower()}", user, item["id"])
    return item
