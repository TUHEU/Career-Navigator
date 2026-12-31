# ADR 0004 — JSON document store for the prototype, with a clear path to PostgreSQL + Redis
**Status:** accepted (revisit before production)

**Context.** The project must run anywhere with zero setup for demos and grading.

**Decision.** Persist to one JSON file behind `backend/store.py` (atomic writes, lock). All access goes through `store.tx()` / `store.find()`, so it can be replaced without touching the routers. `core` is pinned to one replica with a `Recreate` rollout and a ReadWriteOnce volume.

**Consequences.** (+) no database to install, trivial backups; (−) whole-file rewrite per change (fine for thousands of records, not millions); (−) no horizontal scaling of `core`. **Next step:** PostgreSQL for entities, Redis for sessions/rate limits/real-time fan-out, then raise `core` replicas and add an HPA.
