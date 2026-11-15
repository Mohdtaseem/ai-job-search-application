"""User and AI usage tracking models."""
from datetime import datetime, timezone
from uuid import uuid4
from typing import TYPE_CHECKING, Optional
from sqlalchemy import (
    String,
    Boolean,
    DateTime,
    Integer,
    ForeignKey,
    Index,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.auto_apply import AutoApplyLog, UserAutoApplySettings
    from app.models.application_enhanced import (
        CompanyResearch,
        Contact,
        ApplicationReminder,
        ApplicationChecklist,
        ApplicationHistory,
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)
    last_login: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    profiles: Mapped[list["CandidateProfile"]] = relationship("CandidateProfile", back_populates="user", lazy="selectin")
    resumes: Mapped[list["Resume"]] = relationship("Resume", back_populates="user", lazy="selectin")
    saved_jobs: Mapped[list["SavedJob"]] = relationship("SavedJob", back_populates="user", lazy="selectin")
    applications: Mapped[list["Application"]] = relationship("Application", back_populates="user", lazy="selectin")
    documents: Mapped[list["GeneratedDocument"]] = relationship("GeneratedDocument", back_populates="user", lazy="selectin")
    job_sources: Mapped[list["JobSource"]] = relationship("JobSource", back_populates="user", lazy="selectin")
    ai_usage: Mapped[list["AIUsage"]] = relationship("AIUsage", back_populates="user", lazy="selectin")
    auto_apply_logs: Mapped[list["AutoApplyLog"]] = relationship("AutoApplyLog", back_populates="user", lazy="selectin")
    auto_apply_settings: Mapped[Optional["UserAutoApplySettings"]] = relationship("UserAutoApplySettings", back_populates="user", lazy="selectin", uselist=False)

    # Enhanced application relationships
    company_research: Mapped[list["CompanyResearch"]] = relationship("CompanyResearch", back_populates="user", lazy="selectin")
    contacts: Mapped[list["Contact"]] = relationship("Contact", back_populates="user", lazy="selectin")
    application_reminders: Mapped[list["ApplicationReminder"]] = relationship("ApplicationReminder", back_populates="user", lazy="selectin")
    application_checklist: Mapped[list["ApplicationChecklist"]] = relationship("ApplicationChecklist", back_populates="user", lazy="selectin")
    application_history: Mapped[list["ApplicationHistory"]] = relationship("ApplicationHistory", back_populates="user", lazy="selectin")


class AIUsage(Base):
    """Track AI token usage per user for quota enforcement."""
    __tablename__ = "ai_usage"

    id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    model_role: Mapped[str] = mapped_column(String(50), nullable=False)  # e.g., "job_analysis", "cv_generation"
    provider: Mapped[str] = mapped_column(String(50), nullable=False)  # "openrouter", "gemini"
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(default=0.0, nullable=False)
    request_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="ai_usage")

    __table_args__ = (
        Index("ix_ai_usage_user_created", "user_id", "created_at"),
    )
