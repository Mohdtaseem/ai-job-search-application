"""Dashboard API routes for statistics."""
from fastapi import APIRouter, Depends
from sqlalchemy import select, func, case
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from app.api.deps import get_db, get_current_active_user
from app.models.user import User
from app.models.job import SavedJob, Application, ApplicationStatus, GeneratedDocument
from pydantic import BaseModel


router = APIRouter(prefix="/dashboard", tags=["dashboard"])


class DashboardStats(BaseModel):
    """Dashboard statistics response."""
    saved_jobs: int
    applications: int
    documents: int
    avg_match_score: int
    applications_by_status: dict[str, int]


@router.get("/stats", response_model=DashboardStats)
async def get_dashboard_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Get dashboard statistics for the authenticated user.

    Returns:
    - saved_jobs: Total count of saved jobs
    - applications: Total count of applications
    - documents: Total count of generated documents
    - avg_match_score: Average match score of saved jobs with scores
    - applications_by_status: Count of applications grouped by status
    """
    user_id = current_user.id

    # Count saved jobs
    saved_jobs_result = await db.execute(
        select(func.count(SavedJob.id)).where(SavedJob.user_id == user_id)
    )
    saved_jobs = saved_jobs_result.scalar() or 0

    # Count applications
    applications_result = await db.execute(
        select(func.count(Application.id)).where(Application.user_id == user_id)
    )
    applications = applications_result.scalar() or 0

    # Count documents
    documents_result = await db.execute(
        select(func.count(GeneratedDocument.id)).where(GeneratedDocument.user_id == user_id)
    )
    documents = documents_result.scalar() or 0

    # Calculate average match score from saved jobs with scores
    avg_score_result = await db.execute(
        select(func.avg(SavedJob.overall_score)).where(
            SavedJob.user_id == user_id,
            SavedJob.overall_score.is_not(None)
        )
    )
    avg_score = avg_score_result.scalar()
    avg_match_score = round(avg_score) if avg_score is not None else 0

    # Get applications by status
    status_results = await db.execute(
        select(Application.status, func.count(Application.id))
        .where(Application.user_id == user_id)
        .group_by(Application.status)
    )
    applications_by_status = {status.value: count for status, count in status_results.all()}

    # Ensure all statuses are present with 0 as default
    all_statuses = [s.value for s in ApplicationStatus]
    for status in all_statuses:
        if status not in applications_by_status:
            applications_by_status[status] = 0

    return DashboardStats(
        saved_jobs=saved_jobs,
        applications=applications,
        documents=documents,
        avg_match_score=avg_match_score,
        applications_by_status=applications_by_status,
    )