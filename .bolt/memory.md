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

- **Stack:** Python backend API (port 8000) + React/Vite frontend; PostgreSQL; Redis for background jobs. Readme.md documents start commands.
- **Startup launchers must be Node-based:** the shell script `start_dev.sh` failed with "unsupported shell syntax" — the Bolt command runner rejects certain shell constructs. It was replaced with a Node launcher that starts backend services, waits for the backend, installs frontend packages, and launches the frontend.
- Launch via **Node directly** (`node <path>`) instead of npm scripts or `node_modules/.bin` — npm script resolution and executable permissions are unreliable across sessions; backend API launcher file can lose executable permission.
- Preview environment installs only the *root* package, so nested `frontend/` dependencies must be installed by the start command in fresh sessions.
- Services run fully detached (setsid) but stop between sessions and may need restarting.
- Frontend reaches backend via dev-server proxy to port 8000 — no extra config.
- All 9 DB migrations applied; health check, test registration, launcher syntax, type check, and production build verified working.
- **Authentication:** registration/sign-in work against the local database; credentials belong in secure storage only (never in memory or code).
- Known limitations:
  - AI features (resume parsing, document generation, job ranking) non-functional — no AI provider key.
  - Background job processing requires a worker service that isn't started.

## Open questions & assumptions

- Which AI provider to use and how its key will be supplied.
- Whether the worker service should be started for background jobs.
- Whether external job sources need configuration before "job sources"/auto-apply work.
- Production deployment strategy (currently local detached services).