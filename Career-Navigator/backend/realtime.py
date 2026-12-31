"""Real-time hub: presence, live chat events, typing, read receipts and WebRTC call signalling over one WebSocket per tab.

Design notes
* The server only relays *signalling* (offer/answer/ICE). Audio/video travel peer-to-peer (WebRTC), optionally through a TURN relay.
* Connections are kept in memory, so the core API runs as a single replica; to scale out, put Redis pub/sub behind `Hub.send`.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from . import config
from .messaging import add_message, can_chat, get_thread, msg_view, other_member, preview
from .security import notify, now_iso, uid, user_for_token
from .store import store

log = logging.getLogger("career.realtime")
router = APIRouter()


class Hub:
    def __init__(self) -> None:
        self.conns: dict[str, set[WebSocket]] = {}
        self.loop: asyncio.AbstractEventLoop | None = None

    def online_ids(self) -> set[str]:
        return {u for u, s in self.conns.items() if s}

    def is_online(self, user_id: str) -> bool:
        return bool(self.conns.get(user_id))

    async def send(self, user_id: str, event: dict) -> bool:
        sent, dead = False, []
        for ws in list(self.conns.get(user_id, ())):
            try:
                await ws.send_text(json.dumps(event, ensure_ascii=False))
                sent = True
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.conns.get(user_id, set()).discard(ws)
        return sent

    async def send_many(self, user_ids, event: dict) -> None:
        for u in set(user_ids):
            await self.send(u, event)

    def push(self, user_ids, event: dict) -> None:
        """Thread-safe: call from synchronous REST handlers running in the threadpool."""
        loop = self.loop
        if loop and loop.is_running():
            asyncio.run_coroutine_threadsafe(self.send_many(list(user_ids), event), loop)


hub = Hub()

# ------------------------------------------------------------------ calls
live_calls: dict[str, dict[str, Any]] = {}   # call_id -> {id, thread_id, caller, callee, video, state, ...}


def _contacts(user_id: str) -> set[str]:
    return {m for t in store.data["threads"] if user_id in t["member_ids"] for m in t["member_ids"] if m != user_id}


def _call_record(call_id: str) -> dict | None:
    return store.find("calls", id=call_id)


def _log_call(call: dict, status: str, duration: int = 0) -> None:
    """Persist the final outcome and drop a call bubble into the conversation (visible to both people)."""
    with store.tx() as db:
        rec = _call_record(call["id"])
        if rec:
            rec.update({"status": status, "ended_at": now_iso(), "duration": duration})
        thread = store.find("threads", id=call["thread_id"])
        if not thread:
            return
        m = add_message(db, thread, call["caller"], kind="call", call={"id": call["id"], "video": call["video"], "status": status, "duration": duration}, notify_others=False)
        if status == "missed":
            caller = store.find("users", id=call["caller"])
            notify(db, call["callee"], "Missed call", f"{caller['name'] if caller else 'Someone'} tried to call you.", "call", f"messages:{call['thread_id']}")
    event = {"type": "message", "message": msg_view(m)}
    hub.push([call["caller"], call["callee"]], event)


async def _finish(call_id: str, status: str, notify_users: bool = True) -> None:
    call = live_calls.pop(call_id, None)
    if not call:
        return
    timer = call.get("timer")
    if timer and timer is not asyncio.current_task():     # the ring-timeout task must not cancel itself
        timer.cancel()
    duration = int(time.time() - call["answered_at"]) if call.get("answered_at") else 0
    if status == "ended" and not call.get("answered_at"):
        status = "cancelled"
    if notify_users:
        await hub.send_many([call["caller"], call["callee"]], {"type": "call_ended", "call_id": call_id, "status": status, "duration": duration})
    await asyncio.to_thread(_log_call, call, status, duration)


async def _ring_timeout(call_id: str) -> None:
    await asyncio.sleep(config.CALL_RING_SECONDS)
    call = live_calls.get(call_id)
    if call and call["state"] == "ringing":
        await _finish(call_id, "missed")


def _busy(user_id: str) -> bool:
    return any(user_id in (c["caller"], c["callee"]) for c in live_calls.values())


async def _handle_call(user: dict, kind: str, p: dict) -> None:
    me = user["id"]
    if kind == "call_invite":
        thread = get_thread(p.get("thread_id", ""), me)
        other_id = other_member(thread, me) if thread else None
        other = store.find("users", id=other_id) if other_id else None
        if not thread or not other or other["status"] != "active" or not can_chat(user, other):
            return await hub.send(me, {"type": "call_failed", "reason": "not_allowed", "detail": "You can only call people you are allowed to message."})
        if _busy(me):
            return await hub.send(me, {"type": "call_failed", "reason": "busy", "detail": "You are already in a call."})
        video = bool(p.get("video", True))
        cid = uid()
        call = {"id": cid, "thread_id": thread["id"], "caller": me, "callee": other_id, "video": video, "state": "ringing", "answered_at": None, "timer": None}
        if not hub.is_online(other_id):
            live_calls[cid] = call
            with store.tx() as db:
                db["calls"].append({"id": cid, "thread_id": thread["id"], "caller_id": me, "callee_id": other_id, "video": video, "status": "ringing", "started_at": now_iso()})
            await hub.send(me, {"type": "call_failed", "reason": "offline", "detail": f"{other['name']} is offline — they will see a missed call.", "call_id": cid})
            return await _finish(cid, "missed", notify_users=False)
        if _busy(other_id):
            return await hub.send(me, {"type": "call_failed", "reason": "busy", "detail": f"{other['name']} is on another call."})
        live_calls[cid] = call
        with store.tx() as db:
            db["calls"].append({"id": cid, "thread_id": thread["id"], "caller_id": me, "callee_id": other_id, "video": video, "status": "ringing", "started_at": now_iso()})
        call["timer"] = asyncio.create_task(_ring_timeout(cid))
        await hub.send(other_id, {"type": "call_incoming", "call_id": cid, "thread_id": thread["id"], "video": video, "from": {"id": me, "name": user["name"], "picture": user["profile"].get("picture", ""), "role": user["role"]}})
        await hub.send(me, {"type": "call_ringing", "call_id": cid, "thread_id": thread["id"], "video": video, "to": {"id": other_id, "name": other["name"], "picture": other["profile"].get("picture", "")}})
        return
    call = live_calls.get(p.get("call_id", ""))
    if not call or me not in (call["caller"], call["callee"]):
        return
    other_id = call["callee"] if me == call["caller"] else call["caller"]
    if kind == "call_accept" and me == call["callee"] and call["state"] == "ringing":
        call["state"], call["answered_at"] = "active", time.time()
        if call.get("timer"):
            call["timer"].cancel()
        with store.tx():
            rec = _call_record(call["id"])
            if rec:
                rec.update({"status": "answered", "answered_at": now_iso()})
        await hub.send(call["caller"], {"type": "call_accepted", "call_id": call["id"]})
        await hub.send(me, {"type": "call_handled", "call_id": call["id"]})
    elif kind == "call_decline" and me == call["callee"] and call["state"] == "ringing":
        await _finish(call["id"], "declined")
    elif kind == "call_cancel" and me == call["caller"] and call["state"] == "ringing":
        await _finish(call["id"], "cancelled")
    elif kind == "call_end":
        await _finish(call["id"], "ended")
    elif kind == "call_signal" and call["state"] == "active" and p.get("data") is not None:
        await hub.send(other_id, {"type": "call_signal", "call_id": call["id"], "data": p["data"]})


# -------------------------------------------------------------------- socket
async def _announce_presence(user: dict, online: bool) -> None:
    await hub.send_many(_contacts(user["id"]), {"type": "presence", "user_id": user["id"], "online": online})


@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    user = user_for_token(ws.cookies.get(config.COOKIE_NAME))
    if not user or user["role"] == "guest":
        await ws.close(code=4401)
        return
    await ws.accept()
    hub.loop = asyncio.get_running_loop()
    uid_ = user["id"]
    first = not hub.is_online(uid_)
    hub.conns.setdefault(uid_, set()).add(ws)
    contacts = _contacts(uid_)
    await ws.send_text(json.dumps({"type": "hello", "user_id": uid_, "online": sorted(c for c in contacts if hub.is_online(c))}))
    if first:
        await _announce_presence(user, True)
    last_typing = 0.0
    try:
        while True:
            try:
                p = json.loads(await ws.receive_text())
            except json.JSONDecodeError:
                continue
            kind = p.get("type")
            if kind == "ping":
                await ws.send_text('{"type":"pong"}')
            elif kind == "typing":
                if time.time() - last_typing < 1.2:
                    continue
                last_typing = time.time()
                t = get_thread(p.get("thread_id", ""), uid_)
                if t:
                    await hub.send(other_member(t, uid_), {"type": "typing", "thread_id": t["id"], "user_id": uid_, "name": user["name"]})
            elif isinstance(kind, str) and kind.startswith("call_"):
                await _handle_call(user, kind, p)
    except WebSocketDisconnect:
        pass
    except Exception:
        log.exception("websocket error")
    finally:
        hub.conns.get(uid_, set()).discard(ws)
        if not hub.is_online(uid_):
            for cid in [c["id"] for c in live_calls.values() if uid_ in (c["caller"], c["callee"])]:
                await _finish(cid, "ended" if live_calls[cid]["state"] == "active" else "missed" if uid_ == live_calls[cid]["callee"] else "cancelled")
            await _announce_presence(user, False)
