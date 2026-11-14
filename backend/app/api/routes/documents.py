"""Documents API routes for AI document generation."""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID
from typing import Optional, List

from app.api.deps import get_db, get_current_active_user
from app.models.user import User
from app.models.profile import CandidateProfile
from app.models.job import Job, Application, GeneratedDocument
from app.schemas.job import GeneratedDocumentResponse
from app.services.document_service import DocumentService
from app.services.application_service import ApplicationService
from app.worker import (
    get_redis_pool,
    generate_cv_task,
    generate_cover_letter_task,
    generate_application_documents_task,
    generate_interview_prep_task,
)
import os

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("", response_model=List[GeneratedDocumentResponse])
async def list_documents(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    limit: int = Query(50, le=100),
    offset: int = Query(0, ge=0),
):
    """List generated documents for the current user."""
    result = await db.execute(
        select(GeneratedDocument)
        .where(GeneratedDocument.user_id == current_user.id)
        .order_by(GeneratedDocument.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    documents = result.scalars().all()
    return [GeneratedDocumentResponse.model_validate(doc) for doc in documents]


@router.post("/cv/{job_id}", response_model=dict)
async def generate_cv(
    job_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Generate tailored CV PDF for a job - enqueues background task."""
    # Verify profile and job exist
    profile_result = await db.execute(
        select(CandidateProfile).where(
            CandidateProfile.user_id == current_user.id,
            CandidateProfile.is_active == True,
        )
    )
    profile = profile_result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active profile not found")

    job_result = await db.execute(select(Job).where(Job.id == job_id))
    job = job_result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    # Enqueue background task
    redis = await get_redis_pool()
    job = await redis.enqueue_job(
        "generate_cv_task",
        str(job_id),
        str(current_user.id),
    )
    return {"status": "queued", "job_id": job.job_id}


@router.post("/cover-letter/{job_id}", response_model=dict)
async def generate_cover_letter(
    job_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Generate tailored cover letter PDF for a job - enqueues background task."""
    profile_result = await db.execute(
        select(CandidateProfile).where(
            CandidateProfile.user_id == current_user.id,
            CandidateProfile.is_active == True,
        )
    )
    profile = profile_result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active profile not found")

    job_result = await db.execute(select(Job).where(Job.id == job_id))
    job = job_result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    # Enqueue background task
    redis = await get_redis_pool()
    job = await redis.enqueue_job(
        "generate_cover_letter_task",
        str(job_id),
        str(current_user.id),
    )
    return {"status": "queued", "job_id": job.job_id}


@router.post("/application/bulk", response_model=dict)
async def generate_bulk_application_documents(
    job_ids: list[UUID],
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Generate CV and cover letter for multiple jobs - enqueues background tasks."""
    if not job_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No job IDs provided")
    if len(job_ids) > 20:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Maximum 20 jobs per bulk request")

    # Verify profile exists
    profile_result = await db.execute(
        select(CandidateProfile).where(
            CandidateProfile.user_id == current_user.id,
            CandidateProfile.is_active == True,
        )
    )
    profile = profile_result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active profile not found")

    # Verify all jobs exist
    job_result = await db.execute(select(Job).where(Job.id.in_(job_ids)))
    jobs = job_result.scalars().all()
    if len(jobs) != len(job_ids):
        found_ids = {j.id for j in jobs}
        missing_ids = [jid for jid in job_ids if jid not in found_ids]
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Jobs not found: {missing_ids}")

    # Enqueue background tasks for each job
    redis = await get_redis_pool()
    queued_jobs = []
    for job_id in job_ids:
        job = await redis.enqueue_job(
            "generate_application_documents_for_job_task",
            str(job_id),
            str(current_user.id),
        )
        queued_jobs.append({"job_id": job.job_id, "target_job_id": str(job_id)})

    return {"status": "queued", "jobs": queued_jobs, "count": len(queued_jobs)}


@router.post("/application/{application_id}", response_model=dict)
async def generate_application_documents(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Generate both CV and cover letter for an application - enqueues background task."""
    profile_result = await db.execute(
        select(CandidateProfile).where(
            CandidateProfile.user_id == current_user.id,
            CandidateProfile.is_active == True,
        )
    )
    profile = profile_result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active profile not found")

    app_result = await db.execute(
        select(Application).where(
            Application.id == application_id,
            Application.user_id == current_user.id,
        )
    )
    application = app_result.scalar_one_or_none()
    if not application:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")

    # Enqueue background task
    redis = await get_redis_pool()
    job = await redis.enqueue_job(
        "generate_application_documents_task",
        str(application_id),
        str(current_user.id),
    )
    return {"status": "queued", "job_id": job.job_id}


@router.post("/interview-prep/{job_id}", response_model=dict)
async def generate_interview_prep(
    job_id: UUID,
    stage: str = Query("initial", description="Interview stage: initial, technical, behavioral, final"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Generate interview preparation materials - enqueues background task."""
    profile_result = await db.execute(
        select(CandidateProfile).where(
            CandidateProfile.user_id == current_user.id,
            CandidateProfile.is_active == True,
        )
    )
    profile = profile_result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active profile not found")

    job_result = await db.execute(select(Job).where(Job.id == job_id))
    job = job_result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    # Enqueue background task
    redis = await get_redis_pool()
    job = await redis.enqueue_job(
        "generate_interview_prep_task",
        str(job_id),
        str(current_user.id),
        stage,
    )
    return {"status": "queued", "job_id": job.job_id}


@router.get("/{document_id}/download")
async def download_document(
    document_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    preview: bool = False,
):
    """Download or preview a generated document."""
    # Get document record and verify ownership
    doc_result = await db.execute(
        select(GeneratedDocument).where(
            GeneratedDocument.id == document_id,
            GeneratedDocument.user_id == current_user.id,
        )
    )
    document = doc_result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    # Resolve file path and verify it's within the uploads directory
    from app.core.config import get_settings
    import os

    settings = get_settings()
    uploads_root = os.path.realpath(settings.UPLOAD_DIR)
    file_path = os.path.realpath(document.file_path)

    # Security: prevent path traversal - ensure file is within uploads directory
    # Use commonpath for proper containment check (handles sibling-prefix and symlink escapes)
    try:
        common = os.path.commonpath([uploads_root, file_path])
    except ValueError:
        # Different drives on Windows, or other path mismatch
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid file path")

    if common != uploads_root:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid file path")

    # Check if file exists
    if not os.path.exists(file_path):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document file not found on disk")

    # Determine MIME type and filename based on document type
    if document.document_type == "interview_prep":
        media_type = "application/json"
        filename = f"{document.document_type}-{document.id}.json"
    else:
        # cv, cover_letter - PDF files
        media_type = "application/pdf"
        filename = f"{document.document_type}-{document.id}.pdf"

    # Return file with proper headers
    from fastapi.responses import FileResponse
    disposition = "inline" if preview else "attachment"
    return FileResponse(
        path=file_path,
        media_type=media_type,
        filename=filename,
        headers={
            "Content-Disposition": f'{disposition}; filename="{filename}"',
        },
    )


@router.get("/application/{application_id}")
async def get_application_documents(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get document URLs for an application (for preview in review modal)."""
    # Verify application ownership
    app_result = await db.execute(
        select(Application).where(
            Application.id == application_id,
            Application.user_id == current_user.id,
        )
    )
    application = app_result.scalar_one_or_none()

    if not application:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")

    # Get generated documents for this application
    docs_result = await db.execute(
        select(GeneratedDocument).where(
            GeneratedDocument.application_id == application_id,
            GeneratedDocument.user_id == current_user.id,
        )
    )
    documents = docs_result.scalars().all()

    # Build URL map for each document type
    cv_url = None
    cover_letter_url = None
    interview_prep_url = None

    for doc in documents:
        doc_url = f"/api/v1/documents/{doc.id}/download"
        if doc.document_type == "cv":
            cv_url = doc_url
        elif doc.document_type == "cover_letter":
            cover_letter_url = doc_url
        elif doc.document_type == "interview_prep":
            interview_prep_url = doc_url

    return {
        "cv_url": cv_url,
        "cover_letter_url": cover_letter_url,
        "interview_prep_url": interview_prep_url,
    }


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Delete a generated document and its associated file."""
    # Get document record and verify ownership
    doc_result = await db.execute(
        select(GeneratedDocument).where(
            GeneratedDocument.id == document_id,
            GeneratedDocument.user_id == current_user.id,
        )
    )
    document = doc_result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    # Check if document is referenced by other entities
    # We don't delete if it's referenced by an application (we keep the DB record but can delete the file)
    # For interview_prep, it's typically not linked to an application directly

    # Delete the associated file if it exists
    try:
        from app.core.config import get_settings
        settings = get_settings()
        uploads_root = os.path.realpath(settings.UPLOAD_DIR)

        # Delete main file
        if document.file_path:
            file_path = os.path.realpath(document.file_path)
            try:
                common = os.path.commonpath([uploads_root, file_path])
                if common == uploads_root and os.path.exists(file_path):
                    os.remove(file_path)
            except (ValueError, OSError):
                pass  # Ignore file deletion errors

        # Delete LaTeX source file if it exists
        if document.latex_source_path:
            latex_path = os.path.realpath(document.latex_source_path)
            try:
                common = os.path.commonpath([uploads_root, latex_path])
                if common == uploads_root and os.path.exists(latex_path):
                    os.remove(latex_path)
            except (ValueError, OSError):
                pass  # Ignore file deletion errors
    except Exception:
        pass  # Ignore any errors during file cleanup

    # Delete the database record
    await db.delete(document)
    await db.commit()

    return None