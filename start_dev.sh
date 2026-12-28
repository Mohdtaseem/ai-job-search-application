#!/usr/bin/env bash
set -u

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

if command -v service >/dev/null 2>&1; then
  service postgresql start >/dev/null 2>&1 || true
  service redis-server start >/dev/null 2>&1 || true
fi

api_is_ready() {
  curl -fsS --max-time 1 http://127.0.0.1:8000/health >/dev/null 2>&1
}

if ! api_is_ready; then
  if python3 -c "import fastapi, sqlalchemy, uvicorn" >/dev/null 2>&1; then
    (cd "$ROOT_DIR/backend" && exec python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000) > /tmp/ai-job-search-backend.log 2>&1 &
    for _ in $(seq 1 30); do
      if api_is_ready; then
        break
      fi
      sleep 1
    done
  else
    printf '%s\n' "The API dependencies are not installed; the frontend will start, but registration requires the backend." >&2
  fi
fi

npm install --prefix frontend --no-audit --no-fund
cd frontend
exec node node_modules/vite/bin/vite.js --host 0.0.0.0
