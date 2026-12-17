# Career Navigator

Career Navigator is one React and FastAPI web app. FastAPI serves the built frontend, API, and bundled career, trip, health guidance and service queue AI features. The prototype stores accounts and app records in `database/store.json`; trip itineraries use `database/trips.json`.

## Run locally

1. From `frontend`, run `npm install` and `npm run build`.
2. From this project folder, run `python -m pip install -r requirements.txt`.
3. Start the app with `python run.py` and open http://127.0.0.1:8000. Interactive API docs are at http://127.0.0.1:8000/docs.

For frontend development with Vite, run `npm run dev` in `frontend`; the backend must also be running.

## Demo accounts

Use **Explore with a demo account** on the sign-in page to enter as a job seeker, recruiter, mentor, or administrator. The shared demo password is `CareerDemo!2026`. Demo accounts are created only when `APP_ENV` is not `production`.

## Features in the unified app

- Sign up, email verification, login/logout, password reset/change, account status management, role based views, and secure session cookies.
- Personal profile, photo, managed company fields, language and notification preferences.
- A profile based resume builder with six layout styles and browser PDF printing, a portfolio project list, and skill matched course catalogue links.
- Search, save and publish jobs, submit/withdraw applications, recruiter application statuses, candidate matching and CV ranking with explanations, PDF/CSV exports, and consent gated placement tracking.
- CV text/file analysis, A* skill paths, genetic study plans, mock interview prompts, AI assistant with offline career and service tools.
- Mentor discovery and requests, accepted request conversations, in-app notifications, product feedback, community posts, comments and admin moderation.
- Cameroon travel routes and itinerary storage, symptom guidance and facility navigation, service queue recommendations, and model status views.

## Email and AI configuration

Copy `.env.example` to `.env`. Fill `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM` to send verification and password reset emails. Port 587 uses STARTTLS by default; port 465 uses SSL. Without SMTP, development mode shows a one time code/token in the interface. Production mode requires configured email delivery.

The assistant runs with its offline model when no LLM key is supplied. Optional provider keys can be set in `.env`.

## Prototype notes

Seed jobs, candidates, placements, mentor profiles and posts are sample data. Course recommendations link to external catalogs. The AI services use local bundled models and synthetic evaluation data; an external LLM is optional. CV readers support text formats and available PDF/DOCX readers; scanned OCR depends on optional system tools. Mentor messages are persisted and refresh periodically; video calls and WebSocket chat are not configured. Notification delivery is in-app; SMS and push delivery are not connected. Passwords are hashed and session tokens are stored as hashes, but JSON files are for local prototyping, not multi-instance production deployment. Do not put real applicant or health records in the demo instance.
