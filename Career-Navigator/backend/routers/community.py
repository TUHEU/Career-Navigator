"""Community feed: posts, likes, comments and moderation."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from ..security import audit, current_user, member, notify, now_iso, require, uid
from ..store import store
from ..utils import public_user

router = APIRouter(prefix="/community", tags=["community"])


def _post_view(p: dict, user: dict) -> dict:
    author = store.find("users", id=p["author_id"])
    likes = [l for l in store.data["likes"] if l["post_id"] == p["id"]]
    return {**p, "author": public_user(author) if author else {"name": "Deleted user", "role": ""}, "likes": len(likes),
            "liked": any(l["user_id"] == user["id"] for l in likes), "comments": sum(1 for c in store.data["comments"] if c["post_id"] == p["id"])}


@router.get("")
def feed(user: dict = Depends(current_user)):
    posts = sorted(store.data["posts"], key=lambda p: p["created_at"], reverse=True)
    return [_post_view(p, user) for p in posts[:100]]


@router.post("")
def create(body: dict[str, Any], user: dict = Depends(member)):
    text = str(body.get("text", "")).strip()
    if not 3 <= len(text) <= 800:
        raise HTTPException(400, "Write between 3 and 800 characters")
    with store.tx() as db:
        p = {"id": uid(), "author_id": user["id"], "text": text, "created_at": now_iso(), "flagged": False}
        db["posts"].insert(0, p)
    return _post_view(p, user)


@router.post("/{pid}/like")
def like(pid: str, user: dict = Depends(member)):
    with store.tx() as db:
        post = store.find("posts", id=pid)
        if not post:
            raise HTTPException(404, "Post not found")
        mine = next((l for l in db["likes"] if l["post_id"] == pid and l["user_id"] == user["id"]), None)
        if mine:
            db["likes"].remove(mine)
        else:
            db["likes"].append({"post_id": pid, "user_id": user["id"]})
            if post["author_id"] != user["id"]:
                notify(db, post["author_id"], "New like", f"{user['name']} liked your post.", "community", "community")
    return _post_view(post, user)


@router.get("/{pid}/comments")
def comments(pid: str, user: dict = Depends(current_user)):
    rows = [c for c in store.data["comments"] if c["post_id"] == pid]
    out = []
    for c in rows:
        a = store.find("users", id=c["author_id"])
        out.append({**c, "author": public_user(a) if a else {"name": "Deleted user", "role": ""}})
    return out


@router.post("/{pid}/comments")
def comment(pid: str, body: dict[str, Any], user: dict = Depends(member)):
    text = str(body.get("text", "")).strip()
    if not 1 <= len(text) <= 500:
        raise HTTPException(400, "Comments must contain 1 to 500 characters")
    with store.tx() as db:
        post = store.find("posts", id=pid)
        if not post:
            raise HTTPException(404, "Post not found")
        c = {"id": uid(), "post_id": pid, "author_id": user["id"], "text": text, "created_at": now_iso()}
        db["comments"].append(c)
        if post["author_id"] != user["id"]:
            notify(db, post["author_id"], "New comment", f"{user['name']} commented on your post.", "community", "community")
    return {**c, "author": public_user(user)}


@router.post("/{pid}/flag")
def flag(pid: str, user: dict = Depends(member)):
    with store.tx():
        post = store.find("posts", id=pid)
        if not post:
            raise HTTPException(404, "Post not found")
        post["flagged"] = True
    return {"ok": True}


@router.delete("/{pid}")
def delete(pid: str, user: dict = Depends(member)):
    with store.tx() as db:
        post = store.find("posts", id=pid)
        if not post:
            raise HTTPException(404, "Post not found")
        if post["author_id"] != user["id"] and user["role"] != "administrator":
            raise HTTPException(403, "You can only delete your own posts")
        db["posts"].remove(post)
        db["comments"] = [c for c in db["comments"] if c["post_id"] != pid]
        db["likes"] = [l for l in db["likes"] if l["post_id"] != pid]
        if user["role"] == "administrator":
            audit(db, "Removed community post", user, pid)
    return {"ok": True}
