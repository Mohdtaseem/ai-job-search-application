"""ARQ background worker for long-running tasks."""
import asyncio
import logging
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Optional

import arq
from arq import create_pool
from arq.connections import RedisSettings
from arq.cron import cron
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.database import Base


class SensitiveDataFilter(logging.Filter):
    """Filter to redact sensitive data from log messages."""

    # Patterns to redact: API keys in URLs, authorization headers, etc.
    SENSITIVE_PATTERNS = [
        # SerpAPI key in query params: api_key=xxx
        (re.compile(r"(api_key=)[^&\s]+"), r"\1***REDACTED***"),
        # Generic key=value patterns for common sensitive params
        (re.compile(r"(key|token|secret|password|auth)=[^&\s]+"), r"\1=***REDACTED***"),
        # Authorization headers
        (re.compile(r'(Authorization:\s*)Bearer\s+\S+'), r"\1Bearer ***REDACTED***"),
        # URLs with query parameters containing sensitive data
        (re.compile(r'(https?://[^\s?]+)\?[^"\s]*api_key=[^"\s&]+'), r"\1?api_key=***REDACTED***"),
    ]

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            msg = record.msg
            for pattern, replacement in self.SENSITIVE_PATTERNS:
                msg = pattern.sub(replacement, msg)
            record.msg = msg

        if record.args:
            new_args = []
            for arg in record.args:
                if isinstance(arg, str):
                    for pattern, replacement in self.SENSITIVE_PATTERNS:
                        arg = pattern.sub(replacement, arg)
                new_args.append(arg)
            record.args = tuple(new_args)

        return True


# Configure logging with sensitive data filtering
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

# Apply sensitive data filter to root logger and httpx logger
sensitive_filter = SensitiveDataFilter()
logging.getLogger().addFilter(sensitive_filter)
logging.getLogger("httpx").addFilter(sensitive_filter)
logging.getLogger("httpcore").addFilter(sensitive_filter)

# Reduce httpx/httpcore log level to WARNING to avoid logging request/response details
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

logger = logging.getLogger("worker")
settings = get_settings()

# Redis connection
redis_pool: Optional[arq.ArqRedis] = None


async def get_redis_pool() -> arq.ArqRedis:
    """Get or create Redis connection pool."""
    global redis_pool
    if redis_pool is None:
        redis_pool = await create_pool(RedisSettings.from_dsn(settings.REDIS_URL))
    return redis_pool


async def close_redis_pool():
    """Close Redis connection pool."""
    global redis_pool
    if redis_pool:
        await redis_pool.close(close_connection_pool=True)
        redis_pool = None


# Database setup for worker
def get_worker_db_session():
    """Create database session for worker."""
    engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    return async_session()


# Background Tasks
async def scrape_job_task(ctx: dict, url: str, user_id: str) -> dict:
    """Background task to scrape a job from URL."""
    from uuid import UUID
    from app.models.job import Job
    from app.services.ai_integration import AIIntegrationService
    from app.services.profile_service import ProfileService
    from sqlalchemy import select

    logger.info(f"Starting job scrape for URL: {url}")
    db = get_worker_db_session()
    try:
        ai_integration = AIIntegrationService(db, UUID(user_id))
        job = await ai_integration.scrape_job_from_url(url)
        if job:
            return {"status": "success", "job_id": str(job.id), "title": job.title}
        else:
            return {"status": "error", "message": "Failed to scrape job"}
    except Exception as e:
        logger.error(f"Job scrape failed: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        await db.close()
        await ai_integration.close()


async def rank_saved_job_task(ctx: dict, saved_job_id: str, user_id: str) -> dict:
    """Background task to rank a saved job against user profile."""
    from uuid import UUID
    from app.models.profile import CandidateProfile
    from app.services.ai_integration import AIIntegrationService
    from sqlalchemy import select

    logger.info(f"Starting rank for saved job: {saved_job_id}")
    db = get_worker_db_session()
    try:
        ai_integration = AIIntegrationService(db, UUID(user_id))
        profile_result = await db.execute(
            select(CandidateProfile).where(
                CandidateProfile.user_id == UUID(user_id),
                CandidateProfile.is_active == True,
            )
        )
        profile = profile_result.scalar_one_or_none()
        if not profile:
            return {"status": "error", "message": "Active profile not found"}

        ranked_job = await ai_integration.rank_saved_job(UUID(saved_job_id), profile)
        if ranked_job:
            result = {"status": "success", "saved_job_id": str(ranked_job.id), "score": ranked_job.overall_score}

            # If auto-apply is enabled, enqueue auto-apply task for this job
            try:
                from app.services.auto_apply_service import AutoApplyService
                auto_apply_service = AutoApplyService(db, UUID(user_id))
                settings = await auto_apply_service.get_or_create_settings()

                if settings.auto_apply_enabled:
                    from arq import create_pool
                    from arq.connections import RedisSettings
                    from app.core.config import get_settings
                    settings_config = get_settings()
                    redis = await create_pool(RedisSettings.from_dsn(settings_config.REDIS_URL))
                    await redis.enqueue_job("process_auto_apply_task", user_id, [str(ranked_job.job_id)])
                    await redis.close()
                    logger.info(f"Enqueued auto-apply task for user {user_id} with job {ranked_job.job_id}")
            except Exception as e:
                logger.warning(f"Failed to enqueue auto-apply task: {e}")

            return result
        else:
            return {"status": "error", "message": "Saved job not found"}
    except Exception as e:
        logger.error(f"Job ranking failed: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        await db.close()
        await ai_integration.close()


async def rank_all_saved_jobs_task(ctx: dict, user_id: str) -> dict:
    """Background task to rank all unranked saved jobs for a user."""
    from uuid import UUID
    from app.models.profile import CandidateProfile
    from app.services.ai_integration import AIIntegrationService
    from sqlalchemy import select

    logger.info(f"Starting rank all for user: {user_id}")
    db = get_worker_db_session()
    ai_integration = None
    try:
        ai_integration = AIIntegrationService(db, UUID(user_id))
        profile_result = await db.execute(
            select(CandidateProfile).where(
                CandidateProfile.user_id == UUID(user_id),
                CandidateProfile.is_active == True,
            )
        )
        profile = profile_result.scalar_one_or_none()
        if not profile:
            logger.warning(f"Rank all: Active profile not found for user {user_id}")
            return {"status": "error", "message": "Active profile not found"}

        ranked_count = await ai_integration.rank_all_saved_jobs(profile)

        # If auto-apply is enabled and jobs were ranked, enqueue auto-apply task
        result = {"status": "success", "ranked_count": ranked_count}

        if ranked_count > 0:
            try:
                from app.services.auto_apply_service import AutoApplyService
                auto_apply_service = AutoApplyService(db, UUID(user_id))
                settings = await auto_apply_service.get_or_create_settings()

                if settings.auto_apply_enabled:
                    # Get the newly ranked job IDs
                    from app.models.job import SavedJob
                    saved_jobs_result = await db.execute(
                        select(SavedJob.job_id)
                        .where(
                            SavedJob.user_id == UUID(user_id),
                            SavedJob.overall_score.is_not(None)
                        )
                        .order_by(SavedJob.created_at.desc())
                        .limit(ranked_count)
                    )
                    new_job_ids = [str(jid) for jid, in saved_jobs_result.all()]

                    if new_job_ids:
                        from arq import create_pool
                        from arq.connections import RedisSettings
                        from app.core.config import get_settings
                        settings_config = get_settings()
                        redis = await create_pool(RedisSettings.from_dsn(settings_config.REDIS_URL))
                        await redis.enqueue_job("process_auto_apply_task", user_id, new_job_ids)
                        await redis.close()
                        logger.info(f"Enqueued auto-apply task for user {user_id} with {len(new_job_ids)} jobs")
            except Exception as e:
                logger.warning(f"Failed to enqueue auto-apply task: {e}")

        logger.info(f"Rank all completed for user {user_id}: {ranked_count} jobs ranked")
        return result
    except Exception as e:
        logger.error(f"Rank all failed for user {user_id}: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}
    finally:
        await db.close()
        if ai_integration:
            await ai_integration.close()


async def generate_cv_task(ctx: dict, job_id: str, user_id: str) -> dict:
    """Background task to generate CV PDF."""
    from uuid import UUID
    from app.models.profile import CandidateProfile
    from app.services.document_service import DocumentService
    from sqlalchemy import select

    logger.info(f"Starting CV generation for job: {job_id}")
    db = get_worker_db_session()
    document_service = None
    try:
        profile_result = await db.execute(
            select(CandidateProfile).where(
                CandidateProfile.user_id == UUID(user_id),
                CandidateProfile.is_active == True,
            )
        )
        profile = profile_result.scalar_one_or_none()
        if not profile:
            return {"status": "error", "message": "Active profile not found"}

        document_service = DocumentService(db, UUID(user_id))
        doc = await document_service.generate_cv_pdf(UUID(job_id), profile)
        return {"status": "success", "document_id": str(doc.id), "file_path": doc.file_path}
    except Exception as e:
        logger.error(f"CV generation failed: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        await db.close()
        if document_service:
            await document_service.close()


async def generate_cover_letter_task(ctx: dict, job_id: str, user_id: str) -> dict:
    """Background task to generate cover letter PDF."""
    from uuid import UUID
    from app.models.profile import CandidateProfile
    from app.services.document_service import DocumentService
    from sqlalchemy import select

    logger.info(f"Starting cover letter generation for job: {job_id}")
    db = get_worker_db_session()
    document_service = None
    try:
        profile_result = await db.execute(
            select(CandidateProfile).where(
                CandidateProfile.user_id == UUID(user_id),
                CandidateProfile.is_active == True,
            )
        )
        profile = profile_result.scalar_one_or_none()
        if not profile:
            return {"status": "error", "message": "Active profile not found"}

        document_service = DocumentService(db, UUID(user_id))
        doc = await document_service.generate_cover_letter_pdf(UUID(job_id), profile)
        return {"status": "success", "document_id": str(doc.id), "file_path": doc.file_path}
    except Exception as e:
        logger.error(f"Cover letter generation failed: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        await db.close()
        if document_service:
            await document_service.close()


async def generate_application_documents_task(ctx: dict, application_id: str, user_id: str) -> dict:
    """Background task to generate both CV and cover letter for an application."""
    from uuid import UUID
    from app.models.profile import CandidateProfile
    from app.services.document_service import DocumentService
    from sqlalchemy import select

    logger.info(f"Starting application documents generation for application: {application_id}")
    db = get_worker_db_session()
    document_service = None
    try:
        profile_result = await db.execute(
            select(CandidateProfile).where(
                CandidateProfile.user_id == UUID(user_id),
                CandidateProfile.is_active == True,
            )
        )
        profile = profile_result.scalar_one_or_none()
        if not profile:
            return {"status": "error", "message": "Active profile not found"}

        document_service = DocumentService(db, UUID(user_id))
        docs = await document_service.generate_application_documents(UUID(application_id), profile)
        return {
            "status": "success",
            "cv_document_id": str(docs["cv"].id),
            "cl_document_id": str(docs["cover_letter"].id),
        }
    except Exception as e:
        logger.error(f"Application documents generation failed: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        await db.close()
        if document_service:
            await document_service.close()


async def generate_interview_prep_task(ctx: dict, job_id: str, user_id: str, stage: str = "initial") -> dict:
    """Background task to generate interview preparation materials."""
    from uuid import UUID
    from app.models.profile import CandidateProfile
    from app.services.document_service import DocumentService
    from sqlalchemy import select

    logger.info(f"Starting interview prep generation for job: {job_id}")
    db = get_worker_db_session()
    document_service = None
    try:
        profile_result = await db.execute(
            select(CandidateProfile).where(
                CandidateProfile.user_id == UUID(user_id),
                CandidateProfile.is_active == True,
            )
        )
        profile = profile_result.scalar_one_or_none()
        if not profile:
            return {"status": "error", "message": "Active profile not found"}

        document_service = DocumentService(db, UUID(user_id))
        doc = await document_service.generate_interview_prep(UUID(job_id), profile, stage)
        return {"status": "success", "document_id": str(doc.id), "file_path": doc.file_path}
    except Exception as e:
        logger.error(f"Interview prep generation failed: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        await db.close()
        if document_service:
            await document_service.close()


async def generate_application_documents_for_job_task(ctx: dict, job_id: str, user_id: str) -> dict:
    """Background task to generate both CV and cover letter for a job (without application)."""
    from uuid import UUID
    from app.models.profile import CandidateProfile
    from app.services.document_service import DocumentService
    from sqlalchemy import select

    logger.info(f"Starting application documents generation for job: {job_id}")
    db = get_worker_db_session()
    document_service = None
    try:
        profile_result = await db.execute(
            select(CandidateProfile).where(
                CandidateProfile.user_id == UUID(user_id),
                CandidateProfile.is_active == True,
            )
        )
        profile = profile_result.scalar_one_or_none()
        if not profile:
            return {"status": "error", "message": "Active profile not found"}

        document_service = DocumentService(db, UUID(user_id))
        cv_doc = await document_service.generate_cv_pdf(UUID(job_id), profile)
        cl_doc = await document_service.generate_cover_letter_pdf(UUID(job_id), profile)
        return {
            "status": "success",
            "cv_document_id": str(cv_doc.id),
            "cl_document_id": str(cl_doc.id),
        }
    except Exception as e:
        logger.error(f"Application documents generation failed: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        await db.close()
        if document_service:
            await document_service.close()


async def parse_resume_task(ctx: dict, resume_id: str, user_id: str) -> dict:
    """Background task to parse a resume file."""
    from uuid import UUID
    from app.services.resume_parser import ResumeParserService
    from sqlalchemy import select
    from app.models.profile import Resume
    from app.worker import get_redis_pool

    logger.info(f"Starting resume parsing for resume: {resume_id}, user: {user_id}")
    db = get_worker_db_session()
    try:
        parser = ResumeParserService(db, UUID(user_id))
        profile_data = await parser.parse_resume(UUID(resume_id))
        if profile_data is None:
            logger.error(f"Resume parsing returned no profile data for resume: {resume_id}")
            return {"status": "error", "message": "Failed to parse resume - no profile data extracted"}

        # Store parsed profile data in the Resume record
        result = await db.execute(
            select(Resume).where(
                Resume.id == UUID(resume_id),
                Resume.user_id == UUID(user_id),
            )
        )
        resume = result.scalar_one_or_none()
        if resume:
            resume.parsed_profile_data = profile_data
            await db.commit()
            logger.info(f"Stored parsed profile data for resume: {resume_id}")
        else:
            logger.error(f"Resume not found after parsing: {resume_id}")
            return {"status": "error", "message": "Resume not found after parsing"}

        # Chain to create_profile_from_resume_task
        try:
            redis = await get_redis_pool()
            job = await redis.enqueue_job(
                "create_profile_from_resume_task",
                str(resume_id),
                str(user_id),
            )
            logger.info(f"Successfully enqueued create_profile_from_resume_task for resume {resume_id}, job_id: {job.job_id}")
        except Exception as e:
            logger.error(f"Failed to enqueue create_profile_from_resume_task for resume {resume_id}: {e}", exc_info=True)
            # Return error so the task is marked as failed - this ensures the chain is not broken silently
            return {"status": "error", "message": f"Failed to enqueue profile creation task: {e}"}

        return {
            "status": "success",
            "profile_data": profile_data,
            "next_task": "create_profile_from_resume_task",
            "next_job_id": job.job_id,
        }
    except Exception as e:
        logger.error(f"Resume parsing failed for resume {resume_id}: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}
    finally:
        await db.close()
        await parser.close()


async def create_profile_from_resume_task(ctx: dict, resume_id: str, user_id: str) -> dict:
    """Background task to create a profile from a parsed resume."""
    from uuid import UUID
    from app.models.profile import CandidateProfile, Resume
    from app.services.profile_service import ProfileService
    from sqlalchemy import select

    logger.info(f"Starting profile creation from resume: {resume_id}, user: {user_id}")
    db = get_worker_db_session()
    try:
        # Get the resume with parsed data
        result = await db.execute(
            select(Resume).where(
                Resume.id == UUID(resume_id),
                Resume.user_id == UUID(user_id),
            )
        )
        resume = result.scalar_one_or_none()
        if not resume:
            logger.error(f"Resume not found for profile creation: {resume_id}, user: {user_id}")
            return {"status": "error", "message": "Resume not found"}

        profile_data = resume.parsed_profile_data
        if not profile_data:
            logger.error(f"No parsed profile data found for resume: {resume_id}")
            return {"status": "error", "message": "No parsed profile data found. Run parse first."}

        logger.info(f"Found parsed profile data for resume {resume_id}, creating/updating profile")

        # Convert to ProfileCreate schema
        from app.schemas.profile import ProfileCreate
        profile_create = ProfileCreate(**profile_data)

        # Create or update profile (merge with existing)
        profile_service = ProfileService(db, UUID(user_id))
        profile = await profile_service.upsert_profile(profile_create)

        if profile:
            logger.info(f"Successfully created/updated profile {profile.id} from resume {resume_id} for user {user_id}")
            return {"status": "success", "profile_id": str(profile.id), "user_id": str(user_id)}
        else:
            logger.error(f"Failed to create profile from resume {resume_id} for user {user_id}")
            return {"status": "error", "message": "Failed to create profile"}
    except Exception as e:
        logger.error(f"Profile creation from resume failed for resume {resume_id}, user {user_id}: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}
    finally:
        await db.close()


async def discover_jobs_task(ctx: dict, user_id: str) -> dict:
    """Background task to run automated job discovery for a user."""
    from uuid import UUID
    from app.services.job_discovery import JobDiscoveryService

    logger.info(f"Starting automated job discovery for user: {user_id}")
    db = get_worker_db_session()
    try:
        service = JobDiscoveryService(db, UUID(user_id))
        result = await service.run_discovery()

        # Rank the relevant jobs before returning them to the user. If the user
        # opted into auto-apply, the ranking task then hands eligible jobs on.
        saved_job_ids = result.get("saved_job_ids", [])
        if saved_job_ids:
            try:
                from uuid import UUID
                from app.models.profile import CandidateProfile
                from sqlalchemy import select
                from app.services.ai_integration import AIIntegrationService
                from app.services.auto_apply_service import AutoApplyService
                user_uuid = UUID(user_id)
                profile_result = await db.execute(
                    select(CandidateProfile).where(
                        CandidateProfile.user_id == user_uuid,
                        CandidateProfile.is_active == True,
                    )
                )
                profile = profile_result.scalar_one_or_none()
                if profile:
                    ai_integration = AIIntegrationService(db, user_uuid)
                    ranked_count = await ai_integration.rank_all_saved_jobs(
                        profile,
                        [UUID(job_id) for job_id in saved_job_ids],
                    )
                    result["ranked_count"] = ranked_count
                    await ai_integration.close()

                if profile:
                    auto_apply_service = AutoApplyService(db, user_uuid)
                    auto_settings = await auto_apply_service.get_or_create_settings()
                    if auto_settings.auto_apply_enabled and ranked_count:
                        from app.models.job import SavedJob
                        saved_jobs_result = await db.execute(
                            select(SavedJob.job_id).where(
                                SavedJob.user_id == user_uuid,
                                SavedJob.job_id.in_([UUID(job_id) for job_id in saved_job_ids]),
                                SavedJob.overall_score.is_not(None),
                            )
                        )
                        ranked_job_ids = [str(job_id) for job_id, in saved_jobs_result.all()]
                        if ranked_job_ids:
                            redis = await create_pool(RedisSettings.from_dsn(get_settings().REDIS_URL))
                            await redis.enqueue_job("process_auto_apply_task", user_id, ranked_job_ids)
                            await redis.close()
                            logger.info(
                                "Enqueued auto-apply for %s newly discovered jobs for user %s",
                                len(ranked_job_ids), user_id,
                            )
            except Exception as e:
                logger.warning("Failed to rank/queue newly discovered jobs for %s: %s", user_id, e)

        return {"status": "success", **result}
    except Exception as e:
        logger.error(f"Job discovery failed: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        await db.close()


async def process_auto_apply_task(ctx: dict, user_id: str, job_ids: list[str]) -> dict:
    """Background task to process auto-apply for newly discovered jobs."""
    from uuid import UUID
    from app.services.auto_apply_service import AutoApplyService

    logger.info(f"Starting auto-apply processing for user: {user_id} with {len(job_ids)} jobs")
    db = get_worker_db_session()
    try:
        service = AutoApplyService(db, UUID(user_id))
        # Convert string IDs to UUIDs
        uuid_job_ids = [UUID(jid) for jid in job_ids]
        result = await service.process_newly_discovered_jobs(uuid_job_ids)
        return {"status": "success", **result}
    except Exception as e:
        logger.error(f"Auto-apply processing failed: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        await db.close()
        await service.close()


async def cleanup_old_tasks(ctx: dict):
    """Cron job to clean up old completed tasks."""
    logger.info("Running cleanup of old tasks")
    # Implementation would go here
    pass


async def run_job_discovery_for_all_users(ctx: dict):
    """Queue profile discovery for all users with auto-apply enabled."""
    logger.info("Running scheduled job discovery for all users")
    from uuid import UUID
    from app.models.auto_apply import UserAutoApplySettings
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
    from sqlalchemy.orm import sessionmaker
    from app.core.config import get_settings
    from app.core.database import Base

    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as db:
        try:
            # Find all users with auto-apply enabled
            result = await db.execute(
                select(UserAutoApplySettings.user_id).where(
                    UserAutoApplySettings.auto_apply_enabled == True
                )
            )
            user_ids = [row[0] for row in result.all()]

            logger.info(f"Found {len(user_ids)} users with auto-apply enabled")

            redis = await create_pool(RedisSettings.from_dsn(settings.REDIS_URL))
            try:
                for user_id in user_ids:
                    try:
                        await redis.enqueue_job("discover_jobs_task", str(user_id))
                        logger.info("Queued scheduled profile discovery for user %s", user_id)
                    except Exception as e:
                        logger.error("Could not queue discovery for user %s: %s", user_id, e)
            finally:
                await redis.close()
        finally:
            await engine.dispose()


async def rank_unranked_jobs_for_all_users(ctx: dict):
    """Cron job to rank unranked saved jobs for all users."""
    logger.info("Running scheduled ranking for all users")
    from uuid import UUID
    from app.models.profile import CandidateProfile
    from app.services.ai_integration import AIIntegrationService
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
    from sqlalchemy.orm import sessionmaker
    from app.core.config import get_settings
    from app.core.database import Base

    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as db:
        try:
            # Find all users with active profiles and unranked saved jobs
            result = await db.execute(
                select(CandidateProfile.user_id).where(
                    CandidateProfile.is_active == True
                )
            )
            user_ids = [row[0] for row in result.all()]

            logger.info(f"Found {len(user_ids)} users with active profiles")

            for user_id in user_ids:
                try:
                    ai_integration = AIIntegrationService(db, user_id)
                    profile_result = await db.execute(
                        select(CandidateProfile).where(
                            CandidateProfile.user_id == user_id,
                            CandidateProfile.is_active == True,
                        )
                    )
                    profile = profile_result.scalar_one_or_none()
                    if not profile:
                        continue

                    ranked_count = await ai_integration.rank_all_saved_jobs(profile)
                    logger.info(f"Ranked {ranked_count} jobs for user {user_id}")

                    # If jobs were ranked and auto-apply is enabled, enqueue auto-apply task
                    if ranked_count > 0:
                        from app.services.auto_apply_service import AutoApplyService
                        auto_apply_service = AutoApplyService(db, user_id)
                        auto_settings = await auto_apply_service.get_or_create_settings()

                        if auto_settings.auto_apply_enabled:
                            from app.models.job import SavedJob
                            saved_jobs_result = await db.execute(
                                select(SavedJob.job_id)
                                .where(
                                    SavedJob.user_id == user_id,
                                    SavedJob.overall_score.is_not(None)
                                )
                                .order_by(SavedJob.created_at.desc())
                                .limit(ranked_count)
                            )
                            new_job_ids = [str(jid) for jid, in saved_jobs_result.all()]

                            if new_job_ids:
                                redis = await create_pool(RedisSettings.from_dsn(settings.REDIS_URL))
                                await redis.enqueue_job("process_auto_apply_task", str(user_id), new_job_ids)
                                await redis.close()
                                logger.info(f"Enqueued auto-apply task for user {user_id} with {len(new_job_ids)} jobs")
                except Exception as e:
                    logger.error(f"Ranking failed for user {user_id}: {e}")
        finally:
            await engine.dispose()


async def process_ready_auto_apply_for_all_users(ctx: dict):
    """Cron job to process auto-apply for users with applications ready to submit."""
    logger.info("Running scheduled auto-apply processing for all users")
    from uuid import UUID
    from app.models.auto_apply import UserAutoApplySettings, AutoApplyLog, AutoApplyStatus
    from app.services.auto_apply_service import AutoApplyService
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
    from sqlalchemy.orm import sessionmaker
    from app.core.config import get_settings

    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as db:
        try:
            # Find all users with auto-apply enabled
            result = await db.execute(
                select(UserAutoApplySettings.user_id).where(
                    UserAutoApplySettings.auto_apply_enabled == True
                )
            )
            user_ids = [row[0] for row in result.all()]

            logger.info(f"Found {len(user_ids)} users with auto-apply enabled")

            for user_id in user_ids:
                try:
                    # Check for prepared applications ready to submit
                    from app.services.auto_apply_service import AutoApplyService
                    service = AutoApplyService(db, user_id)
                    prepared = await service.get_prepared_applications()

                    if prepared:
                        # Filter for applications ready to submit (awaiting_user_review with user confirmation)
                        ready_job_ids = [
                            str(app.job_id) for app in prepared
                            if app.status == AutoApplyStatus.AWAITING_USER_REVIEW
                        ]

                        if ready_job_ids:
                            logger.info(f"User {user_id} has {len(ready_job_ids)} applications ready for auto-apply")
                            # Note: Actual submission requires explicit user confirmation via API
                            # This cron just logs and could send notifications
                except Exception as e:
                    logger.error(f"Auto-apply check failed for user {user_id}: {e}")
        finally:
            await engine.dispose()


async def startup(ctx: dict):
    """Worker startup hook."""
    logger.info("Worker starting up")
    # Initialize any resources here


async def shutdown(ctx: dict):
    """Worker shutdown hook."""
    logger.info("Worker shutting down")
    await close_redis_pool()


# Worker settings
class WorkerSettings:
    functions = [
        scrape_job_task,
        rank_saved_job_task,
        rank_all_saved_jobs_task,
        generate_cv_task,
        generate_cover_letter_task,
        generate_application_documents_task,
        generate_application_documents_for_job_task,
        generate_interview_prep_task,
        parse_resume_task,
        create_profile_from_resume_task,
        discover_jobs_task,
        process_auto_apply_task,
    ]
    redis_settings = RedisSettings.from_dsn(settings.REDIS_URL)
    cron_jobs = [
        # Clean up old tasks daily at 3 AM
        cron(cleanup_old_tasks, hour=3, minute=0),
        # Run job discovery every 6 hours for users with auto-apply enabled (0, 6, 12, 18)
        cron(run_job_discovery_for_all_users, minute=0, hour=[0, 6, 12, 18]),
        # Rank unranked jobs every 4 hours (0, 4, 8, 12, 16, 20)
        cron(rank_unranked_jobs_for_all_users, minute=0, hour=[0, 4, 8, 12, 16, 20]),
        # Check for ready auto-apply applications every 15 minutes (0, 15, 30, 45)
        cron(process_ready_auto_apply_for_all_users, minute=[0, 15, 30, 45]),
    ]
    on_startup = startup
    on_shutdown = shutdown
    # Increase timeout for long-running tasks (bulk ranking with rate limiting)
    job_timeout = 600  # 10 minutes


# For running the worker directly
if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent.parent))

    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    # Run worker
    from arq.worker import Worker
    worker = Worker(WorkerSettings())
    asyncio.run(worker.async_run())
