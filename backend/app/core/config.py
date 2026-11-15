"""Application configuration using Pydantic Settings."""
import json
from pathlib import Path
from typing import List
from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


# Find project root .env file (works from backend/app/, backend/, or project root)
def _find_env_file() -> str:
    """Find .env file at project root."""
    # Start from this file's location (backend/app/core/config.py)
    base = Path(__file__).resolve().parents[3] / ".env"  # project root
    if base.exists():
        return str(base)
    # Fallback: try current working directory
    cwd_base = Path.cwd() / ".env"
    if cwd_base.exists():
        return str(cwd_base)
    # Fallback: try relative to backend directory
    backend_base = Path(__file__).resolve().parents[2] / ".env"
    if backend_base.exists():
        return str(backend_base)
    return ".env"  # Let pydantic handle missing file


def parse_cors_origins(value: str | List[str]) -> List[str]:
    """Parse CORS_ORIGINS from JSON array or comma-separated string."""
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return []
        # Try JSON array first
        if value.startswith('['):
            try:
                parsed = json.loads(value)
                if isinstance(parsed, list):
                    return [str(item).strip() for item in parsed]
            except json.JSONDecodeError:
                pass
        # Fall back to comma-separated
        return [item.strip() for item in value.split(',') if item.strip()]
    return []


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_find_env_file(),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Database
    DATABASE_URL: str = Field(
        default="postgresql+psycopg://jobsearch:jobsearch@localhost:5432/jobsearch",
        description="PostgreSQL async connection URL",
    )

    # Redis
    REDIS_URL: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection URL for caching and background tasks",
    )

    # AI Provider API Keys (server-side only - never exposed to clients)
    OPENROUTER_API_KEY: str = Field(default="", description="OpenRouter API key for LLM access")
    GEMINI_API_KEY: str = Field(default="", description="Google Gemini API key for LLM access")
    SERPAPI_KEY: str = Field(default="", description="SerpAPI key for job search discovery")

    # Submission notifications (optional; configure to enable email delivery)
    SMTP_HOST: str = Field(default="", description="SMTP server hostname")
    SMTP_PORT: int = Field(default=587, description="SMTP server port")
    SMTP_USERNAME: str = Field(default="", description="SMTP username")
    SMTP_PASSWORD: str = Field(default="", description="SMTP password")
    SMTP_FROM_EMAIL: str = Field(default="", description="Sender email address")
    SMTP_USE_TLS: bool = Field(default=True, description="Use STARTTLS for SMTP")

    # Application
    APP_DOMAIN: str = Field(default="localhost", description="Application domain for CORS and redirects")
    ENVIRONMENT: str = Field(default="development", description="Environment: development, staging, production")
    SECRET_KEY: str = Field(default="", description="JWT secret key (min 32 chars)")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30, description="Access token expiry in minutes")
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7, description="Refresh token expiry in days")

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Validate SECRET_KEY on startup
        if self.SECRET_KEY and len(self.SECRET_KEY) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters long for security")
        if not self.SECRET_KEY:
            # In production, require SECRET_KEY (explicit ENVIRONMENT=production)
            # For local development/staging, allow empty with warning
            if self.ENVIRONMENT == "production":
                raise ValueError(
                    "SECRET_KEY is required in production. "
                    "Set a strong secret key (min 32 chars) in your .env file."
                )
            import warnings
            warnings.warn(
                "SECRET_KEY is not set! This is insecure for production. "
                "Set a strong secret key (min 32 chars) in your .env file.",
                RuntimeWarning,
                stacklevel=2
            )

    # AI Configuration
    AI_TIMEOUT_SECONDS: int = Field(default=60, description="AI request timeout in seconds")
    AI_MAX_RETRIES: int = Field(default=3, description="Maximum AI request retries")
    AI_RATE_LIMIT_RPM: int = Field(default=60, description="AI rate limit: requests per minute")
    AI_RATE_LIMIT_TPM: int = Field(default=100000, description="AI rate limit: tokens per minute")

    # Job Discovery Relevance Filtering
    JOB_DISCOVERY_STAGE1_MIN_KEYWORD_HITS: int = Field(
        default=2, description="Minimum keyword matches in Stage 1 filter"
    )
    JOB_DISCOVERY_USE_AI_RELEVANCE: bool = Field(
        default=True, description="Enable Stage 2 AI relevance check"
    )
    JOB_DISCOVERY_AI_CONFIDENCE_THRESHOLD: float = Field(
        default=0.6, description="Minimum AI confidence to auto-save (0-1)"
    )
    JOB_DISCOVERY_MAX_SEARCHES_PER_OPERATION: int = Field(
        default=3, ge=1, le=3,
        description="Maximum SerpAPI requests per profile discovery operation, including retries",
    )

    # File Upload
    UPLOAD_DIR: str = Field(default="./uploads", description="Base directory for file uploads")
    MAX_UPLOAD_SIZE: int = Field(default=10485760, description="Max upload size in bytes (10MB)")

    # CORS - stored as raw string from env, parsed via computed property
    CORS_ORIGINS_RAW: str = Field(
        default="http://localhost:3000,http://localhost:5173",
        description="Allowed CORS origins (JSON array or comma-separated)",
        alias="CORS_ORIGINS",
    )

    # Debug
    DEBUG: bool = Field(default=False, description="Enable debug mode")

    # Admin
    ADMIN_EMAILS_RAW: str = Field(
        default="",
        description="Admin email addresses (JSON array or comma-separated)",
        alias="ADMIN_EMAILS",
    )

    @computed_field
    @property
    def CORS_ORIGINS(self) -> List[str]:
        """Parsed CORS origins from raw string."""
        return parse_cors_origins(self.CORS_ORIGINS_RAW)

    @computed_field
    @property
    def ADMIN_EMAILS(self) -> List[str]:
        """Parsed admin emails from raw string."""
        return parse_cors_origins(self.ADMIN_EMAILS_RAW)


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
