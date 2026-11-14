"""Job, SavedJob, Application, and GeneratedDocument models."""
import enum
from datetime import datetime, timezone
from uuid import uuid4
from typing import List, Optional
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
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class ApplicationStatus(str, enum.Enum):
    DRAFT = "draft"
    READY_TO_SEND = "ready_to_send"
    SUBMITTED = "submitted"
    INTERVIEW = "interview"
    OFFER = "offer"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    url: Mapped[str] = mapped_column(Text, unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    company: Mapped[str] = mapped_column(String(255), nullable=True)
    location: Mapped[str] = mapped_column(String(255), nullable=True)
    portal: Mapped[str] = mapped_column(String(50), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    raw_data: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)

    # AI Analysis fields
    required_skills: Mapped[List[str]] = mapped_column(JSONB, default=list, nullable=False)
    preferred_skills: Mapped[List[str]] = mapped_column(JSONB, default=list, nullable=False)
    experience_years: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    education_level: Mapped[str] = mapped_column(String(200), nullable=True)
    languages_required: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    remote_policy: Mapped[str] = mapped_column(String(50), nullable=True)
    salary_range: Mapped[str] = mapped_column(String(100), nullable=True)
    key_responsibilities: Mapped[List[str]] = mapped_column(JSONB, default=list, nullable=False)
    culture_signals: Mapped[List[str]] = mapped_column(JSONB, default=list, nullable=False)

    scraped_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)


class SavedJob(Base):
    __tablename__ = "saved_jobs"

    id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    notes: Mapped[str] = mapped_column(Text, nullable=True)
    tags: Mapped[List[str]] = mapped_column(JSONB, default=list, nullable=False)
    is_viewed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # AI Ranking scores
    overall_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    verdict: Mapped[str] = mapped_column(String(50), nullable=True)  # strong_match, good_match, weak_match, mismatch
    technical_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    experience_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    behavioral_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    career_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    strengths: Mapped[List[str]] = mapped_column(JSONB, default=list, nullable=False)
    gaps: Mapped[List[str]] = mapped_column(JSONB, default=list, nullable=False)
    location_verdict: Mapped[str] = mapped_column(String(50), nullable=True)
    language_gate: Mapped[str] = mapped_column(String(50), nullable=True)
    language_note: Mapped[str] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="saved_jobs")
    job: Mapped["Job"] = relationship("Job", lazy="selectin")

    __table_args__ = (
        Index("ix_saved_jobs_user_job", "user_id", "job_id", unique=True),
        Index("ix_saved_jobs_user_score", "user_id", "overall_score"),
    )


class Application(Base):
    __tablename__ = "applications"

    id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    cover_letter_text: Mapped[str] = mapped_column(Text, nullable=True)
    notes: Mapped[str] = mapped_column(Text, nullable=True)
    status: Mapped[ApplicationStatus] = mapped_column(SQLEnum(ApplicationStatus), default=ApplicationStatus.DRAFT, nullable=False)
    applied_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    interview_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="applications")
    job: Mapped["Job"] = relationship("Job", lazy="selectin")

    # Enhanced application relationships
    company_research: Mapped[Optional["CompanyResearch"]] = relationship("CompanyResearch", back_populates="application", lazy="selectin", uselist=False)
    contacts: Mapped[list["Contact"]] = relationship("Contact", back_populates="application", lazy="selectin")
    reminders: Mapped[list["ApplicationReminder"]] = relationship("ApplicationReminder", back_populates="application", lazy="selectin")
    checklist: Mapped[list["ApplicationChecklist"]] = relationship("ApplicationChecklist", back_populates="application", lazy="selectin")
    history: Mapped[list["ApplicationHistory"]] = relationship("ApplicationHistory", back_populates="application", lazy="selectin")

    __table_args__ = (
        Index("ix_applications_user_job", "user_id", "job_id", unique=True),
    )


class GeneratedDocument(Base):
    __tablename__ = "generated_documents"

    id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    document_type: Mapped[str] = mapped_column(String(50), nullable=False)  # "cv", "cover_letter", "interview_prep"
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    latex_source_path: Mapped[str] = mapped_column(String(500), nullable=True)
    content_json: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    application_id: Mapped[Optional[PG_UUID]] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("applications.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="documents")
    application: Mapped[Optional["Application"]] = relationship("Application", lazy="selectin")

    __table_args__ = (
        Index("ix_generated_documents_user_type", "user_id", "document_type"),
        Index("ix_generated_documents_app", "application_id"),
    )


class JobSourceType(str, enum.Enum):
    RSS = "rss"
    API = "api"
    SEARCH = "search"


class JobSource(Base):
    __tablename__ = "job_sources"

    id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    source_type: Mapped[JobSourceType] = mapped_column(SQLEnum(JobSourceType), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)  # RSS feed URL, API endpoint, or search base URL
    headers: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)  # For API auth headers
    params: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)  # For API query params
    search_query: Mapped[str] = mapped_column(String(500), nullable=True)  # For search-based discovery
    max_results: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_checked: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="job_sources")

    __table_args__ = (
        Index("ix_job_sources_user_active", "user_id", "is_active"),
    )