"""ATS Provider models for job board integration."""
import enum
from datetime import datetime, timezone
from uuid import uuid4
from typing import Optional, List
from sqlalchemy import (
    String,
    Text,
    Boolean,
    DateTime,
    ForeignKey,
    Enum as SQLEnum,
    JSON,
    Index,
    UniqueConstraint,
    Integer,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class ProviderSubmitMethod(str, enum.Enum):
    """Method of application submission supported by the provider."""
    API = "api"                    # Our backend calls ATS API with our keys
    WEB_FORM = "web_form"          # Browser automation (HIGH RISK - not implemented)
    MANUAL = "manual"              # User applies via provided URL (SAFE FALLBACK)


class ProviderAvailability(str, enum.Enum):
    """Availability status of a provider for a given job/user."""
    UNAVAILABLE = "unavailable"          # Provider not configured or doesn't support submission
    DETECTED = "detected"                # Provider detected from job URL
    CONFIGURED = "configured"            # Provider config exists in system
    AUTHORIZED = "authorized"            # Provider config has valid credentials
    TESTED = "tested"                    # Provider integration tested successfully
    ACTIVE = "active"                    # Provider fully operational for submission


class ATSProviderConfig(Base):
    """System-level configuration for ATS providers.

    Stores our platform's job board API credentials (not candidate credentials).
    One config per provider type, managed by admins.
    """
    __tablename__ = "ats_provider_configs"

    id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    provider_type: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    submit_method: Mapped[ProviderSubmitMethod] = mapped_column(
        SQLEnum(ProviderSubmitMethod, native_enum=False),
        nullable=False,
        default=ProviderSubmitMethod.MANUAL
    )
    requires_partnership: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    our_credentials_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    our_api_base_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    supported_features: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    rate_limits: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    tos_reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    job_mappings: Mapped[List["JobProviderMapping"]] = relationship("JobProviderMapping", back_populates="provider_config", lazy="selectin")

    __table_args__ = (
        Index("ix_ats_provider_configs_active", "is_active"),
    )


class JobProviderMapping(Base):
    """Maps discovered jobs to their ATS provider and identifiers.

    Created when a job is discovered and its ATS provider is detected.
    Only stored when enough reliable identifiers are available.
    """
    __tablename__ = "job_provider_mapping"

    id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    job_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    provider_type: Mapped[str] = mapped_column(String(50), ForeignKey("ats_provider_configs.provider_type"), nullable=False, index=True)
    provider_job_id: Mapped[str] = mapped_column(String(255), nullable=False)  # ATS-specific job ID
    board_token: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)  # Greenhouse board_token, Ashby posting ID, etc.
    company_slug: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)  # Company identifier in ATS
    detection_confidence: Mapped[float] = mapped_column(default=0.0, nullable=False)
    detection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    job: Mapped["Job"] = relationship("Job", lazy="selectin")
    provider_config: Mapped["ATSProviderConfig"] = relationship("ATSProviderConfig", back_populates="job_mappings", lazy="selectin")

    __table_args__ = (
        Index("ix_job_provider_mapping_job_provider", "job_id", "provider_type", unique=True),
        Index("ix_job_provider_mapping_verified", "is_verified"),
    )


class ATSProviderType(str, enum.Enum):
    """Known ATS provider types for detection and routing."""
    GREENHOUSE = "greenhouse"
    LEVER = "lever"
    ASHBY = "ashby"
    WORKDAY = "workday"
    ICIMS = "icims"
    SMARTRECRUITERS = "smartrecruiters"
    UNKNOWN = "unknown"


class ATSDetectionResult:
    """Result of ATS provider detection from job URL."""
    def __init__(
        self,
        provider_type: ATSProviderType,
        provider_job_id: Optional[str] = None,
        board_token: Optional[str] = None,
        company_slug: Optional[str] = None,
        confidence: float = 0.0,
        reason: str = "",
        submit_method: ProviderSubmitMethod = ProviderSubmitMethod.MANUAL,
    ):
        self.provider_type = provider_type
        self.provider_job_id = provider_job_id
        self.board_token = board_token
        self.company_slug = company_slug
        self.confidence = confidence
        self.reason = reason
        self.submit_method = submit_method

    def to_mapping_dict(self) -> dict:
        """Convert to dict for JobProviderMapping creation."""
        return {
            "provider_type": self.provider_type.value,
            "provider_job_id": self.provider_job_id or "",
            "board_token": self.board_token,
            "company_slug": self.company_slug,
            "detection_confidence": self.confidence,
            "detection_reason": self.reason,
            "is_verified": False,
        }

    def is_submittable_via_api(self) -> bool:
        """Check if this detection result indicates API submission is possible."""
        return (
            self.confidence >= 0.8
            and self.provider_job_id is not None
            and self.provider_type != ATSProviderType.UNKNOWN
            and self.submit_method == ProviderSubmitMethod.API
        )