"""Enhanced application routes for company research, contacts, reminders, checklist, and history."""
from uuid import UUID
from typing import Optional, List
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_db, get_current_user
from app.models.user import User
from app.models.job import Application
from app.models.application_enhanced import (
    CompanyResearch,
    Contact,
    ContactType,
    ApplicationReminder,
    ReminderType,
    ReminderStatus,
    ApplicationChecklist,
    ChecklistCategory,
    ApplicationHistory,
    HistoryActionType,
)
from pydantic import BaseModel, Field, EmailStr

router = APIRouter(prefix="/jobs/applications", tags=["applications-enhanced"])


# =============================================================================
# PYDANTIC MODELS
# =============================================================================

# Company Research
class ResearchLink(BaseModel):
    url: str
    title: str
    description: Optional[str] = None
    category: Optional[str] = None


class CompanyResearchCreate(BaseModel):
    company_name: str
    company_website: Optional[str] = None
    company_size: Optional[str] = None
    company_industry: Optional[str] = None
    company_description: Optional[str] = None
    company_mission: Optional[str] = None
    company_values: List[str] = []
    company_news: List[dict] = []
    company_culture_notes: Optional[str] = None
    company_tech_stack: List[str] = []
    company_competitors: List[str] = []
    company_social_links: dict = {}
    research_links: List[ResearchLink] = []
    interview_resources: List[dict] = []
    salary_data: Optional[dict] = None


class CompanyResearchUpdate(BaseModel):
    company_name: Optional[str] = None
    company_website: Optional[str] = None
    company_size: Optional[str] = None
    company_industry: Optional[str] = None
    company_description: Optional[str] = None
    company_mission: Optional[str] = None
    company_values: Optional[List[str]] = None
    company_news: Optional[List[dict]] = None
    company_culture_notes: Optional[str] = None
    company_tech_stack: Optional[List[str]] = None
    company_competitors: Optional[List[str]] = None
    company_social_links: Optional[dict] = None
    research_links: Optional[List[ResearchLink]] = None
    interview_resources: Optional[List[dict]] = None
    salary_data: Optional[dict] = None
    ai_summary: Optional[str] = None
    ai_key_insights: Optional[List[str]] = None
    ai_interview_tips: Optional[List[str]] = None
    ai_questions_to_ask: Optional[List[str]] = None
    ai_red_flags: Optional[List[str]] = None


class CompanyResearchResponse(BaseModel):
    id: UUID
    user_id: UUID
    application_id: UUID
    job_id: UUID
    company_name: str
    company_website: Optional[str]
    company_size: Optional[str]
    company_industry: Optional[str]
    company_description: Optional[str]
    company_mission: Optional[str]
    company_values: List[str]
    company_news: List[dict]
    company_culture_notes: Optional[str]
    company_tech_stack: List[str]
    company_competitors: List[str]
    company_social_links: dict
    research_links: List[dict]
    interview_resources: List[dict]
    salary_data: Optional[dict]
    ai_summary: Optional[str]
    ai_key_insights: List[str]
    ai_interview_tips: List[str]
    ai_questions_to_ask: List[str]
    ai_red_flags: List[str]
    last_researched_at: Optional[datetime]
    research_version: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# Contacts
class ContactCreate(BaseModel):
    name: str
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    linkedin_url: Optional[str] = None
    title: Optional[str] = None
    department: Optional[str] = None
    contact_type: ContactType = ContactType.OTHER
    is_primary: bool = False
    notes: Optional[str] = None
    how_met: Optional[str] = None
    contact_frequency_days: Optional[int] = None


class ContactUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    linkedin_url: Optional[str] = None
    title: Optional[str] = None
    department: Optional[str] = None
    contact_type: Optional[ContactType] = None
    is_primary: Optional[bool] = None
    notes: Optional[str] = None
    how_met: Optional[str] = None
    next_contact_at: Optional[datetime] = None
    contact_frequency_days: Optional[int] = None
    interaction_history: Optional[List[dict]] = None


class ContactResponse(BaseModel):
    id: UUID
    user_id: UUID
    application_id: UUID
    name: str
    email: Optional[str]
    phone: Optional[str]
    linkedin_url: Optional[str]
    title: Optional[str]
    department: Optional[str]
    contact_type: ContactType
    is_primary: bool
    last_contacted_at: Optional[datetime]
    next_contact_at: Optional[datetime]
    contact_frequency_days: Optional[int]
    notes: Optional[str]
    how_met: Optional[str]
    interaction_history: List[dict]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# Reminders
class ReminderCreate(BaseModel):
    title: str
    description: Optional[str] = None
    reminder_type: ReminderType = ReminderType.FOLLOW_UP
    due_date: datetime
    reminder_date: Optional[datetime] = None
    contact_id: Optional[UUID] = None
    is_recurring: bool = False
    recurrence_rule: Optional[str] = None
    priority: int = 0


class ReminderUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    reminder_type: Optional[ReminderType] = None
    status: Optional[ReminderStatus] = None
    due_date: Optional[datetime] = None
    reminder_date: Optional[datetime] = None
    contact_id: Optional[UUID] = None
    is_recurring: Optional[bool] = None
    recurrence_rule: Optional[str] = None
    priority: Optional[int] = None
    snoozed_until: Optional[datetime] = None


class ReminderResponse(BaseModel):
    id: UUID
    user_id: UUID
    application_id: UUID
    contact_id: Optional[UUID]
    title: str
    description: Optional[str]
    reminder_type: ReminderType
    status: ReminderStatus
    due_date: datetime
    reminder_date: Optional[datetime]
    completed_at: Optional[datetime]
    snoozed_until: Optional[datetime]
    is_recurring: bool
    recurrence_rule: Optional[str]
    priority: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# Checklist
class ChecklistItemCreate(BaseModel):
    title: str
    description: Optional[str] = None
    category: ChecklistCategory = ChecklistCategory.DOCUMENTS
    is_required: bool = False
    due_date: Optional[datetime] = None
    document_id: Optional[UUID] = None
    external_url: Optional[str] = None
    sort_order: int = 0


class ChecklistItemUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    category: Optional[ChecklistCategory] = None
    is_completed: Optional[bool] = None
    is_required: Optional[bool] = None
    due_date: Optional[datetime] = None
    document_id: Optional[UUID] = None
    external_url: Optional[str] = None
    sort_order: Optional[int] = None


class ChecklistItemResponse(BaseModel):
    id: UUID
    user_id: UUID
    application_id: UUID
    title: str
    description: Optional[str]
    category: ChecklistCategory
    is_completed: bool
    completed_at: Optional[datetime]
    completed_by: Optional[UUID]
    is_required: bool
    due_date: Optional[datetime]
    document_id: Optional[UUID]
    external_url: Optional[str]
    sort_order: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# History
class HistoryResponse(BaseModel):
    id: UUID
    user_id: UUID
    application_id: UUID
    action_type: HistoryActionType
    action_label: str
    field_name: Optional[str]
    old_value: Optional[str]
    new_value: Optional[str]
    description: Optional[str]
    history_metadata: dict
    created_at: datetime

    class Config:
        from_attributes = True


# Enhanced Application Detail
class EnhancedApplicationDetail(BaseModel):
    application_id: UUID
    company_research: Optional[CompanyResearchResponse] = None
    contacts: List[ContactResponse] = []
    reminders: List[ReminderResponse] = []
    checklist: List[ChecklistItemResponse] = []
    history: List[HistoryResponse] = []


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

async def get_application_or_404(db: AsyncSession, application_id: UUID, user_id: UUID) -> Application:
    """Get application and verify ownership."""
    result = await db.execute(
        select(Application).where(
            Application.id == application_id,
            Application.user_id == user_id
        )
    )
    application = result.scalar_one_or_none()
    if not application:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    return application


async def log_history(
    db: AsyncSession,
    user_id: UUID,
    application_id: UUID,
    action_type: HistoryActionType,
    action_label: str,
    field_name: Optional[str] = None,
    old_value: Optional[str] = None,
    new_value: Optional[str] = None,
    description: Optional[str] = None,
    history_metadata: Optional[dict] = None
):
    """Log a history entry."""
    history = ApplicationHistory(
        user_id=user_id,
        application_id=application_id,
        action_type=action_type,
        action_label=action_label,
        field_name=field_name,
        old_value=old_value,
        new_value=new_value,
        description=description,
        history_metadata=history_metadata or {}
    )
    db.add(history)
    await db.flush()


# =============================================================================
# COMPANY RESEARCH ENDPOINTS
# =============================================================================

@router.get("/{application_id}/research", response_model=CompanyResearchResponse)
async def get_company_research(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get company research for an application."""
    await get_application_or_404(db, application_id, current_user.id)

    result = await db.execute(
        select(CompanyResearch).where(CompanyResearch.application_id == application_id)
    )
    research = result.scalar_one_or_none()
    if not research:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company research not found")
    return research


@router.post("/{application_id}/research", response_model=CompanyResearchResponse, status_code=status.HTTP_201_CREATED)
async def create_company_research(
    application_id: UUID,
    data: CompanyResearchCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create company research for an application."""
    application = await get_application_or_404(db, application_id, current_user.id)

    # Check if research already exists
    existing = await db.execute(
        select(CompanyResearch).where(CompanyResearch.application_id == application_id)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Company research already exists")

    research = CompanyResearch(
        user_id=current_user.id,
        application_id=application_id,
        job_id=application.job_id,
        **data.model_dump()
    )
    db.add(research)
    await db.commit()
    await db.refresh(research)

    await log_history(
        db, current_user.id, application_id,
        HistoryActionType.RESEARCH_UPDATED, "Company research created",
        description=f"Created company research for {data.company_name}"
    )
    await db.commit()

    return research


@router.patch("/{application_id}/research", response_model=CompanyResearchResponse)
async def update_company_research(
    application_id: UUID,
    data: CompanyResearchUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update company research."""
    await get_application_or_404(db, application_id, current_user.id)

    result = await db.execute(
        select(CompanyResearch).where(CompanyResearch.application_id == application_id)
    )
    research = result.scalar_one_or_none()
    if not research:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company research not found")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(research, field, value)

    research.research_version += 1
    research.last_researched_at = datetime.now(timezone.utc)
    research.updated_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(research)

    await log_history(
        db, current_user.id, application_id,
        HistoryActionType.RESEARCH_UPDATED, "Company research updated",
        description=f"Updated company research (v{research.research_version})"
    )
    await db.commit()

    return research


@router.delete("/{application_id}/research", status_code=status.HTTP_204_NO_CONTENT)
async def delete_company_research(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete company research."""
    await get_application_or_404(db, application_id, current_user.id)

    result = await db.execute(
        select(CompanyResearch).where(CompanyResearch.application_id == application_id)
    )
    research = result.scalar_one_or_none()
    if not research:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company research not found")

    await db.delete(research)
    await db.commit()


# =============================================================================
# CONTACT ENDPOINTS
# =============================================================================

@router.get("/{application_id}/contacts", response_model=List[ContactResponse])
async def list_contacts(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List all contacts for an application."""
    await get_application_or_404(db, application_id, current_user.id)

    result = await db.execute(
        select(Contact)
        .where(Contact.application_id == application_id)
        .order_by(Contact.is_primary.desc(), Contact.created_at)
    )
    return result.scalars().all()


@router.post("/{application_id}/contacts", response_model=ContactResponse, status_code=status.HTTP_201_CREATED)
async def create_contact(
    application_id: UUID,
    data: ContactCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a new contact for an application."""
    await get_application_or_404(db, application_id, current_user.id)

    # If setting as primary, unset other primary contacts
    if data.is_primary:
        await db.execute(
            select(Contact).where(
                Contact.application_id == application_id,
                Contact.is_primary == True
            )
        )
        for c in (await db.execute(select(Contact).where(
            Contact.application_id == application_id,
            Contact.is_primary == True
        ))).scalars():
            c.is_primary = False

    contact = Contact(
        user_id=current_user.id,
        application_id=application_id,
        **data.model_dump()
    )
    db.add(contact)
    await db.commit()
    await db.refresh(contact)

    await log_history(
        db, current_user.id, application_id,
        HistoryActionType.CONTACT_ADDED, f"Contact added: {contact.name}",
        description=f"Added {contact.contact_type.value} contact"
    )
    await db.commit()

    return contact


@router.patch("/{application_id}/contacts/{contact_id}", response_model=ContactResponse)
async def update_contact(
    application_id: UUID,
    contact_id: UUID,
    data: ContactUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update a contact."""
    await get_application_or_404(db, application_id, current_user.id)

    result = await db.execute(
        select(Contact).where(
            Contact.id == contact_id,
            Contact.application_id == application_id
        )
    )
    contact = result.scalar_one_or_none()
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")

    # If setting as primary, unset other primary contacts
    if data.is_primary and not contact.is_primary:
        await db.execute(
            select(Contact).where(
                Contact.application_id == application_id,
                Contact.is_primary == True,
                Contact.id != contact_id
            )
        )
        for c in (await db.execute(select(Contact).where(
            Contact.application_id == application_id,
            Contact.is_primary == True,
            Contact.id != contact_id
        ))).scalars():
            c.is_primary = False

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(contact, field, value)

    contact.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(contact)

    await log_history(
        db, current_user.id, application_id,
        HistoryActionType.CONTACT_UPDATED, f"Contact updated: {contact.name}",
        description="Updated contact details"
    )
    await db.commit()

    return contact


@router.delete("/{application_id}/contacts/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_contact(
    application_id: UUID,
    contact_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete a contact."""
    await get_application_or_404(db, application_id, current_user.id)

    result = await db.execute(
        select(Contact).where(
            Contact.id == contact_id,
            Contact.application_id == application_id
        )
    )
    contact = result.scalar_one_or_none()
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")

    await db.delete(contact)
    await db.commit()


# =============================================================================
# REMINDER ENDPOINTS
# =============================================================================

@router.get("/{application_id}/reminders", response_model=List[ReminderResponse])
async def list_reminders(
    application_id: UUID,
    status_filter: Optional[ReminderStatus] = Query(None, alias="status"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List all reminders for an application."""
    await get_application_or_404(db, application_id, current_user.id)

    query = select(ApplicationReminder).where(ApplicationReminder.application_id == application_id)

    if status_filter:
        query = query.where(ApplicationReminder.status == status_filter)

    query = query.order_by(ApplicationReminder.due_date)
    result = await db.execute(query)
    return result.scalars().all()


@router.post("/{application_id}/reminders", response_model=ReminderResponse, status_code=status.HTTP_201_CREATED)
async def create_reminder(
    application_id: UUID,
    data: ReminderCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a new reminder for an application."""
    await get_application_or_404(db, application_id, current_user.id)

    # Verify contact exists if provided
    if data.contact_id:
        contact_result = await db.execute(
            select(Contact).where(
                Contact.id == data.contact_id,
                Contact.application_id == application_id
            )
        )
        if not contact_result.scalar_one_or_none():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")

    reminder = ApplicationReminder(
        user_id=current_user.id,
        application_id=application_id,
        **data.model_dump()
    )
    db.add(reminder)
    await db.commit()
    await db.refresh(reminder)

    await log_history(
        db, current_user.id, application_id,
        HistoryActionType.REMINDER_CREATED, f"Reminder created: {reminder.title}",
        description=f"Created {reminder.reminder_type.value} reminder due {reminder.due_date.date()}"
    )
    await db.commit()

    return reminder


@router.patch("/{application_id}/reminders/{reminder_id}", response_model=ReminderResponse)
async def update_reminder(
    application_id: UUID,
    reminder_id: UUID,
    data: ReminderUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update a reminder."""
    await get_application_or_404(db, application_id, current_user.id)

    result = await db.execute(
        select(ApplicationReminder).where(
            ApplicationReminder.id == reminder_id,
            ApplicationReminder.application_id == application_id
        )
    )
    reminder = result.scalar_one_or_none()
    if not reminder:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found")

    old_status = reminder.status
    update_data = data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(reminder, field, value)

    # Handle status change
    if "status" in update_data and reminder.status == ReminderStatus.COMPLETED and old_status != ReminderStatus.COMPLETED:
        reminder.completed_at = datetime.now(timezone.utc)
        await log_history(
            db, current_user.id, application_id,
            HistoryActionType.REMINDER_COMPLETED, f"Reminder completed: {reminder.title}",
            description=f"Marked {reminder.reminder_type.value} reminder as completed"
        )

    reminder.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(reminder)

    return reminder


@router.post("/{application_id}/reminders/{reminder_id}/snooze", response_model=ReminderResponse)
async def snooze_reminder(
    application_id: UUID,
    reminder_id: UUID,
    snooze_until: datetime,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Snooze a reminder until a later date."""
    await get_application_or_404(db, application_id, current_user.id)

    result = await db.execute(
        select(ApplicationReminder).where(
            ApplicationReminder.id == reminder_id,
            ApplicationReminder.application_id == application_id
        )
    )
    reminder = result.scalar_one_or_none()
    if not reminder:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found")

    reminder.status = ReminderStatus.SNOOZED
    reminder.snoozed_until = snooze_until
    reminder.updated_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(reminder)

    return reminder


@router.delete("/{application_id}/reminders/{reminder_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_reminder(
    application_id: UUID,
    reminder_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete a reminder."""
    await get_application_or_404(db, application_id, current_user.id)

    result = await db.execute(
        select(ApplicationReminder).where(
            ApplicationReminder.id == reminder_id,
            ApplicationReminder.application_id == application_id
        )
    )
    reminder = result.scalar_one_or_none()
    if not reminder:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found")

    await db.delete(reminder)
    await db.commit()


# =============================================================================
# CHECKLIST ENDPOINTS
# =============================================================================

@router.get("/{application_id}/checklist", response_model=List[ChecklistItemResponse])
async def list_checklist(
    application_id: UUID,
    category: Optional[ChecklistCategory] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List all checklist items for an application."""
    await get_application_or_404(db, application_id, current_user.id)

    query = select(ApplicationChecklist).where(ApplicationChecklist.application_id == application_id)

    if category:
        query = query.where(ApplicationChecklist.category == category)

    query = query.order_by(ApplicationChecklist.category, ApplicationChecklist.sort_order)
    result = await db.execute(query)
    return result.scalars().all()


@router.post("/{application_id}/checklist", response_model=ChecklistItemResponse, status_code=status.HTTP_201_CREATED)
async def create_checklist_item(
    application_id: UUID,
    data: ChecklistItemCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a new checklist item."""
    await get_application_or_404(db, application_id, current_user.id)

    # Verify document exists if provided
    if data.document_id:
        from app.models.job import GeneratedDocument
        doc_result = await db.execute(
            select(GeneratedDocument).where(GeneratedDocument.id == data.document_id)
        )
        if not doc_result.scalar_one_or_none():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    item = ApplicationChecklist(
        user_id=current_user.id,
        application_id=application_id,
        **data.model_dump()
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)

    return item


@router.patch("/{application_id}/checklist/{item_id}", response_model=ChecklistItemResponse)
async def update_checklist_item(
    application_id: UUID,
    item_id: UUID,
    data: ChecklistItemUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update a checklist item."""
    await get_application_or_404(db, application_id, current_user.id)

    result = await db.execute(
        select(ApplicationChecklist).where(
            ApplicationChecklist.id == item_id,
            ApplicationChecklist.application_id == application_id
        )
    )
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Checklist item not found")

    old_completed = item.is_completed
    update_data = data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(item, field, value)

    # Handle completion
    if "is_completed" in update_data:
        if item.is_completed and not old_completed:
            item.completed_at = datetime.now(timezone.utc)
            item.completed_by = current_user.id
            await log_history(
                db, current_user.id, application_id,
                HistoryActionType.CHECKLIST_ITEM_TOGGLED, f"Checklist completed: {item.title}",
                description=f"Completed checklist item in {item.category.value}"
            )
        elif not item.is_completed and old_completed:
            item.completed_at = None
            item.completed_by = None
            await log_history(
                db, current_user.id, application_id,
                HistoryActionType.CHECKLIST_ITEM_TOGGLED, f"Checklist unchecked: {item.title}",
                description=f"Unchecked checklist item in {item.category.value}"
            )

    item.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(item)

    return item


@router.delete("/{application_id}/checklist/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_checklist_item(
    application_id: UUID,
    item_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete a checklist item."""
    await get_application_or_404(db, application_id, current_user.id)

    result = await db.execute(
        select(ApplicationChecklist).where(
            ApplicationChecklist.id == item_id,
            ApplicationChecklist.application_id == application_id
        )
    )
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Checklist item not found")

    await db.delete(item)
    await db.commit()


@router.post("/{application_id}/checklist/reorder", response_model=List[ChecklistItemResponse])
async def reorder_checklist(
    application_id: UUID,
    item_ids: List[UUID],
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Reorder checklist items."""
    await get_application_or_404(db, application_id, current_user.id)

    # Verify all items belong to this application
    result = await db.execute(
        select(ApplicationChecklist).where(
            ApplicationChecklist.application_id == application_id,
            ApplicationChecklist.id.in_(item_ids)
        )
    )
    items = {item.id: item for item in result.scalars().all()}

    if len(items) != len(item_ids):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Some items not found")

    for index, item_id in enumerate(item_ids):
        items[item_id].sort_order = index
        items[item_id].updated_at = datetime.now(timezone.utc)

    await db.commit()

    # Return updated list
    result = await db.execute(
        select(ApplicationChecklist)
        .where(ApplicationChecklist.application_id == application_id)
        .order_by(ApplicationChecklist.category, ApplicationChecklist.sort_order)
    )
    return result.scalars().all()


# =============================================================================
# HISTORY ENDPOINTS
# =============================================================================

@router.get("/{application_id}/history", response_model=List[HistoryResponse])
async def get_application_history(
    application_id: UUID,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    action_type: Optional[HistoryActionType] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get application history/versioning."""
    await get_application_or_404(db, application_id, current_user.id)

    query = select(ApplicationHistory).where(ApplicationHistory.application_id == application_id)

    if action_type:
        query = query.where(ApplicationHistory.action_type == action_type)

    query = query.order_by(ApplicationHistory.created_at.desc()).offset(offset).limit(limit)
    result = await db.execute(query)
    return result.scalars().all()


# =============================================================================
# ENHANCED APPLICATION DETAIL (All in one)
# =============================================================================

@router.get("/{application_id}/enhanced", response_model=EnhancedApplicationDetail)
async def get_enhanced_application(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get all enhanced application data in one request."""
    application = await get_application_or_404(db, application_id, current_user.id)

    # Fetch all related data
    research_result = await db.execute(
        select(CompanyResearch).where(CompanyResearch.application_id == application_id)
    )
    research = research_result.scalar_one_or_none()

    contacts_result = await db.execute(
        select(Contact).where(Contact.application_id == application_id).order_by(Contact.is_primary.desc(), Contact.created_at)
    )
    contacts = contacts_result.scalars().all()

    reminders_result = await db.execute(
        select(ApplicationReminder).where(ApplicationReminder.application_id == application_id).order_by(ApplicationReminder.due_date)
    )
    reminders = reminders_result.scalars().all()

    checklist_result = await db.execute(
        select(ApplicationChecklist).where(ApplicationChecklist.application_id == application_id).order_by(ApplicationChecklist.category, ApplicationChecklist.sort_order)
    )
    checklist = checklist_result.scalars().all()

    history_result = await db.execute(
        select(ApplicationHistory).where(ApplicationHistory.application_id == application_id).order_by(ApplicationHistory.created_at.desc()).limit(50)
    )
    history = history_result.scalars().all()

    return EnhancedApplicationDetail(
        application_id=application_id,
        company_research=research,
        contacts=contacts,
        reminders=reminders,
        checklist=checklist,
        history=history
    )