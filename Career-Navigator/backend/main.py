"""Career Navigator API + static frontend."""
from __future__ import annotations

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .engine import get_engine
from .routers import admin, ai, auth, career, chat, community, dashboard, innovation, jobs, mentors, profile, recruiter, resumes, services
from .security import password_hash, uid, now_iso
from .seed import _profile, build_seed
from .store import store
from .realtime import router as realtime_router

store.load(build_seed)


def _bootstrap_admin() -> None:
    if config.ADMIN_EMAIL and config.ADMIN_PASSWORD and not store.find("users", email=config.ADMIN_EMAIL):
        with store.tx() as db:
            db["users"].append({"id": uid(), "name": "Platform Administrator", "email": config.ADMIN_EMAIL, "role": "administrator",
                                "password_hash": password_hash(config.ADMIN_PASSWORD), "verified": True, "status": "active", "demo": False, "seed": False,
                                "guest": False, "profile": _profile("administrator", "Platform Administrator", config.ADMIN_EMAIL, headline="Platform administrator"),
                                "preferences": {"language": "English", "theme": "dark", "email_notifications": True, "push_notifications": True, "sms_notifications": False},
                                "created_at": now_iso(), "last_login_at": None})


_bootstrap_admin()
if config.IS_PROD:  # never ship the public demo accounts to production
    with store.tx() as _db:
        for _u in _db["users"]:
            if _u.get("demo"):
                _u["status"] = "deactivated"

app = FastAPI(title="Career Navigator API", version="1.0.0", docs_url="/api/docs", openapi_url="/api/openapi.json")
app.add_middleware(CORSMiddleware, allow_origins=["http://127.0.0.1:5173", "http://localhost:5173", config.PUBLIC_APP_URL], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

api = APIRouter(prefix="/api")
for module in (auth, profile, jobs, recruiter, mentors, chat, community, resumes, career, ai, dashboard, admin, services, innovation):
    api.include_router(module.router)


def architecture() -> dict:
    """Self-description of the hybrid architecture (shown in the admin dashboard and checked by tests)."""
    return {"style": "hybrid", "mode": "hybrid" if config.ENGINE_URL else "standalone",
            "parts": [{"name": "core", "kind": "modular monolith", "stateful": True}, {"name": "engine", "kind": "stateless microservice", "deployed": "separate" if config.ENGINE_URL else "embedded"},
                      {"name": "realtime", "kind": "event-driven (WebSocket)", "stateful": True}, {"name": "web", "kind": "SPA/PWA + gateway"}]}


@api.get("/health")
def health():
    from .ai import llm
    from . import compute
    return {"status": "ok", "ai": llm.status(), "env": config.APP_ENV, "service": config.SERVICE_NAME, "engine": compute.engine_health(), "architecture": architecture()}


app.include_router(api)
app.include_router(realtime_router, prefix="/api")


@app.on_event("startup")
def warm_up() -> None:
    get_engine()


if config.FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=config.FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            return JSONResponse({"detail": "Not found"}, status_code=404)
        file = (config.FRONTEND_DIST / path).resolve()
        if path and file.is_file() and config.FRONTEND_DIST in file.parents:
            return FileResponse(file)
        return FileResponse(config.FRONTEND_DIST / "index.html")
