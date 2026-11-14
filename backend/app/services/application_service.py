"""Application service for managing job applications and workflow."""
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from uuid import UUID

from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job import Job, SavedJob, Application, ApplicationStatus, GeneratedDocument
from app.models.profile import CandidateProfile
from app.schemas.job import ApplicationCreate, ApplicationUpdate
from app.services.ai_integration import AIIntegrationService
from app.services.document_service import DocumentService


class ApplicationService:
    """High-level service for application workflow: save job -> rank -> apply -> generate docs."""

    def __init__(self, db: AsyncSession, user_id: UUID):
        self.db = db
        self.user_id = user_id
        self.ai_integration = AIIntegrationService(db, user_id)
        self.document_service = DocumentService(db, user_id)

    async def save_and_rank_job(
        self,
        job_url: str,
        profile: CandidateProfile,
        notes: Optional[str] = None,
        tags: Optional[List[str]] = None,
    ) -> SavedJob:
        """Scrape job from URL, save it, and rank against profile."""
        # Scrape job
        job = await self.ai_integration.scrape_job_from_url(job_url)
        if not job:
            raise ValueError("Failed to scrape job from URL")

        # Save job
        from app.schemas.job import SavedJobCreate
        saved_job_data = SavedJobCreate(
            job_id=job.id,
            notes=notes,
            tags=tags or [],
        )
        saved_job = await self._create_saved_job(saved_job_data)

        # Rank against profile
        ranked_job = await self.ai_integration.rank_saved_job(saved_job.id, profile)
        return ranked_job or saved_job

    async def save_job_manually(
        self,
        job_id: UUID,
        profile: CandidateProfile,
        notes: Optional[str] = None,
        tags: Optional[List[str]] = None,
    ) -> SavedJob:
        """Save an existing job and rank it."""
        from app.schemas.job import SavedJobCreate
        saved_job_data = SavedJobCreate(
            job_id=job_id,
            notes=notes,
            tags=tags or [],
        )
        saved_job = await self._create_saved_job(saved_job_data)
        ranked_job = await self.ai_integration.rank_saved_job(saved_job.id, profile)
        return ranked_job or saved_job

    async def _create_saved_job(self, saved_job_data) -> SavedJob:
        """Create saved job with duplicate check."""
        result = await self.db.execute(
            select(SavedJob).where(
                SavedJob.user_id == self.user_id,
                SavedJob.job_id == saved_job_data.job_id,
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            raise ValueError("Job already saved")

        saved_job = SavedJob(
            user_id=self.user_id,
            **saved_job_data.model_dump(),
        )
        self.db.add(saved_job)
        await self.db.commit()
        await self.db.refresh(saved_job)
        return saved_job

    async def apply_to_job(
        self,
        job_id: UUID,
        profile: CandidateProfile,
        cover_letter_text: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> Application:
        """Create application with generated documents."""
        # Check if already applied
        result = await self.db.execute(
            select(Application).where(
                Application.user_id == self.user_id,
                Application.job_id == job_id,
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            raise ValueError("Already applied to this job")

        # Create application
        application = Application(
            user_id=self.user_id,
            job_id=job_id,
            cover_letter_text=cover_letter_text,
            notes=notes,
            status=ApplicationStatus.DRAFT,
        )
        self.db.add(application)
        await self.db.commit()
        await self.db.refresh(application)

        # Generate documents in background (for now sync)
        try:
            docs = await self.document_service.generate_application_documents(application.id, profile)
            application.status = ApplicationStatus.READY_TO_SEND
            await self.db.commit()
        except Exception as e:
            application.status = ApplicationStatus.DRAFT
            application.notes = (application.notes or "") + f"\nDocument generation failed: {str(e)}"
            await self.db.commit()

        return application

    async def submit_application(self, application_id: UUID) -> Optional[Dict[str, Any]]:
        """Submit through a provider only after the user confirms in the review UI.

        The first confirmation prepares CV and cover letter documents. A later
        confirmation uses the configured portal provider. Unsupported portals
        remain drafts and return a manual application link; they are never marked
        submitted until a provider confirms success.
        """
        result = await self.db.execute(
            select(Application).where(
                Application.id == application_id,
                Application.user_id == self.user_id,
            )
        )
        application = result.scalar_one_or_none()
        if not application:
            return None
        if application.status == ApplicationStatus.SUBMITTED:
            return {"status": "submitted", "message": "This application is already marked as submitted.", "application": application}

        profile_result = await self.db.execute(
            select(CandidateProfile).where(
                CandidateProfile.user_id == self.user_id,
                CandidateProfile.is_active == True,
            )
        )
        profile = profile_result.scalar_one_or_none()
        if not profile:
            return {"status": "failed", "message": "Create a candidate profile before submitting."}

        job_result = await self.db.execute(select(Job).where(Job.id == application.job_id))
        job = job_result.scalar_one_or_none()
        if not job:
            return {"status": "failed", "message": "The job posting could not be found."}

        docs_result = await self.db.execute(
            select(GeneratedDocument).where(
                GeneratedDocument.application_id == application_id,
                GeneratedDocument.user_id == self.user_id,
            )
        )
        documents = list(docs_result.scalars().all())
        cv_doc = next((doc for doc in documents if doc.document_type == "cv"), None)
        cover_letter_doc = next((doc for doc in documents if doc.document_type == "cover_letter"), None)

        if not cv_doc or not cover_letter_doc:
            return {
                "status": "needs_documents",
                "message": "Generate and review your tailored CV and cover letter before submitting.",
                "application": application,
            }

        from app.services.auto_apply_service import AutoApplyService

        auto_apply_service = AutoApplyService(self.db, self.user_id)
        try:
            settings = await auto_apply_service.get_or_create_settings()
            submission = await auto_apply_service._submit_application(
                job,
                profile,
                application,
                cv_doc.id,
                cover_letter_doc.id,
                settings,
            )

            if submission.success:
                application.status = ApplicationStatus.SUBMITTED
                application.submitted_at = datetime.now(timezone.utc)
                application.notes = (application.notes or "") + "\nSubmitted through the configured application provider."
                await self.db.commit()
                await self.db.refresh(application)
                return {"status": "submitted", "message": "The application portal confirmed submission.", "application": application}

            if submission.requires_user_action:
                application.status = ApplicationStatus.DRAFT
                application.notes = (application.notes or "") + f"\nManual application required: {submission.error_message}"
                await self.db.commit()
                return {
                    "status": "manual_required",
                    "message": submission.error_message or "This portal requires you to apply manually.",
                    "job_url": submission.portal_url or job.url,
                    "application": application,
                }

            application.status = ApplicationStatus.DRAFT
            await self.db.commit()
            return {
                "status": "failed",
                "message": submission.error_message or "The application portal did not confirm submission.",
                "application": application,
            }
        finally:
            await auto_apply_service.close()

    async def get_application_with_details(self, application_id: UUID) -> Optional[Dict[str, Any]]:
        """Get application with job, documents, and ranking details."""
        result = await self.db.execute(
            select(Application).where(
                Application.id == application_id,
                Application.user_id == self.user_id,
            )
        )
        application = result.scalar_one_or_none()
        if not application:
            return None

        # Get job
        job_result = await self.db.execute(select(Job).where(Job.id == application.job_id))
        job = job_result.scalar_one_or_none()

        # Get documents
        docs_result = await self.db.execute(
            select(GeneratedDocument).where(
                GeneratedDocument.application_id == application_id,
                GeneratedDocument.user_id == self.user_id,
            )
        )
        documents = list(docs_result.scalars().all())

        return {
            "application": application,
            "job": job,
            "documents": documents,
        }

    async def list_applications(
        self,
        limit: int = 50,
        offset: int = 0,
        status: Optional[ApplicationStatus] = None,
    ) -> List[Application]:
        stmt = (
            select(Application)
            .where(Application.user_id == self.user_id)
            .order_by(desc(Application.applied_at))
            .offset(offset)
            .limit(limit)
        )

        if status:
            stmt = stmt.where(Application.status == status)

        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_saved_jobs_ranked(
        self,
        limit: int = 50,
        offset: int = 0,
        min_score: Optional[int] = None,
    ) -> List[SavedJob]:
        """Get saved jobs ordered by AI ranking score."""
        stmt = (
            select(SavedJob)
            .where(SavedJob.user_id == self.user_id)
            .order_by(desc(SavedJob.overall_score).nullslast())
            .offset(offset)
            .limit(limit)
        )

        if min_score is not None:
            stmt = stmt.where(SavedJob.overall_score >= min_score)

        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def rank_all_saved_jobs(self, profile: CandidateProfile) -> int:
        """Trigger ranking of all unranked saved jobs."""
        return await self.ai_integration.rank_all_saved_jobs(profile)

    async def get_interview_prep(self, application_id: UUID, stage: str = "initial") -> Optional[Dict[str, Any]]:
        """Get interview prep materials for an application."""
        result = await self.db.execute(
            select(Application).where(
                Application.id == application_id,
                Application.user_id == self.user_id,
            )
        )
        application = result.scalar_one_or_none()
        if not application:
            return None

        job_result = await self.db.execute(select(Job).where(Job.id == application.job_id))
        job = job_result.scalar_one_or_none()
        if not job:
            return None

        profile_result = await self.db.execute(
            select(CandidateProfile).where(
                CandidateProfile.user_id == self.user_id,
                CandidateProfile.is_active == True,
            )
        )
        profile = profile_result.scalar_one_or_none()
        if not profile:
            return None

        return await self.ai_integration.prepare_interview(job, profile, stage)

    async def close(self):
        await self.ai_integration.close()
        await self.document_service.close()
