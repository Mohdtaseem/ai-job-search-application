"""Profile and Resume models."""
from datetime import datetime, timezone
from uuid import uuid4
from typing import List, Optional
from sqlalchemy import (
    String,
    Text,
    Boolean,
    DateTime,
    ForeignKey,
    JSON,
    Index,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class CandidateProfile(Base):
    __tablename__ = "candidate_profiles"

    id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)

    # Basic info
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    location: Mapped[str] = mapped_column(String(255), nullable=True)
    languages: Mapped[List[str]] = mapped_column(JSONB, default=list, nullable=False)
    cv_language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    employment_status: Mapped[str] = mapped_column(String(50), nullable=True)
    linkedin_headline: Mapped[str] = mapped_column(String(255), nullable=True)

    # Structured data as JSON
    education: Mapped[List[dict]] = mapped_column(JSONB, default=list, nullable=False)
    experience: Mapped[List[dict]] = mapped_column(JSONB, default=list, nullable=False)
    technical_skills: Mapped[List[str]] = mapped_column(JSONB, default=list, nullable=False)
    certifications: Mapped[List[str]] = mapped_column(JSONB, default=list, nullable=False)
    publications: Mapped[List[dict]] = mapped_column(JSONB, default=list, nullable=False)
    awards: Mapped[List[str]] = mapped_column(JSONB, default=list, nullable=False)

    # Behavioral profile
    behavioral_traits: Mapped[List[dict]] = mapped_column(JSONB, default=list, nullable=False)
    strengths: Mapped[List[str]] = mapped_column(JSONB, default=list, nullable=False)
    growth_areas: Mapped[List[str]] = mapped_column(JSONB, default=list, nullable=False)
    ideal_environment: Mapped[List[str]] = mapped_column(JSONB, default=list, nullable=False)
    passions: Mapped[List[str]] = mapped_column(JSONB, default=list, nullable=False)

    # Preferences
    target_sectors: Mapped[List[dict]] = mapped_column(JSONB, default=list, nullable=False)
    dealbreakers: Mapped[List[str]] = mapped_column(JSONB, default=list, nullable=False)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="profiles")


class Resume(Base):
    __tablename__ = "resumes"

    id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size: Mapped[int] = mapped_column(nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    extracted_text: Mapped[str] = mapped_column(Text, nullable=True)
    parsed_profile_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    is_processed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    processing_error: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="resumes")

    __table_args__ = (
        Index("ix_resumes_user_created", "user_id", "created_at"),
    )