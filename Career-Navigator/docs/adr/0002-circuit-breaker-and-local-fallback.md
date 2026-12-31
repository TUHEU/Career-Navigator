# ADR 0002 — Circuit breaker with in-process fallback for the engine
**Status:** accepted

**Context.** In hybrid mode every AI feature depends on a network call. A dead service must not make the app unusable or slow (each timed-out call would otherwise wait for the connect timeout).

**Decision.** `compute.call()` tries the engine, counts consecutive failures, opens a circuit after 3 failures for 15 s, runs the identical function in-process while open, and probes again when half-open. Client errors (400/404/422) are passed through and do not count as failures. Connect timeout is 2 s.

**Consequences.** (+) availability over latency during incidents; (+) observable through `/api/health` and the admin dashboard; (−) `core` must ship the engine code and models (larger image); (−) a fallback burst can raise `core` CPU — protected by pod limits.
