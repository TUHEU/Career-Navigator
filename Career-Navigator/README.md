# Career Navigator

One platform for **job seekers, recruiters, mentors and administrators** — with a career AI, an AI CV builder, real-time chat and a design that matches the mobile sign-in screen (deep navy, cyan → violet, glass cards).

Stack: **React 18 + TypeScript + Vite** (frontend) · **FastAPI** (backend, in-process AI engine) · JSON store (no database to install).

## Run it (2 minutes)

```bash
pip install -r requirements.txt
python run.py                 # open http://127.0.0.1:8000
```
The built frontend is already in `frontend/dist`. To change the UI:
```bash
cd frontend && npm install && npm run dev      # http://127.0.0.1:5173 (proxies /api to :8000)
npm run typecheck                              # TypeScript check (tsc --noEmit)
npm run build                                  # type-check + refresh frontend/dist
```
Import accounts from an older store.json: `python tools/import_old_store.py path/to/store.json` (your previous administrator account is already imported).
Tests (≈400): `pip install -r requirements-dev.txt && python -m pytest` · frontend `cd frontend && npm test` · browser E2E `tests/e2e/README.md` · guide: `docs/TESTING.md`

## Hybrid architecture
A **modular-monolith core** (accounts, jobs, chat, CVs) + a **stateless AI-engine microservice** + an **event-driven real-time layer** (WebSocket chat & WebRTC calls) + a **React/TypeScript PWA** behind an nginx gateway. The same code runs `standalone` (one process) or `hybrid` (separate engine, with a circuit breaker and automatic in-process fallback). The rules are enforced by tests: see `docs/ARCHITECTURE.md` and the decision records in `docs/adr/`.

## Docker & Kubernetes (microservices)
```
browser → web (nginx gateway + React/TypeScript) → core (FastAPI: accounts, data, chat, CVs) → engine (FastAPI: stateless AI & optimisation, autoscaled)
```
* **Docker Compose** hybrid (engine as a separate service):  `cp .env.docker.example .env && docker compose up --build` → open **http://localhost:8080**  ·  single-container variant: `docker compose -f docker-compose.standalone.yml up --build`
* **Kubernetes**: manifests in `k8s/` (Deployments, Services, HPA autoscaling, PodDisruptionBudget, Ingress, NetworkPolicies, Secrets template). Step-by-step with kind/minikube: `k8s/README.md`.
* Architecture, security and honest limits: `docs/ARCHITECTURE.md`. CI pipeline: `.github/workflows/ci.yml`.
* If the engine service is down, the core API transparently falls back to computing in-process (see Admin → Dashboard → System status).
* Live check of the split deployment: `python tools/smoke_microservices.py http://127.0.0.1:8000 http://127.0.0.1:8001`

## Accounts
Sign-in screen buttons: **Job seeker / Recruiter / Mentor / Admin** demo accounts (development only). Password for every seeded account: `CareerDemo!2026`
(`amina.demo@…`, `recruiter.demo@…`, `mentor.demo@…`, `admin.demo@career.navigator`). Seed people/companies are fictional.
Real sign-up: choose a role → email → 6-digit code (shown on screen in development when SMTP isn't set) → verified.
**Continue as Guest** = browse jobs/mentors/courses, try the CV analyser and 8 AI messages; no applying/saving/chat.

## What each role gets
| Role | Features |
|---|---|
| Job seeker | Dashboard with profile strength & next steps · job search with match % · apply with AI cover letter · application tracker · saved jobs · **Career Studio** (CV upload/analysis, A* learning path, GA study plan, neural job-fit, interview coach) · **CV Builder** (AI generate/tailor per job, EN/FR, 6 templates, ATS check, PDF/Word/TXT) · portfolio · courses · mentors & requests · chat · community · AI assistant |
| Recruiter | Dashboard & pipeline · post/edit/close jobs · applicants with match score & status workflow · candidate profiles · talent search · **explainable CV ranking** (upload PDFs/Word/scans + applicants, PDF/CSV report) · chat |
| Mentor | Public mentor profile · accept/decline requests · mentees · chat · community posts |
| Administrator | Stats · users (role/suspend) · moderation (reported posts, jobs, feedback) · announcements · audit log |
**Cameroon services** (extra modules, visible to every role; guests can use Travel, Health and Queues):
* **Maps** — real interactive maps (MapLibre GL): OpenStreetMap streets, **3D** buildings (OpenFreeMap), **Satellite** (Esri), **Globe** view and **Relief** terrain; routes, numbered stops, an Explore-Cameroon globe and a Jobs map. Free tile servers, no API key (internet required; keep the attribution). Falls back to a simple sketch if WebGL is unavailable.
* **Travel planner** — journeys between 49 cities and Yaoundé districts with traffic-aware times (A* routing), multi-stop order optimiser (genetic algorithm), best departure hour, nearest hospital/pharmacy/bank, place recommendations by interest.
* **My trips** — save itineraries by day, optimise the order, share by code (members only).
* **Health guidance** — educational symptom triage (self-care / clinic / emergency) with warning signs and nearest facility. Not medical advice.
* **Service queues** — counter recommendation (walk + wait) and GA ticket scheduling vs first-come-first-served, particle-swarm tuning.
* **Placements** (recruiter/admin) — record placements with consent, compare pay with the minimum wage, export CSV.
All of this uses sample data and synthetic models.

Everyone: notifications, profile + photo, language (EN/FR), dark/light theme, password change, account deactivation, feedback.

## Live chat & calls
* **Real-time messaging** over WebSocket: instant delivery, typing indicator, online status, read receipts (✓✓), replies, emoji reactions, edit (5 min) and delete, call history bubbles.
* **Rich messages**: photos, videos, **voice notes** (record in the browser), PDF/Word documents (e.g. share a CV), **location**. Files are private to the two participants.
* **Voice & video calls** (WebRTC) between people allowed to chat (mentor ↔ mentee, recruiter ↔ candidate): ringing screen with ringtone, accept/decline, mute, camera on/off, **screen sharing** (great for CV reviews), timer, missed-call notifications, automatic call log. Works on phone and PC.
* Calls across strict networks: run a TURN relay (`docker compose --profile turn up`, set `TURN_URLS` + `TURN_SECRET`). Browsers need **HTTPS** (or localhost) to open the microphone and camera.
* Group calls are not included (1-to-1 only).

## Innovations (end-of-year project highlights)
* **10 CV templates** you can preview as thumbnails, then recolour (8 swatches + custom), change font and add your photo; identical layouts on screen, in **PDF** and in **Word**. ATS score + tailor-to-job + EN/FR.
* **Verified skills:** 5-question quizzes (Python, SQL, JavaScript, React, Git, Docker, HTML & CSS, Linux). Pass 4/5 → a ✔ badge recruiters see, plus a small transparent match boost. Answers never leave the server.
* **Career score & badges:** a 0–100 readiness score (Explorer → Navigator → Pathfinder → Captain), 8 badges and the next best actions on the dashboard.
* **Public CV link + QR code** (WhatsApp-ready): a no-login page and PDF of your CV; contact details hidden by default; you can switch it off at any time.
* **Smart mentor matching** with an explanation of every match, **voice interview practice** (speak your answer, hear the question), **AI job-post writer** for recruiters.
* **Installable app (PWA)** on phone and PC, offline shell, real **maps** (OSM / 3D / satellite / globe / relief).

## AI
* **Built-in engine (always on, offline):** skill graph, A* learning paths, genetic-algorithm study plan, neural job-fit, CV reader/ranker, rule-based assistant and CV writer.
* **Easiest way to connect your key:** sign in as an administrator → **AI settings** → paste the OpenRouter key (`sk-or-v1-…`) → Save → **Test connection**. It is stored only in your local `database/store.json` (never in the code, never shown again).
* **Optional LLM via `.env`:** set `OPENROUTER_API_KEY` or `ANTHROPIC_API_KEY` in `.env` and the assistant, CV summary/bullets, cover letters and interview feedback are upgraded automatically (falls back to the engine if the call fails).

## Layout
```
backend/  main.py, config.py, store.py, security.py, seed.py, utils.py
          routers/ auth profile jobs recruiter mentors chat community resumes career ai dashboard admin services
          ai/ assistant.py cvgen.py exports.py llm.py     engine/ (career AI models)
frontend/ src/pages/*.tsx  src/components/ui.tsx  src/types.ts (shared types)  src/styles.css (design system)
database/ models/ (trained AI models) · store.json is created on first run
tests/    unit/ api/ realtime/ contract/ architecture/ e2e/ (pytest, Vitest in frontend/)
```
## Security reminder
Never share an API key in chat or Git. If a key was ever posted publicly, revoke it on openrouter.ai/keys and create a new one.

## Notes / limits
* The splash screen is a CSS animation (no video), sharp on every screen; tap to skip.
* For heavy map traffic use your own tile provider (OSM's public tiles are for light use): edit `STYLES` in `frontend/src/components/MapView.tsx`.
* JSON store + single process: perfect for demos and small deployments; swap `store.py` for a SQL database before heavy use.
* Chat uses 3-second polling (works everywhere, no websocket setup).
* Production: `APP_ENV=production`, set SMTP, `COOKIE_SECURE=true`, an `ADMIN_EMAIL/ADMIN_PASSWORD`, and serve behind HTTPS.
