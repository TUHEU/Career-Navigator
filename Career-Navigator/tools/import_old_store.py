"""Import accounts from an older Career Navigator store.json (same scrypt password format) into the current database.

    python tools/import_old_store.py path/to/old/store.json
Existing e-mail addresses are skipped. Passwords keep working. Jobs, posts and the like are NOT imported.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.main import store  # noqa: E402  (loads/creates the current database)
from backend.security import now_iso, uid  # noqa: E402
from backend.seed import _profile  # noqa: E402


def main(path: str) -> None:
    old = json.loads(Path(path).read_text(encoding="utf-8"))
    added = 0
    with store.tx() as db:
        known = {u["email"] for u in db["users"]}
        for u in old.get("users", []):
            if u.get("demo") or u["email"] in known or not str(u.get("password_hash", "")).startswith("scrypt$"):
                continue
            role = u["role"] if u["role"] in ("job seeker", "recruiter", "mentor", "administrator") else "job seeker"
            prof = _profile(role, u["name"], u["email"])
            prof.update({k: v for k, v in (u.get("profile") or {}).items() if k in prof and v})
            db["users"].append({"id": uid(), "name": u["name"], "email": u["email"], "role": role, "password_hash": u["password_hash"], "verified": bool(u.get("verified", True)),
                                "status": u.get("status", "active") if u.get("status") in ("active", "suspended", "deactivated") else "active", "demo": False, "seed": False,
                                "guest": False, "profile": prof, "preferences": {"language": "English", "theme": "dark", "email_notifications": True, "push_notifications": True, "sms_notifications": False},
                                "created_at": u.get("created_at") or now_iso(), "last_login_at": u.get("last_login_at")})
            added += 1
            print("imported", u["email"], f"({role})")
    print(f"Done: {added} account(s) imported.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
