"""Job Source API routes for automated job discovery."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID
from typing import List

from app.api.deps import get_db, get_current_active_user
from app.models.user import User
from app.models.job import JobSource
from app.schemas.job import JobSourceCreate, JobSourceUpdate, JobSourceResponse
from app.services.job_discovery import JobDiscoveryService, SerpAPIError
from app.worker import get_redis_pool

router = APIRouter(prefix="/job-sources", tags=["job-sources"])


@router.get("", response_model=List[JobSourceResponse])
async def list_job_sources(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """List all job sources for the current user."""
    result = await db.execute(
        select(JobSource).where(JobSource.user_id == current_user.id)
    )
    return list(result.scalars().all())


@router.post("", response_model=JobSourceResponse, status_code=status.HTTP_201_CREATED)
async def create_job_source(
    source_data: JobSourceCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Create a new job source."""
    source = JobSource(
        user_id=current_user.id,
        **source_data.model_dump(),
    )
    db.add(source)
    await db.commit()
    await db.refresh(source)
    return source


@router.get("/{source_id}", response_model=JobSourceResponse)
async def get_job_source(
    source_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get a specific job source."""
    result = await db.execute(
        select(JobSource).where(
            JobSource.id == source_id,
            JobSource.user_id == current_user.id,
        )
    )
    source = result.scalar_one_or_none()
    if not source:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job source not found")
    return source


@router.patch("/{source_id}", response_model=JobSourceResponse)
async def update_job_source(
    source_id: UUID,
    source_data: JobSourceUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Update a job source."""
    result = await db.execute(
        select(JobSource).where(
            JobSource.id == source_id,
            JobSource.user_id == current_user.id,
        )
    )
    source = result.scalar_one_or_none()
    if not source:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job source not found")

    update_data = source_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(source, field, value)

    await db.commit()
    await db.refresh(source)
    return source


@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job_source(
    source_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Delete a job source."""
    result = await db.execute(
        select(JobSource).where(
            JobSource.id == source_id,
            JobSource.user_id == current_user.id,
        )
    )
    source = result.scalar_one_or_none()
    if not source:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job source not found")

    await db.delete(source)
    await db.commit()


@router.post("/{source_id}/discover", response_model=dict)
async def trigger_discovery(
    source_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Manually trigger job discovery for a specific source."""
    result = await db.execute(
        select(JobSource).where(
            JobSource.id == source_id,
            JobSource.user_id == current_user.id,
        )
    )
    source = result.scalar_one_or_none()
    if not source:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job source not found")

    # Run discovery for this source
    service = JobDiscoveryService(db, current_user.id)
    warning = None

    try:
        jobs = await service.discover_jobs_from_source(source)
    except SerpAPIError as e:
        # Return meaningful warning instead of silently returning zero jobs
        if e.error_type == "authentication":
            warning = "SerpAPI authentication failed. Please check SERPAPI_KEY configuration."
        elif e.error_type == "rate_limit":
            warning = "SerpAPI rate limit exceeded. Please try again later."
        elif e.error_type == "bad_request":
            warning = f"SerpAPI request error: {e}. Check search query and parameters."
        elif e.error_type == "timeout":
            warning = "SerpAPI request timed out. Please try again."
        else:
            warning = f"SerpAPI error: {e}"
        jobs = []

    # Auto-save relevant jobs using the two-stage relevance pipeline
    profile = await service.ai_integration.get_user_profile()
    saved_count = 0
    if profile:
        for job in jobs:
            should_save, details = await service._should_auto_save(job, profile)
            if should_save:
                if await service._save_job_if_new(job):
                    saved_count += 1
    else:
        if not warning:
            warning = (
                "No active candidate profile found. Jobs were discovered but not auto-saved. "
                "Create a profile at POST /api/v1/profiles to enable relevance-based auto-save."
            )

    return {
        "status": "completed",
        "jobs_discovered": len(jobs),
        "jobs_saved": saved_count,
        "warning": warning,
    }


@router.post("/discover-all", response_model=dict)
async def trigger_discovery_all(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Manually trigger job discovery for all active sources."""
    service = JobDiscoveryService(db, current_user.id)
    result = await service.run_discovery()
    return result


@router.post("/discover-all/background", response_model=dict)
async def trigger_discovery_all_background(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Enqueue background job for automated job discovery."""
    redis = await get_redis_pool()
    job = await redis.enqueue_job(
        "discover_jobs_task",
        str(current_user.id),
    )
    return {"status": "queued", "job_id": job.job_id}


@router.post("/discover-for-profile", response_model=dict)
async def discover_for_profile(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Queue Google Jobs and LinkedIn discovery using shared server configuration."""
    service = JobDiscoveryService(db, current_user.id)
    try:
        _, source_created = await service.ensure_profile_search_source()
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    redis = await get_redis_pool()
    job = await redis.enqueue_job("discover_jobs_task", str(current_user.id))
    return {
        "status": "queued",
        "job_id": job.job_id,
        "source_created": source_created,
        "sources": ["Google Jobs", "LinkedIn Jobs"],
    }
