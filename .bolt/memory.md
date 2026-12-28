# Project memory

## Product intent & audience

- **AI Job Search app** — helps job seekers manage and automate their job hunt.
- Core user flow: sign up → onboarding to build a candidate profile → dashboard with jobs, applications, documents, job sources, and auto-apply settings.
- Audience: individual job seekers managing applications and wanting automated applying.

## Brand personality & voice

- Inferred: practical, productivity-oriented tool; onboarding-guided experience (create account → build profile → dashboard).

## Visual design & UX direction

- React SPA frontend living in a `frontend/` subfolder (not project root); project root required a start file so the preview auto-launches the app.
- Auth-gated app: sign-in/registration screen shown first; onboarding wizard follows for profile creation.
- Dashboard sections: jobs, applications, documents, job sources, auto-apply settings.

## Decisions, constraints & rationale

- **Stack:** Python backend API + React frontend; PostgreSQL database; Redis for background jobs.
- **Preview startup fix (recurring issue):** the preview runner's shell can't resolve `vite` through npm's script layer, causing "No preview available". Fix: start commands invoke the tool by its direct file path instead of via npm scripts. If the error reappears, check the start script first.
- Services are run fully detached (setsid) so they survive the Bash session ending — but they do stop between sessions and may need restarting (backend and database were down at least once).
- Frontend talks to the backend via the dev-server proxy targeting backend port 8000 — no extra config needed.
- All 9 database migrations applied successfully; health check and test user registration verified working.
- Backend installed locally along with PostgreSQL and Redis.
- **Authentication:** registration/sign-in flows work against the local database; credentials belong in secure storage only (never in memory or code).
- Known limitations:
  - AI-dependent features (resume parsing, document generation, job ranking) are non-functional — no AI provider key configured.
  - Background job processing requires a worker service that is not started.

## Open questions & assumptions

- Which AI provider should be used, and how/where its API key will be supplied.
- Whether the worker service should be started for background job processing.
- Whether external job sources need configuration before "job sources" and auto-apply features are usable.
- Production deployment strategy (currently local detached services).