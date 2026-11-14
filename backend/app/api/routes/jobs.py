"""Jobs API routes."""
from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from uuid import UUID
from typing import Optional, List

from app.api.deps import get_db, get_current_active_user
from app.schemas.job import (
    JobCreate,
    JobUpdate,
    JobResponse,
    SavedJobCreate,
    SavedJobUpdate,
    SavedJobResponse,
    GeneratedDocumentResponse,
    JobRankRequest,
    JobScrapeRequest,
)
from app.models.user import User
from app.models.job import Job, SavedJob, Application, ApplicationStatus, GeneratedDocument
from app.models.profile import CandidateProfile
from app.services.job_service import JobService
from app.services.ai_integration import AIIntegrationService
from app.worker import get_redis_pool, scrape_job_task, rank_saved_job_task, rank_all_saved_jobs_task

router = APIRouter(prefix="/jobs", tags=["jobs"], redirect_slashes=False)


# Job CRUD (admin/internal use)
@router.post("", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
async def create_job(
    job_data: JobCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Create a job posting (internal/admin)."""
    job_service = JobService(db, current_user.id)
    job = await job_service.create_job(job_data)
    return JobResponse.model_validate(job)


@router.get("", response_model=List[JobResponse])
async def list_jobs(
    portal: Optional[str] = Query(None, description="Filter by portal"),
    query: Optional[str] = Query(None, description="Search query"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """List jobs with optional filtering."""
    job_service = JobService(db, current_user.id)
    jobs = await job_service.list_jobs(portal=portal, query=query, limit=limit, offset=offset)
    return [JobResponse.model_validate(j) for j in jobs]


# Saved Jobs (user's tracked jobs with AI ranking)
@router.post("/saved", response_model=SavedJobResponse, status_code=status.HTTP_201_CREATED)
async def save_job(
    saved_job_data: SavedJobCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Save a job for tracking and AI ranking."""
    job_service = JobService(db, current_user.id)
    try:
        saved_job = await job_service.save_job(saved_job_data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    return SavedJobResponse.model_validate(saved_job)


@router.post("/import/linkedin-saved", response_model=dict)
async def import_linkedin_saved_jobs(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Import the user's own LinkedIn Saved Jobs CSV export."""
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Upload the Saved Jobs CSV from your LinkedIn data archive.")
    content = await file.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="CSV is too large (maximum 5 MB).")
    from app.services.linkedin_import_service import parse_linkedin_saved_jobs_csv
    try:
        rows, skipped = parse_linkedin_saved_jobs_csv(content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    imported = 0
    for row in rows:
        title, company, url = row["title"], row["company"], row["url"]

        job_result = await db.execute(select(Job).where(Job.url == url))
        job = job_result.scalar_one_or_none()
        if not job:
            job = Job(
                url=url,
                title=title[:255],
                company=company[:255] or None,
                portal="linkedin",
                description=None,
                raw_data={"source": "linkedin_saved_jobs_export", "saved_date": row["saved_date"]},
            )
            db.add(job)
            await db.flush()
        else:
            job.portal = "linkedin"
            job.raw_data = {
                **(job.raw_data or {}),
                "source": "linkedin_saved_jobs_export",
                "saved_date": row["saved_date"],
            }

        saved_result = await db.execute(select(SavedJob).where(
            SavedJob.user_id == current_user.id,
            SavedJob.job_id == job.id,
        ))
        if saved_result.scalar_one_or_none():
            skipped += 1
            continue
        db.add(SavedJob(user_id=current_user.id, job_id=job.id, tags=["linkedin"]))
        imported += 1

    await db.commit()
    total_result = await db.execute(select(func.count(SavedJob.id)).where(SavedJob.user_id == current_user.id))
    linkedin_result = await db.execute(
        select(func.count(SavedJob.id)).join(Job, SavedJob.job_id == Job.id).where(
            SavedJob.user_id == current_user.id,
            Job.portal == "linkedin",
        )
    )
    total = total_result.scalar() or 0
    linkedin = linkedin_result.scalar() or 0
    return {
        "imported": imported,
        "skipped": skipped,
        "linkedin_jobs": linkedin,
        "total_saved_jobs": total,
        "linkedin_share_percent": round(linkedin * 100 / total, 1) if total else 0,
        "note": "LinkedIn job-page applications still need to be completed on LinkedIn; this import uses your own export and does not automate LinkedIn activity.",
    }


@router.get("/saved", response_model=List[SavedJobResponse])
async def get_saved_jobs(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    min_score: Optional[int] = Query(None, ge=0, le=100),
    is_viewed: Optional[bool] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get user's saved jobs ordered by AI ranking score."""
    job_service = JobService(db, current_user.id)
    saved_jobs = await job_service.get_saved_jobs(
        limit=limit, offset=offset, min_score=min_score, is_viewed=is_viewed
    )
    return [SavedJobResponse.model_validate(sj) for sj in saved_jobs]


@router.get("/saved/{saved_job_id}", response_model=SavedJobResponse)
async def get_saved_job(
    saved_job_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get a specific saved job."""
    job_service = JobService(db, current_user.id)
    saved_job = await job_service.get_saved_job(saved_job_id)

    if not saved_job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved job not found")

    return SavedJobResponse.model_validate(saved_job)


@router.patch("/saved/{saved_job_id}", response_model=SavedJobResponse)
async def update_saved_job(
    saved_job_id: UUID,
    update_data: SavedJobUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Update saved job (notes, tags, viewed status)."""
    job_service = JobService(db, current_user.id)
    saved_job = await job_service.update_saved_job(saved_job_id, update_data)

    if not saved_job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved job not found")

    return SavedJobResponse.model_validate(saved_job)


@router.delete("/saved/{saved_job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def unsave_job(
    saved_job_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Remove a saved job."""
    job_service = JobService(db, current_user.id)
    deleted = await job_service.unsave_job(saved_job_id)

    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved job not found")


# AI Ranking endpoints
@router.post("/saved/{saved_job_id}/rank", response_model=dict)
async def rank_saved_job(
    saved_job_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Trigger AI ranking for a saved job - enqueues background task."""
    # Verify profile exists first
    profile_result = await db.execute(
        select(CandidateProfile).where(
            CandidateProfile.user_id == current_user.id,
            CandidateProfile.is_active == True,
        )
    )
    profile = profile_result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active profile not found")

    # Enqueue background task
    redis = await get_redis_pool()
    job = await redis.enqueue_job(
        "rank_saved_job_task",
        str(saved_job_id),
        str(current_user.id),
    )
    return {"status": "queued", "job_id": job.job_id}


@router.post("/saved/rank-all", response_model=dict)
async def rank_all_saved_jobs(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Trigger AI ranking for all unranked saved jobs - enqueues background task."""
    profile_result = await db.execute(
        select(CandidateProfile).where(
            CandidateProfile.user_id == current_user.id,
            CandidateProfile.is_active == True,
        )
    )
    profile = profile_result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active profile not found")

    # Enqueue background task
    redis = await get_redis_pool()
    job = await redis.enqueue_job(
        "rank_all_saved_jobs_task",
        str(current_user.id),
    )
    return {"status": "queued", "job_id": job.job_id}


@router.get("/documents", response_model=List[GeneratedDocumentResponse])
async def get_all_documents(
    document_type: Optional[str] = Query(None, description="Filter by document type"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get all user's generated documents."""
    job_service = JobService(db, current_user.id)
    documents = await job_service.get_generated_documents(document_type=document_type)
    return [GeneratedDocumentResponse.model_validate(d) for d in documents]


@router.post("/scrape", response_model=dict)
async def scrape_job(
    scrape_request: JobScrapeRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Scrape a job from URL - enqueues background task."""
    # Enqueue background task for scraping
    redis = await get_redis_pool()
    job = await redis.enqueue_job(
        "scrape_job_task",
        str(scrape_request.url),
        str(current_user.id),
    )
    return {"status": "queued", "job_id": job.job_id}


# Job detail by ID (must be LAST to avoid catching other routes)
@router.get("/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get a job by ID."""
    job_service = JobService(db, current_user.id)
    job = await job_service.get_job(job_id)

    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    return JobResponse.model_validate(job)
