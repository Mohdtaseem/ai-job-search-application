"""API package."""
from fastapi import APIRouter

from app.api.routes import auth, profiles, applications, jobs, documents, tasks, job_sources, auto_apply, applications_enhanced, dashboard

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(profiles.router)
api_router.include_router(applications.router)
api_router.include_router(jobs.router)
api_router.include_router(documents.router)
api_router.include_router(tasks.router)
api_router.include_router(job_sources.router)
api_router.include_router(auto_apply.router)
api_router.include_router(applications_enhanced.router)
api_router.include_router(dashboard.router)