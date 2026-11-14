"""Auto-Apply API routes."""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, and_, delete
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

from app.api.deps import get_db, get_current_active_user
from app.models.user import User
from app.models.job import SavedJob
from app.models.auto_apply import (
    AutoApplyLog,
    UserAutoApplySettings,
    AutoApplyStatus
)
from app.schemas.auto_apply import (
    AutoApplySettingsResponse,
    AutoApplySettingsUpdate,
    AutoApplyLogResponse,
    AutoApplyStatsResponse,
)
from app.services.auto_apply_service import AutoApplyService

router = APIRouter(prefix="/auto-apply", tags=["auto-apply"])


class ProcessJobsRequest(BaseModel):
    job_ids: List[UUID] = Field(..., min_length=1, max_length=100)


@router.get("/settings", response_model=AutoApplySettingsResponse)
async def get_auto_apply_settings(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get current user's auto-apply settings."""
    service = AutoApplyService(db, current_user.id)
    settings = await service.get_or_create_settings()
    return AutoApplySettingsResponse.model_validate(settings)


@router.patch("/settings", response_model=AutoApplySettingsResponse)
async def update_auto_apply_settings(
    updates: AutoApplySettingsUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Update auto-apply settings."""
    service = AutoApplyService(db, current_user.id)
    update_values = updates.model_dump(exclude_unset=True)
    current = await service.get_or_create_settings()
    enabling = update_values.get("auto_apply_enabled") is True and not current.auto_apply_enabled

    if enabling:
        from app.services.job_discovery import JobDiscoveryService
        discovery = JobDiscoveryService(db, current_user.id)
        try:
            await discovery.ensure_profile_search_source()
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
        except RuntimeError as exc:
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    settings = await service.update_settings(update_values)
    if enabling:
        try:
            redis = await get_redis_pool()
            await redis.enqueue_job("discover_jobs_task", str(current_user.id))
        except Exception as exc:
            await service.update_settings({"auto_apply_enabled": False})
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Auto-apply could not start job discovery. Please try again.",
            ) from exc
    return AutoApplySettingsResponse.model_validate(settings)


@router.get("/logs", response_model=List[AutoApplyLogResponse])
async def get_auto_apply_logs(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: Optional[AutoApplyStatus] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get auto-apply processing logs."""
    service = AutoApplyService(db, current_user.id)
    logs = await service.get_auto_apply_logs(limit=limit, offset=offset, status=status)
    return [AutoApplyLogResponse.model_validate(log) for log in logs]


@router.get("/stats", response_model=AutoApplyStatsResponse)
async def get_auto_apply_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get auto-apply statistics."""
    from datetime import datetime, timezone, timedelta
    from sqlalchemy import func, and_

    now = datetime.now(timezone.utc)
    day_ago = now - timedelta(days=1)
    week_ago = now - timedelta(weeks=1)
    month_ago = now - timedelta(days=30)

    # Total counts by status
    status_counts = await db.execute(
        select(AutoApplyLog.status, func.count(AutoApplyLog.id))
        .where(AutoApplyLog.user_id == current_user.id)
        .group_by(AutoApplyLog.status)
    )
    by_status = {status.value: count for status, count in status_counts.all()}

    # Daily/weekly/monthly counts
    daily = await db.execute(
        select(func.count(AutoApplyLog.id)).where(
            and_(
                AutoApplyLog.user_id == current_user.id,
                AutoApplyLog.created_at >= day_ago,
                AutoApplyLog.status.in_([AutoApplyStatus.SUBMITTED, AutoApplyStatus.MANUAL_ACTION_REQUIRED])
            )
        )
    )

    weekly = await db.execute(
        select(func.count(AutoApplyLog.id)).where(
            and_(
                AutoApplyLog.user_id == current_user.id,
                AutoApplyLog.created_at >= week_ago,
                AutoApplyLog.status.in_([AutoApplyStatus.SUBMITTED, AutoApplyStatus.MANUAL_ACTION_REQUIRED])
            )
        )
    )

    monthly = await db.execute(
        select(func.count(AutoApplyLog.id)).where(
            and_(
                AutoApplyLog.user_id == current_user.id,
                AutoApplyLog.created_at >= month_ago,
                AutoApplyLog.status.in_([AutoApplyStatus.SUBMITTED, AutoApplyStatus.MANUAL_ACTION_REQUIRED])
            )
        )
    )

    # Success rate
    total_completed = await db.execute(
        select(func.count(AutoApplyLog.id)).where(
            and_(
                AutoApplyLog.user_id == current_user.id,
                AutoApplyLog.status.in_([
                    AutoApplyStatus.SUBMITTED,
                    AutoApplyStatus.MANUAL_ACTION_REQUIRED,
                    AutoApplyStatus.FAILED,
                    AutoApplyStatus.SKIPPED
                ])
            )
        )
    )
    successful = await db.execute(
        select(func.count(AutoApplyLog.id)).where(
            and_(
                AutoApplyLog.user_id == current_user.id,
                AutoApplyLog.status == AutoApplyStatus.SUBMITTED
            )
        )
    )

    total = total_completed.scalar() or 0
    success = successful.scalar() or 0
    success_rate = (success / total * 100) if total > 0 else 0

    return AutoApplyStatsResponse(
        by_status=by_status,
        daily_count=daily.scalar() or 0,
        weekly_count=weekly.scalar() or 0,
        monthly_count=monthly.scalar() or 0,
        total_processed=total,
        successful_submissions=success,
        success_rate=round(success_rate, 2),
    )


@router.post("/logs/{log_id}/retry", response_model=dict)
async def retry_auto_apply_log(
    log_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Retry a failed auto-apply attempt."""
    service = AutoApplyService(db, current_user.id)
    result = await service.retry_failed_job(log_id)
    return result


@router.get("/prepared", response_model=List[Dict[str, Any]])
async def get_prepared_applications(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get applications that are prepared and awaiting user review."""
    service = AutoApplyService(db, current_user.id)
    prepared = await service.get_prepared_applications()
    return prepared


@router.post("/logs/{log_id}/confirm-submit", response_model=dict)
async def confirm_and_submit(
    log_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """User confirms submission for a prepared application."""
    service = AutoApplyService(db, current_user.id)
    result = await service.confirm_and_submit(log_id)
    return result


@router.post("/process-job", response_model=dict)
async def process_single_job(
    job_data: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Process a single job through the auto-apply pipeline."""
    job_id = job_data.get("job_id")
    if not job_id:
        return {"status": "error", "message": "job_id is required"}

    service = AutoApplyService(db, current_user.id)
    settings = await service.get_or_create_settings()

    if not settings.auto_apply_enabled:
        return {"status": "error", "message": "Auto-apply is disabled"}

    # Delete any existing log for this job to allow reprocessing
    from app.models.auto_apply import AutoApplyLog
    from sqlalchemy import delete
    await db.execute(
        delete(AutoApplyLog).where(
            and_(
                AutoApplyLog.user_id == current_user.id,
                AutoApplyLog.job_id == UUID(job_id)
            )
        )
    )
    await db.commit()

    # Process the job
    result = await service._process_single_job(UUID(job_id), settings)

    return {"status": "queued", "result": result}


@router.post("/process-jobs", response_model=dict)
async def process_selected_jobs(
    request: ProcessJobsRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Queue selected saved jobs for ranking and opt-in auto-apply."""
    service = AutoApplyService(db, current_user.id)
    settings = await service.get_or_create_settings()
    if not settings.auto_apply_enabled:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Enable auto-apply before queueing automatic applications.",
        )

    job_ids = list(dict.fromkeys(request.job_ids))
    result = await db.execute(
        select(SavedJob).where(
            SavedJob.user_id == current_user.id,
            SavedJob.job_id.in_(job_ids),
        )
    )
    saved_jobs = list(result.scalars().all())
    if len(saved_jobs) != len(job_ids):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or more selected jobs are not saved to this account.",
        )

    # Keep the worker import local so this route does not create an import cycle
    # while still using the same Redis connection setup as the other APIs.
    from app.worker import get_redis_pool

    try:
        redis = await get_redis_pool()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Auto-apply queue is unavailable right now. Please try again shortly.",
        ) from exc
    unranked = [saved_job for saved_job in saved_jobs if saved_job.overall_score is None]
    ranked_job_ids = [
        str(saved_job.job_id) for saved_job in saved_jobs if saved_job.overall_score is not None
    ]
    try:
        for saved_job in unranked:
            await redis.enqueue_job("rank_saved_job_task", str(saved_job.id), str(current_user.id))
        if ranked_job_ids:
            await redis.enqueue_job("process_auto_apply_task", str(current_user.id), ranked_job_ids)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not add these jobs to the auto-apply queue. Please try again shortly.",
        ) from exc

    return {
        "status": "queued",
        "selected": len(job_ids),
        "ranking_queued": len(unranked),
        "auto_apply_queued": len(ranked_job_ids),
    }


@router.get("/application/{application_id}", response_model=AutoApplyLogResponse)
async def get_auto_apply_log_for_application(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get auto-apply log for a specific application."""
    from sqlalchemy.orm import joinedload
    from app.models.job import Job
    from app.models.auto_apply import AutoApplyLog

    result = await db.execute(
        select(AutoApplyLog)
        .options(joinedload(AutoApplyLog.job))
        .where(
            AutoApplyLog.user_id == current_user.id,
            AutoApplyLog.application_id == application_id
        )
    )
    log = result.unique().scalar_one_or_none()

    if not log:
        raise HTTPException(status_code=404, detail="Auto-apply log not found for this application")

    return AutoApplyLogResponse.model_validate(log)
