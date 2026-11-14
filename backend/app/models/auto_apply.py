"""Auto-Apply models for tracking automatic application submissions."""
import enum
from datetime import datetime, timezone
from uuid import uuid4
from typing import Optional
from sqlalchemy import (
    String,
    Text,
    Boolean,
    DateTime,
    Integer,
    ForeignKey,
    Enum as SQLEnum,
    JSON,
    Index,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class AutoApplyStatus(str, enum.Enum):
    """Status of an auto-apply attempt."""
    PENDING = "pending"                    # Queued for processing
    ELIGIBILITY_CHECK = "eligibility_check"  # Checking eligibility
    ELIGIBLE = "eligible"                  # Passed eligibility, generating documents
    DOCUMENTS_GENERATING = "documents_generating"
    DOCUMENTS_READY = "documents_ready"
    PREPARED = "prepared"                  # Documents ready, awaiting user review
    AWAITING_USER_REVIEW = "awaiting_user_review"  # User reviewing application before submission
    READY_TO_SUBMIT = "ready_to_submit"    # User confirmed, ready for submission
    SUBMITTING = "submitting"              # Submitting to portal
    SUBMITTED = "submitted"                # Successfully submitted to portal
    MANUAL_ACTION_REQUIRED = "manual_action_required"  # Portal not supported or needs user action
    FAILED = "failed"                      # Failed at some stage
    SKIPPED = "skipped"                    # Skipped (disabled, below threshold, duplicate, etc.)


class SubmissionProviderType(str, enum.Enum):
    """Supported submission providers."""
    MANUAL = "manual"                    # User must apply manually
    LINKEDIN_EASY_APPLY = "linkedin_easy_apply"
    INDEED_QUICK_APPLY = "indeed_quick_apply"
    COMPANY_PORTAL = "company_portal"
    EMAIL = "email"
    GREENHOUSE = "greenhouse"
    LEVER = "lever"
    ASHby = "ashby"
    WORKDAY = "workday"
    ICIMS = "icims"
    SMARTRECRUITERS = "smartrecruiters"
    UNKNOWN = "unknown"


class AutoApplyLog(Base):
    """Audit log for auto-apply attempts."""
    __tablename__ = "auto_apply_logs"

    id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    application_id: Mapped[Optional[PG_UUID]] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("applications.id", ondelete="SET NULL"), nullable=True, index=True)

    # Status tracking
    status: Mapped[AutoApplyStatus] = mapped_column(SQLEnum(AutoApplyStatus, native_enum=False), default=AutoApplyStatus.PENDING, nullable=False, index=True)
    previous_status: Mapped[Optional[AutoApplyStatus]] = mapped_column(SQLEnum(AutoApplyStatus, native_enum=False), nullable=True)

    # Eligibility
    eligibility_passed: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    eligibility_reasons: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    eligibility_details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    # Scoring
    job_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    min_score_threshold: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Portal submission
    portal_provider: Mapped[Optional[SubmissionProviderType]] = mapped_column(SQLEnum(SubmissionProviderType, native_enum=False), nullable=True)
    portal_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    portal_application_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    submission_response: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Documents
    cv_document_id: Mapped[Optional[PG_UUID]] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("generated_documents.id", ondelete="SET NULL"), nullable=True)
    cover_letter_document_id: Mapped[Optional[PG_UUID]] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("generated_documents.id", ondelete="SET NULL"), nullable=True)
    interview_prep_document_id: Mapped[Optional[PG_UUID]] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("generated_documents.id", ondelete="SET NULL"), nullable=True)

    # Error handling
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_stage: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=3, nullable=False)

    # Timing
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="auto_apply_logs")
    job: Mapped["Job"] = relationship("Job", lazy="selectin")
    application: Mapped[Optional["Application"]] = relationship("Application", lazy="selectin")
    cv_document: Mapped[Optional["GeneratedDocument"]] = relationship("GeneratedDocument", foreign_keys=[cv_document_id], lazy="selectin")
    cover_letter_document: Mapped[Optional["GeneratedDocument"]] = relationship("GeneratedDocument", foreign_keys=[cover_letter_document_id], lazy="selectin")
    interview_prep_document: Mapped[Optional["GeneratedDocument"]] = relationship("GeneratedDocument", foreign_keys=[interview_prep_document_id], lazy="selectin")

    __table_args__ = (
        Index("ix_auto_apply_logs_user_status", "user_id", "status"),
        Index("ix_auto_apply_logs_job_user", "job_id", "user_id", unique=True),  # Prevent duplicate processing
        Index("ix_auto_apply_logs_created", "created_at"),
    )


class UserAutoApplySettings(Base):
    """User-level auto-apply configuration."""
    __tablename__ = "user_auto_apply_settings"

    id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)

    # Core settings
    auto_apply_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    min_overall_score: Mapped[int] = mapped_column(Integer, default=70, nullable=False)  # Minimum AI ranking score (0-100)
    min_technical_score: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    min_experience_score: Mapped[int] = mapped_column(Integer, default=50, nullable=False)

    # Eligibility filters
    require_location_match: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    require_employment_type_match: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    require_visa_sponsorship: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # If true, only apply to jobs offering sponsorship
    excluded_keywords: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)  # Keywords in title/description that disqualify
    excluded_companies: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    excluded_portals: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    # Document generation
    auto_generate_cv: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    auto_generate_cover_letter: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    auto_generate_interview_prep: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Submission behavior
    max_applications_per_day: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    max_applications_per_week: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    require_manual_review_for_unsupported_portals: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Safety
    skip_jobs_with_captcha: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    skip_jobs_with_legal_declarations: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    skip_jobs_missing_mandatory_fields: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="auto_apply_settings")