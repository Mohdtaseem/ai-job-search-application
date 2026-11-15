"""FastAPI application entry point."""
import logging
import re
import sys
import subprocess
import traceback
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from jose import JWTError

# Add project root to Python path for tools module
ROOT_DIR = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT_DIR))

from app.api import api_router
from app.core.config import get_settings
from app.core.database import init_db, close_db


class SensitiveDataFilter(logging.Filter):
    """Filter to redact sensitive data from log messages."""

    # Patterns to redact: API keys in URLs, authorization headers, etc.
    SENSITIVE_PATTERNS = [
        # SerpAPI key in query params: api_key=xxx
        (re.compile(r"(api_key=)[^&\s]+"), r"\1***REDACTED***"),
        # Generic key=value patterns for common sensitive params
        (re.compile(r"(key|token|secret|password|auth)=[^&\s]+"), r"\1=***REDACTED***"),
        # Authorization headers
        (re.compile(r'(Authorization:\s*)Bearer\s+\S+'), r"\1Bearer ***REDACTED***"),
        # URLs with query parameters containing sensitive data
        (re.compile(r'(https?://[^\s?]+)\?[^"\s]*api_key=[^"\s&]+'), r"\1?api_key=***REDACTED***"),
    ]

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            msg = record.msg
            for pattern, replacement in self.SENSITIVE_PATTERNS:
                msg = pattern.sub(replacement, msg)
            record.msg = msg

        if record.args:
            new_args = []
            for arg in record.args:
                if isinstance(arg, str):
                    for pattern, replacement in self.SENSITIVE_PATTERNS:
                        arg = pattern.sub(replacement, arg)
                new_args.append(arg)
            record.args = tuple(new_args)

        return True


# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)

# Apply sensitive data filter to root logger and httpx logger
sensitive_filter = SensitiveDataFilter()
logging.getLogger().addFilter(sensitive_filter)
logging.getLogger("httpx").addFilter(sensitive_filter)
logging.getLogger("httpcore").addFilter(sensitive_filter)

# Reduce httpx/httpcore log level to WARNING to avoid logging request/response details
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

logger = logging.getLogger("ai-job-search")

settings = get_settings()


def run_migrations() -> None:
    """Run Alembic database migrations."""
    from sqlalchemy import text, create_engine, inspect
    from app.core.config import get_settings

    settings = get_settings()

    # Use synchronous engine to check alembic version (avoids event loop issues)
    sync_engine = create_engine(settings.DATABASE_URL.replace("postgresql+psycopg", "postgresql+psycopg2"))

    try:
        # First check if alembic_version table exists and has a version
        with sync_engine.connect() as conn:
            try:
                result = conn.execute(text("SELECT version_num FROM alembic_version"))
                row = result.fetchone()
                current_version = row[0] if row else None
            except Exception:
                current_version = None

        if current_version:
            print(f"Database at migration version {current_version}, checking for pending migrations...")
        else:
            print("No alembic_version found, checking if tables exist...")

        # No alembic_version - check if tables already exist (created by init_db in previous run)
        inspector = inspect(sync_engine)
        existing_tables = inspector.get_table_names()

        # Check for core tables that would indicate a previously initialized database
        core_tables = {"users", "jobs", "applications", "profiles", "resumes"}
        has_core_tables = bool(core_tables & set(existing_tables))

        if has_core_tables and not current_version:
            # Legacy create_all databases represent the pre-009 schema. Stamp at
            # 008 so the additive auth-session migration still runs below.
            print("Core tables exist but no alembic_version, stamping at revision 008")
            stamp_result = subprocess.run(
                ["alembic", "-c", "/app/alembic.ini", "stamp", "008"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if stamp_result.returncode == 0:
                print("Database stamped at revision 008")
            else:
                raise RuntimeError("Unable to initialize the database migration version")

        # Always run alembic upgrade head to apply any pending migrations
        # This handles both fresh databases and existing databases with new migrations
        print("Running alembic upgrade head to apply any pending migrations...")
        result = subprocess.run(
            ["alembic", "-c", "/app/alembic.ini", "upgrade", "head"],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode != 0:
            raise RuntimeError("Alembic upgrade failed")
        else:
            print("Database migrations completed successfully")
    except subprocess.TimeoutExpired:
        print("Alembic migration timed out")
        if settings.ENVIRONMENT == "production":
            raise RuntimeError("Database migration timed out; application startup aborted") from None
    except FileNotFoundError:
        print("Alembic not found, skipping migrations (using init_db fallback)")
        if settings.ENVIRONMENT == "production":
            raise RuntimeError("Alembic is required in production; application startup aborted") from None
    except Exception:
        if settings.ENVIRONMENT == "production":
            raise RuntimeError("Database migration failed; application startup aborted") from None
        print("Database migration failed; continuing in non-production")
    finally:
        sync_engine.dispose()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    run_migrations()
    await init_db()
    yield
    # Shutdown
    await close_db()


app = FastAPI(
    title="AI Job Search API",
    description="Backend API for AI-powered job search and application assistant",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(api_router, prefix="/api/v1")


# Global exception handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions with structured logging."""
    logger.warning(
        "HTTP exception: %s %s - %s",
        request.method,
        request.url.path,
        exc.detail,
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )


@app.exception_handler(JWTError)
async def jwt_exception_handler(request: Request, exc: JWTError):
    """Handle JWT errors."""
    logger.warning(
        "JWT error: %s %s - %s",
        request.method,
        request.url.path,
        str(exc),
    )
    return JSONResponse(
        status_code=401,
        content={"detail": "Invalid authentication token"},
    )


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError):
    """Handle database errors."""
    logger.error(
        "Database error: %s %s - %s",
        request.method,
        request.url.path,
        str(exc),
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Handle all unhandled exceptions - never expose stack traces."""
    logger.error(
        "Unhandled exception: %s %s - %s",
        request.method,
        request.url.path,
        exc,
        exc_info=True,
    )
    # Never expose internal details in production
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "ai-job-search-api"}


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": "AI Job Search API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health",
    }
