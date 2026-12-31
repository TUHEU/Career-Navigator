"""Stateless compute layer (AI engine, optimisation, routing, triage, queues, CV ranking).

Every function takes a JSON-friendly dict and returns a JSON-friendly dict, so the same code can run
  * in-process inside the core API (default), or
  * remotely inside the engine microservice (`backend.engine_app`) when ENGINE_URL is configured.
`call(name, payload)` picks the right path and transparently falls back to local execution if the engine service is down.
"""
from __future__ import annotations

import base64
import json
import logging
import random
import threading
import time
from typing import Any, Callable

import httpx
from fastapi import HTTPException

from . import config
from .engine import get_engine
from .engine.errors import NotFound
from .utils import skill_ids, skill_name

log = logging.getLogger("career.compute")


class ComputeError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


def _have(raw: Any) -> list[str]:
    raw = raw or []
    skills = get_engine().career.skills
    ids = [s for s in raw if s in skills] or skill_ids(raw)
    return list(dict.fromkeys(ids))


def _ctx(p: dict) -> tuple[float, bool, bool]:
    try:
        hour = float(p.get("hour", 9))
    except (TypeError, ValueError):
        raise ComputeError(400, "Hour must be a number")
    return max(0.0, min(23.75, hour)), bool(p.get("rain")), bool(p.get("weekend"))


# ------------------------------------------------------------------ career AI
def career_meta(p: dict) -> dict:
    c = get_engine().career
    return {"skills": [{"id": k, "name": v["name"], "weeks": v["weeks"]} for k, v in c.skills.items()],
            "roles": [{"id": k, "name": v["name"], "required": [skill_name(s) for s in v["required"]]} for k, v in c.roles.items()]}


def career_analyze(p: dict) -> dict:
    text = str(p.get("text", "")).strip()
    if len(text) < 30:
        raise ComputeError(400, "Paste at least a few lines of your CV")
    return get_engine().cv.analyze(text[:20000])


def career_upload(p: dict) -> dict:
    return get_engine().cv.analyze_file(base64.b64decode(p["data_b64"]))


def career_path(p: dict) -> dict:
    return get_engine().career.learning_path(_have(p.get("have")), p.get("role"))


def career_plan(p: dict) -> dict:
    weeks = max(1, min(104, int(p.get("weeks", 8))))
    out = get_engine().career.study_plan(_have(p.get("have")), weeks)
    out.pop("history", None)
    return out


def career_fit(p: dict) -> dict:
    years = float(p.get("years", 0))
    edu = p.get("education") if p.get("education") in ("secondary", "bachelor", "master") else "secondary"
    out = get_engine().career.match(_have(p.get("have")), years, edu)
    seen, uniq = set(), []
    for m in out["matches"]:
        if m["title"] not in seen:
            seen.add(m["title"]); uniq.append(m)
    return {"matches": uniq[:12], "years": years, "education": edu}


GENERAL = ["Tell me about yourself in one minute.", "Why do you want to work in this field?", "Describe a project you are proud of. What was your role and result?",
           "Tell me about a time you faced a difficult bug or problem. How did you solve it?", "Describe a time you worked in a team and disagreed. What happened?",
           "How do you learn a new technology quickly? Give an example.", "Tell me about a deadline you almost missed. What did you do?", "Where do you see yourself in two years?"]
TECH = {"python": "Explain the difference between a list and a tuple in Python and when you would use each.", "sql": "What is the difference between INNER JOIN and LEFT JOIN? Give an example.",
        "react": "What problem do hooks solve in React? Explain useState and useEffect.", "javascript": "Explain closures in JavaScript with a short example.",
        "docker": "What is the difference between a Docker image and a container?", "git": "How would you resolve a merge conflict? What is the difference between merge and rebase?",
        "rest_api": "What makes an API RESTful? Which HTTP methods and status codes would you use for a todo list API?", "flask": "How does a Flask request flow from URL to response? What are blueprints for?",
        "flutter": "What is the difference between StatelessWidget and StatefulWidget in Flutter?", "linux": "How do you find which process is using a port on Linux and stop it?",
        "testing": "What is the difference between unit, integration and end-to-end tests?", "machine_learning": "What is overfitting and how can you reduce it?",
        "networking": "Explain what happens when you type a URL in the browser and press Enter.", "ui_ux": "How would you test whether a new sign-up screen is easy to use?"}


def interview_question(p: dict) -> dict:
    kind, have = p.get("kind", "behavioral"), _have(p.get("have"))
    roles = get_engine().career.roles
    if p.get("role") in roles:
        have = list(dict.fromkeys(roles[p["role"]]["required"] + have))
    tech = [TECH[s] for s in have if s in TECH]
    pool = tech if kind == "technical" and tech else GENERAL
    q = random.choice([x for x in pool if x != p.get("previous")] or pool)
    return {"question": q, "kind": "technical" if pool is tech else "behavioral",
            "tips": ["Structure your answer with STAR: Situation, Task, Action, Result.", "Aim for 60–90 seconds. Use “I” to show your own contribution.", "Finish with a measurable result or a lesson learned."]
            if pool is GENERAL else ["Define the concept in one sentence, then give a small example.", "Mention a trade-off or common mistake.", "Say how you used it in a project."]}


# ------------------------------------------------------------- CV ranking
def rank(p: dict) -> dict:
    cands = []
    for c in p["candidates"]:
        d = {k: v for k, v in c.items() if k != "data_b64"}
        if c.get("data_b64"):
            d["data"] = base64.b64decode(c["data_b64"])
        cands.append(d)
    result = get_engine().ranker.rank(p["job"], cands, p.get("lang", "en"), True, True, p.get("actor", ""))
    return json.loads(json.dumps(result, default=str))


def rank_report(p: dict) -> dict:
    from .engine.domains.reports import csv_report, pdf_report
    res, fmt = p["ranking"], p.get("format", "pdf")
    data = pdf_report(res) if fmt == "pdf" else csv_report(res).encode("utf-8-sig")
    return {"content_b64": base64.b64encode(data).decode(), "media": "application/pdf" if fmt == "pdf" else "text/csv; charset=utf-8",
            "name": "candidate-ranking." + fmt}


# --------------------------------------------------------------- travel
def travel_meta(p: dict) -> dict:
    m = get_engine().national.meta()
    return {"cities": m["cities"], "regions": m["regions"], "categories": m["categories"], "interests": m["interests"]}


def travel_search(p: dict) -> dict:
    return {"results": get_engine().national.search(str(p.get("q") or "")[:80], p.get("city") or None, p.get("category") or None, p.get("types") or None,
                                                    max(1, min(40, int(p.get("limit", 12)))))}


def _geo(result: dict, start: Any, end: Any, h: float, rain: bool, wk: bool, end_point: dict | None = None) -> dict:
    nat = get_engine().national
    try:
        plan = nat.plan(start, [end], h, rain, wk, False)
        result["geometry"], result["waypoints"] = plan["geometry"], plan["waypoints"]
    except Exception:
        try:
            a, z = nat.endpoint(start), end_point or nat.endpoint(end)
            result["waypoints"] = [{"name": a["name"], "lat": a["lat"], "lon": a["lon"], "kind": "start", "num": 0}, {"name": z["name"], "lat": z["lat"], "lon": z["lon"], "kind": "stop", "num": 1}]
            result["geometry"] = [[a["lon"], a["lat"]], [z["lon"], z["lat"]]]
        except Exception:
            pass
    return result


def travel_journey(p: dict) -> dict:
    h, rain, wk = _ctx(p)
    mode = p.get("mode") if p.get("mode") in ("time", "distance") else "time"
    return _geo(get_engine().national.journey(p.get("from"), p.get("to"), h, rain, wk, mode), p.get("from"), p.get("to"), h, rain, wk)


def travel_plan(p: dict) -> dict:
    h, rain, wk = _ctx(p)
    return get_engine().national.plan(p.get("start"), p.get("stops") or [], h, rain, wk, bool(p.get("round_trip")))


def travel_departure(p: dict) -> dict:
    _, rain, wk = _ctx(p)
    return get_engine().national.departure(p.get("from"), p.get("to"), rain, wk, float(p.get("earliest", 5)), float(p.get("latest", 22)))


def travel_nearest(p: dict) -> dict:
    h, rain, wk = _ctx(p)
    r = get_engine().national.nearest(p.get("from"), p.get("types") or ["health"], h, rain, wk)
    t = r.get("to") or {}
    return _geo(r, p.get("from"), t.get("id"), h, rain, wk, t) if t else r


def travel_recommend(p: dict) -> dict:
    return get_engine().national.recommend(p.get("interests") or [], p.get("city") or None, [], max(1, min(30, int(p.get("limit", 8)))))


# --------------------------------------------------------------- health & queues
def health_meta(p: dict) -> dict:
    e = get_engine()
    return {**e.health.public_meta(), "locations": [{"id": n["id"], "name": n["name"]} for n in e.trip.public_nodes()]}


def health_triage(p: dict) -> dict:
    h, rain, wk = _ctx(p)
    symptoms = p.get("symptoms") or []
    if not isinstance(symptoms, list) or not symptoms:
        raise ComputeError(400, "Select at least one symptom")
    try:
        days = max(0.0, min(60.0, float(p.get("days", 1))))
    except (TypeError, ValueError):
        raise ComputeError(400, "Days must be a number")
    return get_engine().health.triage(symptoms, p.get("age", "adult"), days, p.get("location") or None, h, rain, wk)


def queue_meta(p: dict) -> dict:
    return get_engine().queue.public_meta()


def queue_recommend(p: dict) -> dict:
    cell = p.get("cell") or [0, 0]
    if not (isinstance(cell, (list, tuple)) and len(cell) == 2):
        raise ComputeError(400, "cell must be [row, col]")
    h, _, _ = _ctx(p)
    return get_engine().queue.recommend(p.get("service"), (int(cell[0]), int(cell[1])), p.get("queue"), h, max(1, min(3, int(p.get("priority", 1)))))


def queue_schedule(p: dict) -> dict:
    q = get_engine().queue
    h, _, _ = _ctx(p)
    return q.schedule(p.get("tickets") or q.demo_tickets(max(2, min(30, int(p.get("n", 10)))), int(p.get("seed", 1))), h, p.get("busy"))


def queue_tune(p: dict) -> dict:
    return get_engine().queue.tune_dispatch()


LOCAL: dict[str, Callable[[dict], dict]] = {
    f.__name__: f for f in (career_meta, career_analyze, career_upload, career_path, career_plan, career_fit, interview_question, rank, rank_report, travel_meta, travel_search,
                            travel_journey, travel_plan, travel_departure, travel_nearest, travel_recommend, health_meta, health_triage, queue_meta, queue_recommend, queue_schedule, queue_tune)}


def run_local(name: str, payload: dict) -> dict:
    """Execute a compute function in this process, mapping engine errors to ComputeError."""
    if name not in LOCAL:
        raise ComputeError(404, f"Unknown compute function: {name}")
    try:
        return LOCAL[name](payload)
    except ComputeError:
        raise
    except NotFound as exc:
        raise ComputeError(404, str(exc) or "Not found")
    except (ValueError, KeyError, TypeError) as exc:
        raise ComputeError(400, str(exc.args[0]) if exc.args else "Invalid request")


# ----------------------------------------------------------------- dispatcher
stats = {"remote": 0, "local": 0, "fallback": 0, "circuit_opened": 0}
_lock = threading.Lock()
_client: httpx.Client | None = None


class Breaker:
    """Circuit breaker for the engine microservice: after N consecutive failures stop trying for a cool-down period.

    closed → calls go to the engine; open → calls run in-process immediately (no waiting on a dead service);
    half-open (after the cool-down) → one trial call decides whether to close again."""

    def __init__(self) -> None:
        self.failures, self.opened_until = 0, 0.0

    @property
    def state(self) -> str:
        if self.opened_until and time.time() < self.opened_until:
            return "open"
        return "half-open" if self.opened_until else "closed"

    def allow(self) -> bool:
        return self.state != "open"

    def success(self) -> None:
        self.failures, self.opened_until = 0, 0.0

    def failure(self) -> None:
        self.failures += 1
        if self.failures >= config.ENGINE_CB_FAILURES:
            if self.state != "open":
                stats["circuit_opened"] += 1
            self.opened_until = time.time() + config.ENGINE_CB_COOLDOWN_S


breaker = Breaker()


def reset_state() -> None:
    """Used by tests: forget counters and close the circuit."""
    for k in stats:
        stats[k] = 0
    breaker.success()


def _http() -> httpx.Client:
    global _client
    with _lock:
        if _client is None:
            _client = httpx.Client(timeout=httpx.Timeout(config.ENGINE_TIMEOUT_S, connect=config.ENGINE_CONNECT_TIMEOUT_S), limits=httpx.Limits(max_connections=40, max_keepalive_connections=10))
        return _client


def call(name: str, payload: dict | None = None) -> dict:
    """Run `name` on the engine microservice when configured, otherwise (or if it is unavailable) in-process."""
    payload = payload or {}
    if config.ENGINE_URL:
        if breaker.allow():
            try:
                r = _http().post(f"{config.ENGINE_URL}/internal/{name}", json=payload, headers={"X-Internal-Token": config.INTERNAL_TOKEN})
                if r.status_code == 200:
                    breaker.success(); stats["remote"] += 1
                    return r.json()
                if r.status_code in (400, 404, 422):
                    breaker.success()   # the service is healthy: the *request* was invalid
                    raise HTTPException(r.status_code, (r.json() or {}).get("detail", "Invalid request"))
                breaker.failure()
                log.warning("engine service answered %s for %s; falling back to local", r.status_code, name)
            except (httpx.TransportError, ValueError) as exc:
                breaker.failure()
                log.warning("engine service unreachable (%s); falling back to local for %s", type(exc).__name__, name)
        stats["fallback"] += 1
    else:
        stats["local"] += 1
    try:
        return run_local(name, payload)
    except ComputeError as exc:
        raise HTTPException(exc.status, exc.message)


def engine_health() -> dict:
    if not config.ENGINE_URL:
        return {"mode": "in-process", **stats}
    try:
        r = _http().get(f"{config.ENGINE_URL}/health", timeout=2.0)
        return {"mode": "remote", "reachable": r.status_code == 200, "url": config.ENGINE_URL, "circuit": breaker.state, **stats}
    except httpx.HTTPError:
        return {"mode": "remote", "reachable": False, "url": config.ENGINE_URL, "circuit": breaker.state, **stats}
