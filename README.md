# AI Job Search SaaS

A full-stack AI-powered job search and application assistant platform.

## Architecture

- **Backend**: FastAPI + SQLAlchemy 2.0 (async) + PostgreSQL + Redis
- **Frontend**: React 18 + TypeScript + Vite + Tailwind CSS
- **AI**: Provider-agnostic (OpenRouter + Gemini) with fallback, structured output via Pydantic v2
- **Auth**: JWT access/refresh tokens with bcrypt password hashing
- **Deployment**: Docker Compose

## Features

- User authentication (register/login/refresh)
- Candidate profile management (structured JSON data)
- Resume upload and processing
- Job scraping from URLs
- AI-powered job analysis and ranking against profile
- Application tracking with status workflow
- AI document generation (CV, cover letter, interview prep)
- LaTeX compilation with PDF verification

## Quick Start

### Prerequisites

- Docker & Docker Compose
- OpenRouter API key (or Gemini API key)

### Development

```bash
# Clone and configure
cp .env.example .env
# Edit .env with your API keys

# Start all services
docker-compose up -d

# Backend: http://localhost:8000/docs
# Frontend: http://localhost:5173 (via Vite) or http://localhost (via nginx)
```

### Local Development (without Docker)

**Backend:**
```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example .env
# Edit .env
uvicorn app.main:app --reload
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

## Project Structure

```
ai-job-search/
├── backend/
│   ├── app/
│   │   ├── api/           # FastAPI routes
│   │   ├── core/          # Config, DB, security
│   │   ├── models/        # SQLAlchemy models
│   │   ├── schemas/       # Pydantic schemas
│   │   ├── services/      # Business logic
│   │   └── main.py        # FastAPI app
│   ├── alembic/           # Database migrations
│   ├── requirements.txt
│   ├── Dockerfile
│   └── docker-compose.yml
├── frontend/
│   ├── src/
│   │   ├── components/    # React components
│   │   ├── pages/         # Page components
│   │   ├── stores/        # Zustand stores
│   │   ├── lib/           # API client
│   │   └── types/         # TypeScript types
│   ├── package.json
│   ├── Dockerfile
│   └── nginx.conf
├── tools/                 # Existing AI infrastructure
└── docker-compose.yml     # Root compose file
```

## API Endpoints

### Authentication
- `POST /api/v1/auth/register` - Register new user
- `POST /api/v1/auth/login` - Login
- `POST /api/v1/auth/refresh` - Refresh access token
- `GET /api/v1/auth/me` - Get current user

### Profiles
- `POST /api/v1/profiles` - Create profile
- `GET /api/v1/profiles` - Get profile
- `PATCH /api/v1/profiles` - Update profile
- `DELETE /api/v1/profiles` - Delete profile
- `POST /api/v1/profiles/resumes` - Upload resume
- `GET /api/v1/profiles/resumes` - List resumes

### Jobs
- `POST /api/v1/jobs/saved` - Save job
- `GET /api/v1/jobs/saved` - List saved jobs (with AI scores)
- `POST /api/v1/jobs/saved/{id}/rank` - Rank saved job
- `POST /api/v1/jobs/saved/rank-all` - Rank all unranked jobs
- `POST /api/v1/jobs/scrape` - Scrape job from URL
- `POST /api/v1/jobs/applications` - Create application
- `GET /api/v1/jobs/applications` - List applications
- `PATCH /api/v1/jobs/applications/{id}` - Update application
- `POST /api/v1/jobs/applications/{id}/submit` - Submit application

### Documents
- `POST /api/v1/documents/cv/{job_id}` - Generate CV
- `POST /api/v1/documents/cover-letter/{job_id}` - Generate cover letter
- `POST /api/v1/documents/application/{application_id}` - Generate both
- `POST /api/v1/documents/interview-prep/{job_id}` - Generate interview prep

## Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `DATABASE_URL` | PostgreSQL connection string | Yes |
| `REDIS_URL` | Redis connection string | Yes |
| `OPENROUTER_API_KEY` | OpenRouter API key | Yes* |
| `GEMINI_API_KEY` | Google Gemini API key | Yes* |
| `SECRET_KEY` | JWT secret (32+ chars) | Yes |
| `APP_DOMAIN` | Application domain | Yes |
| `CORS_ORIGINS` | Allowed CORS origins | Yes |

*At least one AI provider key required.

## Database Migrations

```bash
cd backend
alembic revision --autogenerate -m "description"
alembic upgrade head
```

## Security

- All AI API keys stored server-side only
- JWT tokens with short expiry (access: 30min, refresh: 7 days)
- Bcrypt password hashing
- User data isolation via foreign keys
- CORS configured for specific origins
- Input validation via Pydantic schemas

## License

MIT
# Application submission email notifications

To receive an email when an application is confirmed as submitted, configure
`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`,
and `SMTP_USE_TLS` in the backend environment. Without a working SMTP setup,
the application is still recorded and the UI reports that the notification
could not be sent.
