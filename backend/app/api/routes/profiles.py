"""Profile API routes."""
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID
import os
import uuid as uuid_lib
from pathlib import Path

from app.api.deps import get_db, get_current_active_user
from app.schemas.profile import (
    ProfileCreate,
    ProfileUpdate,
    ProfileResponse,
    ResumeUploadResponse,
    ResumeListResponse,
    ResumeResponse,
)
from app.models.user import User
from app.models.profile import CandidateProfile, Resume
from app.services.profile_service import ProfileService
from app.services.resume_parser import ResumeParserService
from app.worker import get_redis_pool, parse_resume_task, create_profile_from_resume_task

router = APIRouter(prefix="/profiles", tags=["profiles"])


@router.post("", response_model=ProfileResponse, status_code=status.HTTP_201_CREATED)
async def create_profile(
    profile_data: ProfileCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Create a new candidate profile."""
    profile_service = ProfileService(db, current_user.id)
    try:
        profile = await profile_service.create_profile(profile_data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    return ProfileResponse.model_validate(profile)


@router.get("", response_model=ProfileResponse)
async def get_profile(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get current user's active profile."""
    profile_service = ProfileService(db, current_user.id)
    profile = await profile_service.get_profile()

    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found")

    return ProfileResponse.model_validate(profile)


@router.patch("", response_model=ProfileResponse)
async def update_profile(
    profile_data: ProfileUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Update current user's profile."""
    profile_service = ProfileService(db, current_user.id)
    profile = await profile_service.update_profile(profile_data)

    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found")

    return ProfileResponse.model_validate(profile)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_profile(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Deactivate current user's profile."""
    profile_service = ProfileService(db, current_user.id)
    deleted = await profile_service.delete_profile()

    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found")


# Resume endpoints
@router.post("/resumes", response_model=ResumeUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Upload a resume file (PDF, DOCX, TXT)."""
    # Validate file type
    allowed_types = ["application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "text/plain"]
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File type not supported. Use PDF, DOCX, or TXT.",
        )

    # Validate file size (max 10MB)
    max_size = 10 * 1024 * 1024
    content = await file.read()
    if len(content) > max_size:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File too large (max 10MB)")

    # Save file
    upload_dir = Path("uploads/resumes") / str(current_user.id)
    upload_dir.mkdir(parents=True, exist_ok=True)

    file_ext = Path(file.filename).suffix
    filename = f"{uuid_lib.uuid4().hex}{file_ext}"
    file_path = upload_dir / filename

    with open(file_path, "wb") as f:
        f.write(content)

    # Save to database
    profile_service = ProfileService(db, current_user.id)
    resume = await profile_service.save_resume(
        filename=filename,
        original_filename=file.filename,
        file_path=str(file_path),
        file_size=len(content),
        content_type=file.content_type,
    )

    return ResumeUploadResponse(
        id=resume.id,
        original_filename=resume.original_filename,
        file_size=resume.file_size,
        content_type=resume.content_type,
        is_processed=resume.is_processed,
        created_at=resume.created_at,
    )


@router.get("/resumes", response_model=ResumeListResponse)
async def list_resumes(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """List all uploaded resumes."""
    profile_service = ProfileService(db, current_user.id)
    resumes = await profile_service.get_resumes()

    return ResumeListResponse(
        resumes=[ResumeResponse.model_validate(r) for r in resumes]
    )


@router.get("/resumes/{resume_id}", response_model=ResumeResponse)
async def get_resume(
    resume_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get a specific resume."""
    profile_service = ProfileService(db, current_user.id)
    resume = await profile_service.get_resume(resume_id)

    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")

    return ResumeResponse.model_validate(resume)


@router.delete("/resumes/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_resume(
    resume_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Delete a resume."""
    profile_service = ProfileService(db, current_user.id)
    deleted = await profile_service.delete_resume(resume_id)

    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")


# Resume parsing endpoints
@router.post("/resumes/{resume_id}/parse", response_model=dict)
async def parse_resume(
    resume_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Parse a resume file and extract structured profile data using AI - enqueues background task."""
    # Verify resume exists
    from sqlalchemy import select
    result = await db.execute(
        select(Resume).where(
            Resume.id == resume_id,
            Resume.user_id == current_user.id,
        )
    )
    resume = result.scalar_one_or_none()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")

    # Enqueue background task
    redis = await get_redis_pool()
    job = await redis.enqueue_job(
        "parse_resume_task",
        str(resume_id),
        str(current_user.id),
    )
    return {"status": "queued", "job_id": job.job_id}


@router.post("/resumes/{resume_id}/create-profile", response_model=dict)
async def create_profile_from_resume(
    resume_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Create a candidate profile from a parsed resume - enqueues background task."""
    # Verify resume exists
    from sqlalchemy import select
    result = await db.execute(
        select(Resume).where(
            Resume.id == resume_id,
            Resume.user_id == current_user.id,
        )
    )
    resume = result.scalar_one_or_none()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")

    # Enqueue background task
    redis = await get_redis_pool()
    job = await redis.enqueue_job(
        "create_profile_from_resume_task",
        str(resume_id),
        str(current_user.id),
    )
    return {"status": "queued", "job_id": job.job_id}