"""Engine microservice: stateless AI / optimisation / routing / ranking compute. No database, no sessions.

Run:  uvicorn backend.engine_app:app --port 8001
It is meant to be reachable only from the core API (internal network / ClusterIP / NetworkPolicy) and requires a shared internal token.
"""
from __future__ import annotations

import hmac
import time

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import PlainTextResponse

from . import compute, config
from .engine import get_engine

app = FastAPI(title="Career Navigator Engine", version="1.0.0", docs_url=None, redoc_url=None, openapi_url=None)
STARTED = time.time()
counters: dict[str, int] = {}


@app.on_event("startup")
def warm_up() -> None:
    get_engine()  # load models once so the first request is fast and readiness is meaningful


@app.get("/health")
def health():
    return {"status": "ok", "service": "engine", "uptime_s": round(time.time() - STARTED), "functions": len(compute.LOCAL)}


@app.get("/ready")
def ready():
    get_engine()
    return {"ready": True}


@app.get("/metrics")
def metrics():
    lines = ["# TYPE engine_requests_total counter"] + [f'engine_requests_total{{function="{k}"}} {v}' for k, v in sorted(counters.items())]
    return PlainTextResponse("\n".join(lines) + "\n")


@app.post("/internal/{name}")
async def internal(name: str, request: Request, x_internal_token: str = Header(default="")):
    if not hmac.compare_digest(x_internal_token, config.INTERNAL_TOKEN):
        raise HTTPException(401, "Invalid internal token")
    if name not in compute.LOCAL:
        raise HTTPException(404, "Unknown function")
    try:
        payload = await request.json()
    except ValueError:
        raise HTTPException(400, "Body must be JSON")
    counters[name] = counters.get(name, 0) + 1
    from starlette.concurrency import run_in_threadpool
    try:
        return await run_in_threadpool(compute.run_local, name, payload)
    except compute.ComputeError as exc:
        raise HTTPException(exc.status, exc.message)
