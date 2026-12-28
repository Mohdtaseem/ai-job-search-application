# Project memory

## Product intent & audience

- **AI Job search app** — helps job seekers manage and automate their job hunt.
- Core flow: sign up → onboarding wizard builds a candidate profile → dashboard with jobs, applications, documents, job sources, and auto-apply settings.
- Audience: individual job seekers managing applications and wanting automated applying.

## Brand personality & voice

- Practical, productivity-oriented tool; onboarding-guided experience.

## Visual design & UX direction

- React SPA in `frontend/` subfolder; root contains start commands so the preview auto-launches the app.
- Auth-gated app: sign-in/registration screen first, then onboarding wizard, then dashboard.
- Dashboard sections: jobs, applications, documents, job sources, auto-apply settings.

## Decisions, constraints & rationale

- **Stack:** Python backend API (port 8000) + React/Vite frontend; PostgreSQL; Redis for background jobs. Readme.md documents start commands and was the reference for fixing startup.
- **Preview startup (recurring root cause):** the preview environment installs only the *root* package, so nested `frontend/` dependencies are missing in fresh sessions. Root start command now installs frontend dependencies before launching.
- Start commands invoke `vite`/`tsc` and the backend API through **Node directly** (`node <path>`) instead of npm scripts or `node_modules/.bin` — npm script resolution and executable permissions are both unreliable across sessions.
- Backend API launcher file can lose executable permission between sessions; don't rely on it.
- Services run fully detached (setsid) to survive the Bash session, but they do stop between sessions and may need restarting (backend/database down at least once).
- Frontend reaches backend via dev-server proxy to port 8000 — no extra config.
- All 9 DB migrations applied; health check and test registration verified working. API health re-verified in the latest session.
- **Authentication:** registration/sign-in work against the local database; credentials belong in secure storage only (never in memory or code).
- Known limitations:
  - AI features (resume parsing, document generation, job ranking) non-functional — no AI provider key.
  - Background job processing requires a worker service that isn't started.

## Open questions & assumptions

- Which AI provider to use and how its key will be supplied.
- Whether the worker service should be started for background jobs.
- Whether external job sources need configuration before "job sources"/auto-apply work.
- Production deployment strategy (currently local detached services).