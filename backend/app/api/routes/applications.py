"""Applications API routes."""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID
from typing import Optional, List

from app.api.deps import get_db, get_current_active_user
from app.schemas.job import (
    ApplicationCreate,
    ApplicationUpdate,
    ApplicationResponse,
    GeneratedDocumentResponse,
)
from app.models.user import User
from app.models.job import Job, Application, ApplicationStatus, GeneratedDocument
from app.models.profile import CandidateProfile
from app.services.job_service import JobService
from app.services.application_service import ApplicationService

router = APIRouter(prefix="/jobs/applications", tags=["applications"])


@router.post("", response_model=ApplicationResponse, status_code=status.HTTP_201_CREATED)
async def create_application(
    app_data: ApplicationCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Apply to a job."""
    job_service = JobService(db, current_user.id)
    try:
        application = await job_service.create_application(app_data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    return ApplicationResponse.model_validate(application)


@router.get("", response_model=List[ApplicationResponse])
async def list_applications(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: Optional[ApplicationStatus] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """List user's applications."""
    job_service = JobService(db, current_user.id)
    applications = await job_service.get_applications(limit=limit, offset=offset, status=status)
    return [ApplicationResponse.model_validate(a) for a in applications]


@router.get("/{application_id}", response_model=ApplicationResponse)
async def get_application(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get a specific application."""
    job_service = JobService(db, current_user.id)
    application = await job_service.get_application(application_id)

    if not application:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")

    return ApplicationResponse.model_validate(application)


@router.patch("/{application_id}", response_model=dict)
async def update_application(
    application_id: UUID,
    update_data: ApplicationUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Update application status/notes."""
    job_service = JobService(db, current_user.id)
    previous = await job_service.get_application(application_id)
    was_submitted = bool(previous and previous.status == ApplicationStatus.SUBMITTED)
    application = await job_service.update_application(application_id, update_data)

    if not application:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")

    response = ApplicationResponse.model_validate(application).model_dump(mode="json")
    if (previous and not was_submitted
            and application.status == ApplicationStatus.SUBMITTED):
        from app.services.notification_service import notify_application_submitted
        response["email_notification_sent"] = await notify_application_submitted(current_user, application)
    return response


@router.post("/{application_id}/submit", response_model=dict)
async def submit_application(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Prepare documents or submit through a provider after user confirmation."""
    job_service = JobService(db, current_user.id)
    previous = await job_service.get_application(application_id)
    was_submitted = bool(previous and previous.status == ApplicationStatus.SUBMITTED)
    app_service = ApplicationService(db, current_user.id)
    result = await app_service.submit_application(application_id)

    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")

    response = dict(result)
    if response.get("application") is not None:
        if response.get("status") == "submitted" and previous and not was_submitted:
            from app.services.notification_service import notify_application_submitted
            response["email_notification_sent"] = await notify_application_submitted(
                current_user, response["application"]
            )
        response["application"] = ApplicationResponse.model_validate(response["application"])
    return response


# Generated Documents for applications
@router.get("/{application_id}/documents", response_model=List[GeneratedDocumentResponse])
async def get_application_documents(
    application_id: UUID,
    document_type: Optional[str] = Query(None, description="Filter by document type"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get generated documents for an application."""
    job_service = JobService(db, current_user.id)
    documents = await job_service.get_generated_documents(application_id=application_id, document_type=document_type)
    return [GeneratedDocumentResponse.model_validate(d) for d in documents]
