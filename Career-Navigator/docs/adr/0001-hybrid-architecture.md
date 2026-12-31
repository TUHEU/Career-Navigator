# ADR 0001 — Hybrid architecture (modular monolith core + stateless engine microservice)
**Status:** accepted

**Context.** The platform mixes transactional features (accounts, jobs, applications, chat) with CPU-heavy AI work (CV analysis/ranking, genetic algorithms, routing, triage). A pure monolith cannot scale or isolate the heavy part; a full microservice split of the transactional part would add distributed transactions and operational weight with no benefit for a team of this size.

**Decision.** Keep the transactional features in one modular monolith (`core`) and extract only the stateless compute as a microservice (`engine`), reachable through a single seam (`backend/compute.py`). The same code runs standalone (engine embedded) or hybrid (engine remote).

**Consequences.** (+) independent scaling and failure isolation of the expensive part; (+) one database, simple consistency for user data; (+) trivial local development; (−) two deployables to operate in hybrid mode; (−) `core` stays single-replica until the data store is externalised (see ADR 0004).
