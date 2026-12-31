# Architecture — Career Navigator (hybrid: modular monolith + microservice + real-time, on Docker & Kubernetes)

## Architectural style: hybrid
Career Navigator deliberately combines four styles, each used where it fits best:

| Style | Where | Why |
|---|---|---|
| **Modular monolith** | `core` (FastAPI): identity, recruitment, mentoring, messaging, content, admin | Strongly related, transactional data (users, jobs, applications, chats) stays in one deployable with one data store — simple, consistent, easy to reason about |
| **Microservice** | `engine` (FastAPI, stateless) | CPU-heavy, spiky, independent of user data → scale and isolate it separately |
| **Event-driven / real-time** | WebSocket hub inside `core` | Presence, typing, live messages and call signalling are *push* events, not request/response |
| **Client-heavy SPA + PWA** | `web` (React + TypeScript, nginx gateway) | One code base for PC and phone, installable, works offline for the shell |

The same code runs in two **deployment modes** (chosen only by configuration):

| Mode | How | When to use |
|---|---|---|
| `standalone` | `python run.py` or `docker compose -f docker-compose.standalone.yml up` — `ENGINE_URL` empty, the engine runs inside `core` | laptop, demo, small deployments |
| `hybrid` | `docker compose up` / Kubernetes — `ENGINE_URL` set, engine is its own service | production-like, scalable, fault-isolated |

`GET /api/health` reports the mode (`architecture.mode`), the engine status and the circuit-breaker state; the admin dashboard shows it.

## Resilience: circuit breaker + graceful degradation
`compute.call()` is the only door to the engine. After `ENGINE_CB_FAILURES` (default 3) consecutive failures the **circuit opens** for `ENGINE_CB_COOLDOWN_S` (default 15 s): requests run in-process immediately instead of waiting on a dead service. After the cool-down one trial request (half-open) decides whether to close the circuit again. Validation errors (HTTP 400) never trip the breaker. Result: a crashed or overloaded engine pod costs some speed, never availability.

## Architecture rules that are enforced by tests
`tests/architecture/` fails the build if someone breaks the design:
* the engine process never imports the data layer (store, sessions, routers, real-time hub) — it stays stateless;
* the `engine` package is a leaf (depends on nothing else in the app);
* routers reach compute only through `compute.call()` (the trip store is the single documented exception);
* compose/Kubernetes invariants: engine not published, `ClusterIP` only, NetworkPolicy allows `core → engine` and nothing else, probes + limits + non-root on every pod, HPA on stateless services, `core` pinned to 1 replica, WebSocket and upload limits on the ingress, camera/microphone allowed by the gateway;
* no credentials committed; docs exist.
Contract tests (`tests/contract/`) guarantee every compute function is callable over HTTP with the shared token and returns exactly what it would return in-process.

Decisions and trade-offs are recorded in `docs/adr/`.


```
                          Internet / jury laptop
                                   │  http(s)
                         ┌─────────▼──────────┐
                         │  Ingress (nginx)   │   Kubernetes only
                         └─────────┬──────────┘
                         ┌─────────▼──────────┐
                         │  web  (nginx)      │   React + TypeScript app  +  API gateway
                         │  ×2, autoscaled    │   /api/*  → core        everything else → index.html
                         └─────────┬──────────┘
                                   │  HTTP (cookie session)
                         ┌─────────▼──────────┐          ┌──────────────────────┐
                         │  core  (FastAPI)   │ ───────► │ OpenRouter (optional)│  LLM answers
                         │  ×1  + volume      │          └──────────────────────┘
                         │  auth · jobs · chat│
                         │  CVs · admin · data│
                         └─────────┬──────────┘
                                   │  HTTP + X-Internal-Token  (ClusterIP, NetworkPolicy-protected)
                         ┌─────────▼──────────┐
                         │  engine (FastAPI)  │   stateless · CPU-bound · ×2…×8 (HPA)
                         │  CV reading, A*,   │   CV analysis · learning paths · study plans (GA)
                         │  GA, routing,      │   neural job-fit · CV ranking · routing · triage · queues
                         │  triage, queues    │
                         └────────────────────┘
```

## Services (runtime view)
| Service | Image | Role | State | Scaling |
|---|---|---|---|---|
| `web` | `career-navigator/web` (nginx) | Serves the React/TypeScript SPA, is the **API gateway**, adds security headers, caches assets | none | horizontal (HPA 2→6) |
| `core` | `career-navigator/backend` | Authentication/sessions, users, jobs, applications, chat, CV builder & exports, community, admin, public profiles, AI assistant. **Single entry point that authenticates every request.** | JSON store on a volume | 1 replica (see “Evolving”) |
| `engine` | `career-navigator/backend` (`backend.engine_app`) | Heavy, stateless compute: CV analysis & ranking, learning paths, genetic-algorithm planners, neural job-fit, travel routing, health triage, queue scheduling | none | horizontal (HPA 2→8 on CPU) |

One backend image is built; Docker/Kubernetes start it with a different command per role.

## Real-time layer (chat, presence, calls)
* One **WebSocket per browser tab** (`/api/ws`, authenticated by the session cookie) carries presence, typing, live messages, read receipts and **WebRTC call signalling**. The gateway forwards the `Upgrade` header and keeps the connection open (nginx `proxy_read_timeout 3600s`; Ingress annotation for Kubernetes).
* **Audio/video never pass through the servers**: browsers connect peer-to-peer (WebRTC, DTLS-SRTP encrypted). The server only relays the offer/answer/ICE messages. For users behind strict firewalls an optional **TURN relay** (coturn, `docker compose --profile turn`) is used; `/api/rtc/config` hands out short-lived HMAC credentials.
* Messages, call history and media metadata are stored by `core`; files (photos, videos, voice notes, documents) live on the data volume and are only served to the two people in the conversation.
* Connections are held in memory, so `core` stays at **one replica**. To scale out, add Redis pub/sub in `realtime.Hub.send`.
* If the socket drops, the chat falls back to polling and reconnects automatically with back-off.

## How a request flows
1. Browser → `web` (nginx). Static files are served directly; `/api/*` is proxied to `core`.
2. `core` validates the session cookie and the role, resolves profile defaults (e.g. the candidate's skills), then calls **`engine`** through `compute.call("travel_journey", payload)`.
3. `engine` only accepts calls carrying the shared **`X-Internal-Token`**; it has no database, no sessions and no user data other than what is in the payload.
4. If the engine is slow or down, `compute.call` **falls back to running the same function inside `core`** (circuit-breaker behaviour). Users see slightly slower answers instead of errors. The admin dashboard shows the engine status and counters.

## Why this split
* The engine is CPU heavy and spiky (CV ranking with OCR, genetic algorithms) → scale it independently, cap its resources, restart it without touching user data.
* `core` holds all personal data and secrets, so it is the only service exposed to the gateway; the engine is unreachable from outside (NetworkPolicy `engine-from-core`).
* The same code runs in three modes — plain `python run.py`, Docker Compose, Kubernetes — so the project is easy to demo anywhere.

## Security measures
* Session cookies are `HttpOnly`, `SameSite=Lax`, `Secure` behind HTTPS; scrypt password hashes; rate limits on sign-in/verification.
* Internal token between services; NetworkPolicies deny everything except `ingress → web → core → engine`.
* Containers run as non-root, read-only root filesystem, all Linux capabilities dropped, seccomp default.
* API keys are stored in Kubernetes Secrets / the server database, never in the image or the front-end; the key is masked in the UI.

## Observability
* `GET /api/health` (core) and `/health`, `/ready`, `/metrics` (engine, Prometheus text format).
* Kubernetes liveness/readiness probes on every pod; Admin → Dashboard → *System status*.

## Evolving beyond the prototype (honest limits)
* **Data store:** a JSON file on one volume keeps the demo simple, so `core` must stay at 1 replica. For high availability, replace `backend/store.py` with PostgreSQL (users, jobs, messages) and add Redis for sessions/rate limits; then `core` can scale horizontally.
* **Chat** uses 3-second polling; WebSockets/Server-Sent Events + Redis pub/sub would give real-time delivery.
* **Observability:** add Prometheus + Grafana scraping `/metrics`, and structured JSON logs.
