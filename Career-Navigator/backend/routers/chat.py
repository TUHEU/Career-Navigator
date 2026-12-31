"""Chat API: threads, rich messages (text, photos, video, voice notes, files, location), replies, reactions, edit/delete, read receipts,
protected media downloads, call history and WebRTC configuration. Live delivery happens through the WebSocket hub (backend/realtime.py)."""
from __future__ import annotations

import base64
import hashlib
import hmac
import time
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from .. import config
from ..messaging import EDIT_WINDOW_S, REACTIONS, add_message, can_chat, get_thread, msg_view, other_member, preview
from ..realtime import hub
from ..security import member, now_iso, rate_limit, uid
from ..store import store
from ..utils import public_user

router = APIRouter(tags=["chat"])

MEDIA = {
    "image/jpeg": ("image", "jpg"), "image/png": ("image", "png"), "image/webp": ("image", "webp"), "image/gif": ("image", "gif"),
    "audio/webm": ("audio", "webm"), "audio/ogg": ("audio", "ogg"), "audio/mp4": ("audio", "m4a"), "audio/mpeg": ("audio", "mp3"), "audio/wav": ("audio", "wav"),
    "audio/aac": ("audio", "aac"), "audio/x-m4a": ("audio", "m4a"),
    "video/mp4": ("video", "mp4"), "video/webm": ("video", "webm"), "video/quicktime": ("video", "mov"),
    "application/pdf": ("file", "pdf"), "text/plain": ("file", "txt"),
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ("file", "docx"),
}
MAGIC = {"image/jpeg": b"\xff\xd8", "image/png": b"\x89PNG", "image/gif": b"GIF8", "application/pdf": b"%PDF", "application/vnd.openxmlformats-officedocument.wordprocessingml.document": b"PK"}


def _thread(tid: str, user: dict) -> dict:
    t = get_thread(tid, user["id"])
    if not t:
        raise HTTPException(404, "Conversation not found")
    return t


def _view(t: dict, user: dict) -> dict:
    other_id = other_member(t, user["id"])
    other = store.find("users", id=other_id)
    msgs = [m for m in store.data["messages"] if m["thread_id"] == t["id"]]
    last_read = t.get("last_read", {}).get(user["id"], "")
    last = msgs[-1] if msgs else None
    return {"id": t["id"], "kind": t["kind"], "other": {**public_user(other), "online": hub.is_online(other_id)} if other else {"id": other_id, "name": "Deleted user", "role": "", "online": False},
            "last_message": {"text": preview(last)[:120], "at": last["created_at"], "mine": last["sender_id"] == user["id"]} if last else None, "last_at": t.get("last_at", t["created_at"]),
            "unread": sum(1 for m in msgs if m["sender_id"] != user["id"] and m["created_at"] > last_read and m.get("kind") != "call")}


def _emit(t: dict, event: dict) -> None:
    hub.push(t["member_ids"], event)


@router.get("/threads")
def threads(user: dict = Depends(member)):
    mine = [t for t in store.data["threads"] if user["id"] in t["member_ids"]]
    return sorted((_view(t, user) for t in mine), key=lambda v: v["last_at"], reverse=True)


@router.post("/threads")
def start_thread(body: dict[str, Any], user: dict = Depends(member)):
    other = store.find("users", id=body.get("user_id"))
    if not other or other["id"] == user["id"] or other["status"] != "active" or other["role"] == "guest":
        raise HTTPException(404, "User not found")
    if not can_chat(user, other):
        raise HTTPException(403, "You can message this person once a mentorship is accepted or after a recruiter connection")
    with store.tx() as db:
        t = next((t for t in db["threads"] if set(t["member_ids"]) == {user["id"], other["id"]}), None)
        if not t:
            t = {"id": uid(), "kind": "direct", "member_ids": [user["id"], other["id"]], "created_at": now_iso(), "last_at": now_iso(), "last_read": {}}
            db["threads"].append(t)
    return _view(t, user)


@router.get("/threads/{tid}/messages")
def messages(tid: str, after: str = "", user: dict = Depends(member)):
    t = _thread(tid, user)
    rows = [m for m in store.data["messages"] if m["thread_id"] == tid and (not after or m["created_at"] > after)][-300:]
    other_id = other_member(t, user["id"])
    return {"messages": [{**msg_view(m), "mine": m["sender_id"] == user["id"]} for m in rows], "thread": _view(t, user), "other_last_read": t.get("last_read", {}).get(other_id, ""),
            "other_online": hub.is_online(other_id)}


def _publish(t: dict, m: dict) -> dict:
    _emit(t, {"type": "message", "message": msg_view(m)})
    return {**msg_view(m), "mine": True}


@router.post("/threads/{tid}/messages")
def send(tid: str, body: dict[str, Any], user: dict = Depends(member)):
    t = _thread(tid, user)
    rate_limit(f"msg:{user['id']}", 60, 60)
    kind = "location" if body.get("location") else "text"
    text = str(body.get("text", "")).strip()
    loc = None
    if kind == "location":
        try:
            lat, lon = float(body["location"]["lat"]), float(body["location"]["lon"])
        except (KeyError, TypeError, ValueError):
            raise HTTPException(400, "Invalid location")
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise HTTPException(400, "Invalid location")
        loc = {"lat": round(lat, 6), "lon": round(lon, 6), "label": str(body["location"].get("label", "Shared location"))[:80]}
    elif not text:
        raise HTTPException(400, "Message cannot be empty")
    with store.tx() as db:
        m = add_message(db, t, user["id"], kind=kind, text=text, location=loc, reply_to=body.get("reply_to"), online=hub.online_ids())
    return _publish(t, m)


@router.post("/threads/{tid}/media")
async def send_media(tid: str, file: UploadFile = File(...), text: str = Form(""), reply_to: str = Form(""), duration: float = Form(0), user: dict = Depends(member)):
    t = _thread(tid, user)
    rate_limit(f"media:{user['id']}", 30, 60)
    ctype = (file.content_type or "").split(";", 1)[0].strip().lower()
    if ctype not in MEDIA:
        raise HTTPException(415, "Unsupported file type. Use a photo, video, voice note, PDF, Word or text file.")
    limit = config.MAX_UPLOAD_MB * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"File too large (maximum {config.MAX_UPLOAD_MB} MB)")
    if not data:
        raise HTTPException(400, "The file is empty")
    if ctype in MAGIC and not data.startswith(MAGIC[ctype]):
        raise HTTPException(400, "The file content does not match its type")
    kind, ext = MEDIA[ctype]
    name = f"{uuid.uuid4().hex}.{ext}"
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    (config.UPLOAD_DIR / name).write_bytes(data)
    media = {"url": f"/api/media/{name}", "kind": kind, "name": Path(file.filename or f"file.{ext}").name[:120], "content_type": ctype, "size": len(data), "duration": round(max(0.0, min(duration, 3600)), 1)}
    with store.tx() as db:
        db["uploads"].append({"name": name, "thread_id": tid, "owner_id": user["id"], "content_type": ctype, "kind": kind, "size": len(data), "created_at": now_iso()})
        m = add_message(db, t, user["id"], kind=kind, text=text.strip()[:500], media=media, reply_to=reply_to or None, online=hub.online_ids())
    return _publish(t, m)


@router.get("/media/{name}")
def media(name: str, user: dict = Depends(member)):
    up = next((u for u in store.data["uploads"] if u["name"] == name), None)
    if not up or user["id"] not in (store.find("threads", id=up["thread_id"]) or {}).get("member_ids", []):
        raise HTTPException(404, "File not found")
    path = config.UPLOAD_DIR / name
    if not path.is_file():
        raise HTTPException(404, "File not found")
    headers = {"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"}
    if up["kind"] == "file":
        headers["Content-Disposition"] = f'attachment; filename="{name}"'
    return FileResponse(path, media_type=up["content_type"], headers=headers)


def _own_message(tid: str, mid: str, user: dict) -> tuple[dict, dict]:
    t = _thread(tid, user)
    m = next((x for x in store.data["messages"] if x["id"] == mid and x["thread_id"] == tid), None)
    if not m or m.get("deleted"):
        raise HTTPException(404, "Message not found")
    if m["sender_id"] != user["id"]:
        raise HTTPException(403, "You can only change your own messages")
    return t, m


@router.patch("/threads/{tid}/messages/{mid}")
def edit(tid: str, mid: str, body: dict[str, Any], user: dict = Depends(member)):
    t, m = _own_message(tid, mid, user)
    text = str(body.get("text", "")).strip()
    if m.get("kind", "text") != "text":
        raise HTTPException(400, "Only text messages can be edited")
    if not text:
        raise HTTPException(400, "Message cannot be empty")
    if time.time() - __import__("datetime").datetime.fromisoformat(m["created_at"]).timestamp() > EDIT_WINDOW_S:
        raise HTTPException(403, "Messages can be edited for 5 minutes after sending")
    with store.tx():
        m["text"], m["edited_at"] = text[:2000], now_iso()
    _emit(t, {"type": "message_updated", "message": msg_view(m)})
    return {**msg_view(m), "mine": True}


@router.delete("/threads/{tid}/messages/{mid}")
def delete(tid: str, mid: str, user: dict = Depends(member)):
    t, m = _own_message(tid, mid, user)
    with store.tx() as db:
        if m.get("media"):
            name = m["media"]["url"].rsplit("/", 1)[-1]
            (config.UPLOAD_DIR / name).unlink(missing_ok=True)
            db["uploads"] = [u for u in db["uploads"] if u["name"] != name]
        m.update({"deleted": True, "text": "", "media": None, "location": None, "reply_to": None, "reactions": {}})
    _emit(t, {"type": "message_updated", "message": msg_view(m)})
    return {"ok": True}


@router.post("/threads/{tid}/messages/{mid}/react")
def react(tid: str, mid: str, body: dict[str, Any], user: dict = Depends(member)):
    t = _thread(tid, user)
    emoji = body.get("emoji")
    if emoji not in REACTIONS:
        raise HTTPException(400, "Unsupported reaction")
    m = next((x for x in store.data["messages"] if x["id"] == mid and x["thread_id"] == tid and not x.get("deleted")), None)
    if not m:
        raise HTTPException(404, "Message not found")
    with store.tx():
        r = m.setdefault("reactions", {})
        users = r.setdefault(emoji, [])
        users.remove(user["id"]) if user["id"] in users else users.append(user["id"])
        if not users:
            r.pop(emoji, None)
    _emit(t, {"type": "message_updated", "message": msg_view(m)})
    return {"reactions": m["reactions"]}


@router.post("/threads/{tid}/read")
def mark_read(tid: str, user: dict = Depends(member)):
    t = _thread(tid, user)
    now = now_iso()
    with store.tx():
        t.setdefault("last_read", {})[user["id"]] = now
    hub.push([other_member(t, user["id"])], {"type": "read", "thread_id": tid, "user_id": user["id"], "at": now})
    return {"ok": True}


# ------------------------------------------------------------- calls & presence
@router.get("/rtc/config")
def rtc_config(user: dict = Depends(member)):
    """ICE servers for WebRTC: public STUN plus (when configured) a TURN relay with short-lived credentials."""
    servers: list[dict] = [{"urls": config.STUN_URLS}] if config.STUN_URLS else []
    if config.TURN_URLS and config.TURN_SECRET:
        username = f"{int(time.time()) + 6 * 3600}:{user['id']}"
        credential = base64.b64encode(hmac.new(config.TURN_SECRET.encode(), username.encode(), hashlib.sha1).digest()).decode()
        servers.append({"urls": config.TURN_URLS, "username": username, "credential": credential})
    return {"iceServers": servers, "turn": bool(config.TURN_URLS and config.TURN_SECRET)}


@router.get("/calls")
def call_history(user: dict = Depends(member)):
    rows = [c for c in store.data["calls"] if user["id"] in (c["caller_id"], c["callee_id"])]
    out = []
    for c in sorted(rows, key=lambda c: c["started_at"], reverse=True)[:50]:
        other = store.find("users", id=c["callee_id"] if c["caller_id"] == user["id"] else c["caller_id"])
        out.append({**c, "outgoing": c["caller_id"] == user["id"], "other": public_user(other) if other else None})
    return out


@router.get("/presence")
def presence(user: dict = Depends(member)):
    contacts = {m for t in store.data["threads"] if user["id"] in t["member_ids"] for m in t["member_ids"] if m != user["id"]}
    return {"online": sorted(c for c in contacts if hub.is_online(c))}
