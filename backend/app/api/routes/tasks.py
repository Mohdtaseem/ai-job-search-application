"""Task status API routes for background job polling."""
from fastapi import APIRouter, Depends, HTTPException, status
from arq import ArqRedis
from arq.jobs import Job, JobStatus

from app.api.deps import get_db, get_current_active_user
from app.worker import get_redis_pool

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("/{job_id}")
async def get_task_status(
    job_id: str,
    current_user = Depends(get_current_active_user),
):
    """Get status of a background task."""
    redis: ArqRedis = await get_redis_pool()

    try:
        job = Job(job_id, redis=redis)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    status_map = {
        JobStatus.queued: "queued",
        JobStatus.deferred: "queued",
        JobStatus.in_progress: "started",
        JobStatus.complete: "finished",
        JobStatus.not_found: "failed",
    }

    job_status = await job.status()
    mapped_status = status_map.get(job_status, str(job_status))

    result = {
        "status": mapped_status,
        "job_id": job_id,
    }

    if mapped_status == "finished":
        try:
            job_result = await job.result()
            result["result"] = job_result
        except Exception as e:
            result["error"] = str(e)
    elif mapped_status == "failed":
        try:
            job_result = await job.result()
            if isinstance(job_result, Exception):
                result["error"] = str(job_result)
            else:
                result["error"] = str(job_result)
        except Exception as e:
            result["error"] = str(e)

    return result