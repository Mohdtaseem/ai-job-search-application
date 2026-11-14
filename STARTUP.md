# AI Job Search SaaS - Startup Guide

This guide covers local development and production deployment for the AI Job Search SaaS application.

## Architecture Overview

The application consists of 5 services:
- **PostgreSQL 16** - Primary database
- **Redis 7** - Cache and task queue (ARQ)
- **Backend** - FastAPI server (port 8000)
- **Frontend** - React + Vite + Nginx (port 80)
- **Worker** - ARQ background worker for async tasks

---

## Prerequisites

- Docker 24+ and Docker Compose v2+
- Git
- (Optional) OpenRouter API key for AI features
- (Optional) Google Gemini API key for AI fallback

---

## Quick Start (Local Development)

### 1. Clone and Configure

```bash
git clone <repository-url>
cd ai-job-search
```

### 2. Create Environment File

Copy the example and fill in your values:

```bash
cp .env.example .env
```

**Required environment variables for AI features:**
```bash
OPENROUTER_API_KEY=your_openrouter_key_here
GEMINI_API_KEY=your_gemini_key_here
SECRET_KEY=generate-with: openssl rand -hex 32
```

### 3. Start All Services

```bash
docker compose up -d --build
```

This will:
- Build backend and frontend images
- Start PostgreSQL, Redis, backend, frontend, and worker
- Run database migrations automatically

### 4. Verify Services

```bash
# Check service status
docker compose ps

# View logs
docker compose logs -f backend
docker compose logs -f worker
docker compose logs -f frontend
```

### 5. Access the Application

- **Frontend**: http://localhost
- **API Docs**: http://localhost/api/docs (FastAPI Swagger UI)
- **Health Check**: http://localhost/api/health

---

## Service Details

### Backend API (FastAPI)

- **Port**: 8000 (internal), proxied via nginx at `/api`
- **Health**: `GET /api/health`
- **Docs**: `GET /api/docs`
- **Auth**: JWT Bearer tokens

### Frontend (React + Nginx)

- **Port**: 80
- **Proxy**: `/api/*` → `backend:8000`
- **SPA Routing**: Falls back to `index.html`

### Worker (ARQ)

- **Command**: `python -m arq app.worker.WorkerSettings`
- **Tasks**: Job scraping, ranking, document generation, resume parsing
- **Queue**: Redis (port 6379)

---

## Database Migrations

Migrations run automatically on backend startup. To run manually:

```bash
# Create new migration
docker compose exec backend alembic revision --autogenerate -m "description"

# Apply migrations
docker compose exec backend alembic upgrade head

# Rollback
docker compose exec backend alembic downgrade -1
```

---

## AI Provider Configuration

The application uses a provider-agnostic AI client with fallback:

1. **Primary**: OpenRouter (supports 100+ models)
2. **Fallback**: Google Gemini

Configure in `.env`:
```bash
# Required for AI features
OPENROUTER_API_KEY=sk-or-v1-xxxxx
GEMINI_API_KEY=xxxxxxxxxxx

# Optional: Model overrides
# MODEL_OVERRIDES='{"resume_parser": "google/gemini-2.5-flash"}'
```

**Model Registry**: Edit `backend/config/models.json` to customize models per task.

---

## Development Workflow

### Backend Development

```bash
# Install deps locally (optional)
cd backend
pip install -r requirements.txt

# Run with hot reload
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend Development

```bash
cd frontend
npm install
npm run dev
# Runs on http://localhost:5173
```

### Running Tests

```bash
# Backend tests
cd backend
pytest -v

# Frontend tests
cd frontend
npm test
```

---

## Key API Endpoints

### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/register` | Register new user |
| POST | `/api/v1/auth/login` | Login (returns access + refresh tokens) |
| POST | `/api/v1/auth/refresh` | Refresh access token |
| GET | `/api/v1/auth/me` | Get current user |

### Profiles & Resumes
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/profiles` | Get current user's profile |
| POST | `/api/v1/profiles` | Create profile |
| PATCH | `/api/v1/profiles` | Update profile |
| POST | `/api/v1/profiles/resumes` | Upload resume (multipart) |
| GET | `/api/v1/profiles/resumes` | List uploaded resumes |
| POST | `/api/v1/profiles/resumes/{id}/parse` | Parse resume with AI (async) |
| POST | `/api/v1/profiles/resumes/{id}/create-profile` | Create profile from parsed resume (async) |

### Jobs
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/jobs/scrape` | Scrape job from URL (async) |
| GET | `/api/v1/jobs/saved` | List saved jobs |
| POST | `/api/v1/jobs/saved/{id}/rank` | Rank saved job (async) |
| POST | `/api/v1/jobs/saved/rank-all` | Rank all saved jobs (async) |
| POST | `/api/v1/jobs/applications` | Create application from saved job |

### Documents
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/documents/cv/{job_id}` | Generate CV (async) |
| POST | `/api/v1/documents/cover-letter/{job_id}` | Generate cover letter (async) |
| POST | `/api/v1/documents/application/{app_id}` | Generate all docs for application (async) |
| POST | `/api/v1/documents/interview-prep/{job_id}` | Generate interview prep (async) |
| GET | `/api/v1/documents` | List generated documents |

### Task Polling
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/tasks/{job_id}` | Poll background task status |

**Task Status Values**: `queued` → `started` → `finished` | `failed`

---

## Frontend Task Polling Pattern

The frontend uses async task polling for long-running operations:

```typescript
import { pollTaskStatus, enqueueAndWait } from '@/lib/api'

// Option 1: Manual polling
const response = await api.post('/documents/cv/123')
if (response.data.status === 'queued') {
  const result = await pollTaskStatus(response.data.job_id, (status) => {
    console.log('Status:', status)
  })
  if (result.status === 'finished') {
    console.log('Done:', result.result)
  }
}

// Option 2: Helper function
const result = await enqueueAndWait(
  () => api.post('/documents/cv/123'),
  (status) => console.log('Status:', status)
)
```

---

## Production Deployment

### 1. Prepare Production Environment

```bash
# Generate strong secrets
openssl rand -hex 32  # SECRET_KEY
```

### 2. Production .env

```bash
# Database (use managed PostgreSQL in production)
DATABASE_URL=postgresql+psycopg://user:pass@host:5432/db

# Redis (use managed Redis in production)
REDIS_URL=redis://host:6379/0

# AI Providers (server-side only!)
OPENROUTER_API_KEY=sk-or-v1-xxxxx
GEMINI_API_KEY=xxxxxxxxxxx

# Application
APP_DOMAIN=yourdomain.com
SECRET_KEY=your-32-char-secret
CORS_ORIGINS=https://yourdomain.com

# Security
ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_DAYS=7
```

### 3. Docker Compose Production Override

Create `docker-compose.prod.yml`:

```yaml
version: '3.8'
services:
  backend:
    environment:
      - CORS_ORIGINS=https://yourdomain.com
    deploy:
      resources:
        limits:
          cpus: '1'
          memory: 1G
      replicas: 2

  worker:
    deploy:
      resources:
        limits:
          cpus: '2'
          memory: 2G
      replicas: 2

  frontend:
    ports:
      - "80:80"
      - "443:443"  # Add SSL termination
```

### 4. Deploy

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

### 5. SSL/HTTPS (Recommended)

Use a reverse proxy (Traefik, Nginx Proxy Manager, or cloud load balancer) for SSL termination.

---

## Troubleshooting

### Database Connection Issues

```bash
# Check PostgreSQL logs
docker compose logs postgres

# Verify connection
docker compose exec backend python -c "from app.db.session import engine; print('DB OK')"
```

### Redis Connection Issues

```bash
# Check Redis logs
docker compose logs redis

# Test connection
docker compose exec backend python -c "import redis; r = redis.from_url('redis://redis:6379/0'); print(r.ping())"
```

### Worker Not Processing Tasks

```bash
# Check worker logs
docker compose logs -f worker

# Verify Redis queue
docker compose exec redis redis-cli monitor
```

### Frontend Not Loading

```bash
# Check nginx config
docker compose exec frontend cat /etc/nginx/conf.d/default.conf

# Rebuild frontend
docker compose build --no-cache frontend
docker compose up -d frontend
```

### AI Features Not Working

1. Verify API keys in `.env`
2. Check backend logs for AI client errors
3. Test API directly:
   ```bash
   curl -H "Authorization: Bearer YOUR_TOKEN" \
        -X POST http://localhost/api/v1/documents/cv/JOB_ID
   ```

---

## Data Persistence

- **PostgreSQL**: `postgres_data` volume
- **Redis**: `redis_data` volume
- **Uploads**: `./backend/uploads` bind mount

### Backup

```bash
# Database backup
docker compose exec postgres pg_dump -U jobsearch jobsearch > backup.sql

# Restore
docker compose exec -T postgres psql -U jobsearch jobsearch < backup.sql
```

---

## Environment Variables Reference

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `POSTGRES_USER` | No | `jobsearch` | Database user |
| `POSTGRES_PASSWORD` | No | `jobsearch` | Database password |
| `POSTGRES_DB` | No | `jobsearch` | Database name |
| `DATABASE_URL` | Yes | - | Full database URL |
| `REDIS_URL` | Yes | - | Redis connection URL |
| `OPENROUTER_API_KEY` | For AI | - | OpenRouter API key |
| `GEMINI_API_KEY` | For AI | - | Google Gemini API key |
| `APP_DOMAIN` | No | `localhost` | Application domain |
| `SECRET_KEY` | Yes | - | JWT signing secret (32+ chars) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | `30` | Access token TTL |
| `REFRESH_TOKEN_EXPIRE_DAYS` | No | `7` | Refresh token TTL |
| `AI_TIMEOUT_SECONDS` | No | `60` | AI request timeout |
| `AI_MAX_RETRIES` | No | `3` | AI retry attempts |
| `AI_RATE_LIMIT_RPM` | No | `60` | Requests per minute |
| `AI_RATE_LIMIT_TPM` | No | `100000` | Tokens per minute |
| `UPLOAD_DIR` | No | `/app/uploads` | File upload directory |
| `CORS_ORIGINS` | No | `localhost` | Allowed CORS origins |

---

## Support

For issues:
1. Check service logs: `docker compose logs -f <service>`
2. Verify environment variables
3. Check API docs at `/api/docs`
4. Review task status via `/api/v1/tasks/{job_id}`

---

*Generated for AI Job Search SaaS - Complete End-to-End Implementation*