"""AI assistant chat with stored history."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from ..ai import assistant, llm
from ..security import current_user, now_iso, rate_limit, uid
from ..store import store

router = APIRouter(prefix="/ai", tags=["ai"])
GUEST_LIMIT = 8


@router.get("/status")
def status(user: dict = Depends(current_user)):
    return llm.status()


@router.get("/history")
def history(user: dict = Depends(current_user)):
    return [h for h in store.data["ai_history"] if h["user_id"] == user["id"]][-60:]


@router.delete("/history")
def clear(user: dict = Depends(current_user)):
    with store.tx() as db:
        db["ai_history"] = [h for h in db["ai_history"] if h["user_id"] != user["id"]]
    return {"ok": True}


@router.post("/chat")
def chat(body: dict[str, Any], user: dict = Depends(current_user)):
    text = str(body.get("message", "")).strip()
    if not text:
        raise HTTPException(400, "Ask a career question")
    if len(text) > 2000:
        raise HTTPException(400, "Please keep your message under 2,000 characters")
    rate_limit("ai:" + user["id"], 40, 600)
    past = [h for h in store.data["ai_history"] if h["user_id"] == user["id"]]
    if user["role"] == "guest" and sum(1 for h in past if h["role"] == "user") >= GUEST_LIMIT:
        raise HTTPException(403, "You've reached the guest limit. Create a free account to keep chatting with the assistant.")
    result = assistant.reply(user, text, past, store.data)
    with store.tx() as db:
        db["ai_history"].append({"id": uid(), "user_id": user["id"], "role": "user", "text": text, "created_at": now_iso()})
        db["ai_history"].append({"id": uid(), "user_id": user["id"], "role": "assistant", "text": result["reply"], "created_at": now_iso(),
                                 "actions": result["actions"], "suggestions": result["suggestions"], "source": result["source"]})
        mine = [h for h in db["ai_history"] if h["user_id"] == user["id"]]
        if len(mine) > 200:
            drop = {h["id"] for h in mine[:-200]}
            db["ai_history"] = [h for h in db["ai_history"] if h["id"] not in drop]
    return result
