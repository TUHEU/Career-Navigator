"""Environment-driven settings for Career Navigator."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def _flag(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "on")


APP_ENV = os.getenv("APP_ENV", "development").lower()
IS_PROD = APP_ENV == "production"
DB_PATH = Path(os.getenv("DB_PATH", ROOT / "database" / "store.json"))
FRONTEND_DIST = ROOT / "frontend" / "dist"

COOKIE_NAME = "career_navigator_session"
COOKIE_SECURE = _flag("COOKIE_SECURE")
SESSION_DAYS_REMEMBER = 30
SESSION_HOURS_DEFAULT = 24
PUBLIC_APP_URL = os.getenv("PUBLIC_APP_URL", "http://127.0.0.1:8000").rstrip("/")

# Roles
ROLES = ("job seeker", "recruiter", "mentor", "administrator")
SIGNUP_ROLES = ("job seeker", "recruiter", "mentor")
DEMO_PASSWORD = "CareerDemo!2026"

# AI providers (all optional; the offline assistant always works)
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "auto").lower()  # auto | openrouter | anthropic | offline
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
OPENROUTER_BASE_URL = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openrouter/auto")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
ANTHROPIC_BASE_URL = os.getenv("ANTHROPIC_BASE_URL", "https://api.anthropic.com").rstrip("/")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5")
LLM_TIMEOUT_S = float(os.getenv("LLM_TIMEOUT_S", "45"))

# Optional admin bootstrap
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "").strip().lower()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")

# Microservices: when ENGINE_URL is set, heavy AI/optimisation work is delegated to the stateless engine service
# (backend.engine_app). If it is unreachable the core API falls back to running the same code in-process.
ENGINE_URL = os.getenv("ENGINE_URL", "").strip().rstrip("/")
INTERNAL_TOKEN = os.getenv("INTERNAL_TOKEN", "dev-internal-token")
ENGINE_TIMEOUT_S = float(os.getenv("ENGINE_TIMEOUT_S", "60"))
SERVICE_NAME = os.getenv("SERVICE_NAME", "core-api")

# Real-time chat & calls
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", ROOT / "database" / "uploads"))
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "25"))
TURN_URLS = [u.strip() for u in os.getenv("TURN_URLS", "").split(",") if u.strip()]   # e.g. turn:turn.example.com:3478,turns:turn.example.com:5349
TURN_SECRET = os.getenv("TURN_SECRET", "")                                          # coturn "static-auth-secret" (time-limited credentials)
STUN_URLS = [u.strip() for u in os.getenv("STUN_URLS", "stun:stun.l.google.com:19302").split(",") if u.strip()]
CALL_RING_SECONDS = int(os.getenv("CALL_RING_SECONDS", "35"))
ENGINE_CB_FAILURES = int(os.getenv("ENGINE_CB_FAILURES", "3"))        # consecutive failures before the circuit opens
ENGINE_CB_COOLDOWN_S = float(os.getenv("ENGINE_CB_COOLDOWN_S", "15"))   # seconds the circuit stays open (calls run in-process meanwhile)
ENGINE_CONNECT_TIMEOUT_S = float(os.getenv("ENGINE_CONNECT_TIMEOUT_S", "2"))
