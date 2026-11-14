"""Enhanced application models for company research, contacts, reminders, checklist, and history."""
import enum
from datetime import datetime, timezone
from uuid import uuid4
from typing import Optional, List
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


class ContactType(str, enum.Enum):
    """Type of contact."""
    HIRING_MANAGER = "hiring_manager"
    RECRUITER = "recruiter"
    REFERRAL = "referral"
    INTERVIEWER = "interviewer"
    HR = "hr"
    OTHER = "other"


class ReminderType(str, enum.Enum):
    """Type of follow-up reminder."""
    FOLLOW_UP = "follow_up"
    INTERVIEW_PREP = "interview_prep"
    THANK_YOU = "thank_you"
    CHECK_STATUS = "check_status"
    DEADLINE = "deadline"
    CUSTOM = "custom"


class ReminderStatus(str, enum.Enum):
    """Status of a reminder."""
    PENDING = "pending"
    COMPLETED = "completed"
    SNOOZED = "snoozed"
    DISMISSED = "dismissed"


class ChecklistCategory(str, enum.Enum):
    """Category of checklist item."""
    DOCUMENTS = "documents"
    PREPARATION = "preparation"
    SUBMISSION = "submission"
    FOLLOW_UP = "follow_up"
    INTERVIEW = "interview"
    OFFER = "offer"
    CUSTOM = "custom"


class HistoryActionType(str, enum.Enum):
    """Type of history action."""
    STATUS_CHANGE = "status_change"
    NOTE_ADDED = "note_added"
    NOTE_UPDATED = "note_updated"
    DOCUMENT_GENERATED = "document_generated"
    DOCUMENT_SUBMITTED = "document_submitted"
    INTERVIEW_SCHEDULED = "interview_scheduled"
    CONTACT_ADDED = "contact_added"
    CONTACT_UPDATED = "contact_updated"
    REMINDER_CREATED = "reminder_created"
    REMINDER_COMPLETED = "reminder_completed"
    CHECKLIST_ITEM_TOGGLED = "checklist_item_toggled"
    RESEARCH_UPDATED = "research_updated"
    CUSTOM = "custom"


class CompanyResearch(Base):
    """Company research notes and information per application."""
    __tablename__ = "company_research"

    id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    application_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    job_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)

    # Company information
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    company_website: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    company_size: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # e.g., "50-200", "1000+"
    company_industry: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    company_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    company_mission: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    company_values: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    company_news: Mapped[List[dict]] = mapped_column(JSON, default=list, nullable=False)  # Recent news/articles
    company_culture_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    company_tech_stack: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    company_competitors: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    company_social_links: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)  # LinkedIn, Twitter, etc.

    # Research links and sources
    research_links: Mapped[List[dict]] = mapped_column(JSON, default=list, nullable=False)  # {url, title, description, category}
    interview_resources: Mapped[List[dict]] = mapped_column(JSON, default=list, nullable=False)  # Glassdoor, LeetCode, etc.
    salary_data: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)  # Levels.fyi, Glassdoor data

    # AI-generated insights
    ai_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ai_key_insights: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    ai_interview_tips: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    ai_questions_to_ask: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    ai_red_flags: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)

    # Metadata
    last_researched_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    research_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="company_research")
    application: Mapped["Application"] = relationship("Application", back_populates="company_research")
    job: Mapped["Job"] = relationship("Job", lazy="selectin")

    __table_args__ = (
        Index("ix_company_research_user_job", "user_id", "job_id"),
    )


class Contact(Base):
    """Contact tracking for applications."""
    __tablename__ = "contacts"

    id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    application_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)

    # Contact details
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    linkedin_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    department: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    contact_type: Mapped[ContactType] = mapped_column(SQLEnum(ContactType, native_enum=False), default=ContactType.OTHER, nullable=False)

    # Interaction tracking
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_contacted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    next_contact_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    contact_frequency_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Notes
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    how_met: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # e.g., "Applied via LinkedIn", "Referral from X"
    interaction_history: Mapped[List[dict]] = mapped_column(JSON, default=list, nullable=False)  # [{date, type, notes, outcome}]

    # Metadata
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="contacts")
    application: Mapped["Application"] = relationship("Application", back_populates="contacts")

    __table_args__ = (
        Index("ix_contacts_application_primary", "application_id", "is_primary"),
    )


class ApplicationReminder(Base):
    """Follow-up reminders for applications."""
    __tablename__ = "application_reminders"

    id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    application_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_id: Mapped[Optional[PG_UUID]] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True, index=True)

    # Reminder details
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reminder_type: Mapped[ReminderType] = mapped_column(SQLEnum(ReminderType, native_enum=False), default=ReminderType.FOLLOW_UP, nullable=False)
    status: Mapped[ReminderStatus] = mapped_column(SQLEnum(ReminderStatus, native_enum=False), default=ReminderStatus.PENDING, nullable=False, index=True)

    # Scheduling
    due_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    reminder_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)  # When to send notification
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    snoozed_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Recurrence
    is_recurring: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    recurrence_rule: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # RRULE format

    # Metadata
    priority: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # Higher = more important
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="application_reminders")
    application: Mapped["Application"] = relationship("Application", back_populates="reminders")
    contact: Mapped[Optional["Contact"]] = relationship("Contact", lazy="selectin")

    __table_args__ = (
        Index("ix_application_reminders_user_due", "user_id", "due_date"),
        Index("ix_application_reminders_status_due", "status", "due_date"),
    )


class ApplicationChecklist(Base):
    """Document and task checklist per application."""
    __tablename__ = "application_checklist"

    id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    application_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)

    # Checklist item
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[ChecklistCategory] = mapped_column(SQLEnum(ChecklistCategory, native_enum=False), default=ChecklistCategory.DOCUMENTS, nullable=False)

    # Status
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_by: Mapped[Optional[PG_UUID]] = mapped_column(PG_UUID(as_uuid=True), nullable=True)  # user_id who completed

    # Ordering
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Optional links
    document_id: Mapped[Optional[PG_UUID]] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("generated_documents.id", ondelete="SET NULL"), nullable=True)
    external_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Metadata
    is_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    due_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="application_checklist")
    application: Mapped["Application"] = relationship("Application", back_populates="checklist")
    document: Mapped[Optional["GeneratedDocument"]] = relationship("GeneratedDocument", lazy="selectin")

    __table_args__ = (
        Index("ix_application_checklist_app_category", "application_id", "category"),
        Index("ix_application_checklist_app_order", "application_id", "sort_order"),
    )


class ApplicationHistory(Base):
    """History/versioning of application changes."""
    __tablename__ = "application_history"

    id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    application_id: Mapped[PG_UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)

    # Action details
    action_type: Mapped[HistoryActionType] = mapped_column(SQLEnum(HistoryActionType, native_enum=False), nullable=False, index=True)
    action_label: Mapped[str] = mapped_column(String(255), nullable=False)  # Human-readable label

    # Change tracking
    field_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # Which field changed
    old_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    new_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Context
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    history_metadata: Mapped[dict] = mapped_column("metadata", JSON, default=dict, nullable=False)  # Additional context (DB column: metadata)

    # Metadata
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="application_history")
    application: Mapped["Application"] = relationship("Application", back_populates="history")

    __table_args__ = (
        Index("ix_application_history_app_created", "application_id", "created_at"),
        Index("ix_application_history_user_created", "user_id", "created_at"),
    )