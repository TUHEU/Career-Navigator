# Testing guide

The project ships with **four layers of automated tests** (about 400 tests) plus an optional browser end-to-end test.

| Layer | Folder | Tool | What it proves |
|---|---|---|---|
| Unit | `tests/unit/` | pytest | Pure logic in isolation: skill matching, CV writing/ATS, 10 CV templates (PDF/Word), password & code security, LLM client error handling, the assistant, chat permissions, the **circuit breaker** of the engine seam, the quiz bank |
| API | `tests/api/` | pytest + FastAPI TestClient | Every REST feature per role: auth/guest, profiles, jobs & applications, recruiter tools, mentorship, chat (media, edit/delete/react), community, admin, CV builder, career studio, Cameroon services, innovations, dashboards |
| Real-time | `tests/realtime/` | pytest + WebSocket client | Presence, live delivery, typing, read receipts, pushes for edits/reactions/media, **call signalling** (accept, decline, cancel, busy, timeout → missed, offline, permission checks, third-party injection) |
| Contract | `tests/contract/` | pytest | The **engine microservice** contract: shared token, every compute function over HTTP, identical results to in-process, clean 400s, Prometheus metrics |
| Architecture | `tests/architecture/` | pytest (AST + YAML) | The **hybrid-architecture rules**: stateless engine, dependency boundaries, compose/Kubernetes invariants (private engine, probes, limits, non-root, HPA, NetworkPolicy), gateway WebSocket/camera headers, no committed secrets, docs present |
| Frontend | `frontend/src/**/*.test.ts(x)` | Vitest + Testing Library | API client, i18n, navigation rules per role, UI components, all 6 CV layouts, sign-in/sign-up/verify/reset flows, the real-time provider (reconnect, presence, incoming call), call screen, messages page |
| Browser E2E | `tests/e2e/` | Puppeteer + real Chromium | Two real browsers: live chat, voice note and a **real WebRTC video call** (28 checks); works directly or through nginx |

## Run everything
```bash
pip install -r requirements-dev.txt
python -m pytest                                  # all backend tests (≈ 20 s)
python -m pytest -m unit                          # or: api | realtime | contract | architecture
python -m pytest --cov=backend --cov-report=term  # with coverage
cd frontend && npm install
npm test                                          # Vitest
npm run test:coverage
npm run build                                     # TypeScript type-check (app and tests) + production build
# optional browser test (app must be running):  cd tests/e2e && npm install && BASE=http://127.0.0.1:8000 npm test
```
`make test` runs the backend and frontend suites. Continuous integration (`.github/workflows/ci.yml`) runs the same commands on every push.

## How the tests are isolated
* `tests/conftest.py` points the app to a temporary database/uploads folder **before** it is imported and resets the data, rate limits, call state and circuit breaker around every test, so tests can run in any order.
* Fixtures `seeker`, `recruiter`, `mentor`, `admin`, `guest` give a signed-in client; `new_user()` registers and verifies a brand-new account; `live` provides one event loop for several WebSockets.
* Every test has a 60 s timeout, so a missed event fails instead of hanging the pipeline.

## Adding a feature? Add its tests
1. New endpoint → a test in `tests/api/` for the success path, validation errors and role permissions.
2. New compute function → add it to `compute.LOCAL` **and** to `PAYLOADS` in `tests/contract/test_engine_service.py` (a test fails until you do).
3. New router/module → the architecture tests already check its boundaries; add compose/k8s checks if you add a service.
4. New screen → a Vitest test for its key behaviour.

## Known gaps (honest list)
* Docker images, Docker Compose and Kubernetes manifests are validated statically (YAML + rules) but are not started by the test suite; the nginx gateway config was exercised manually with a real nginx.
* WebRTC is tested end-to-end with fake camera/microphone on one machine; behaviour across real mobile networks (TURN relay) is not covered.
* No load/performance tests.
