"""Job service integrating with database and existing AI services."""
from datetime import datetime
from typing import Optional, List
from uuid import UUID

from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job import Job, SavedJob, Application, ApplicationStatus, GeneratedDocument
from app.schemas.job import JobCreate, SavedJobCreate, SavedJobUpdate, ApplicationCreate, ApplicationUpdate, JobRankRequest


class JobService:
    def __init__(self, db: AsyncSession, user_id: UUID):
        self.db = db
        self.user_id = user_id

    # Job CRUD
    async def create_job(self, job_data: JobCreate) -> Job:
        values = job_data.model_dump()
        # Pydantic's HttpUrl is not directly adaptable by psycopg.
        values["url"] = str(values["url"])
        job = Job(**values)
        self.db.add(job)
        await self.db.commit()
        await self.db.refresh(job)
        return job

    async def get_job(self, job_id: UUID) -> Optional[Job]:
        result = await self.db.execute(select(Job).where(Job.id == job_id))
        return result.scalar_one_or_none()

    async def get_job_by_url(self, url: str) -> Optional[Job]:
        result = await self.db.execute(select(Job).where(Job.url == url))
        return result.scalar_one_or_none()

    async def list_jobs(
        self,
        portal: Optional[str] = None,
        query: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Job]:
        stmt = select(Job).order_by(desc(Job.scraped_at)).offset(offset).limit(limit)

        if portal:
            stmt = stmt.where(Job.portal == portal)

        if query:
            # Simple text search - in production use full-text search
            stmt = stmt.where(
                Job.title.ilike(f"%{query}%") |
                Job.company.ilike(f"%{query}%") |
                Job.description.ilike(f"%{query}%")
            )

        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    # Saved Jobs (user-specific job tracking with AI ranking)
    async def save_job(self, saved_job_data: SavedJobCreate) -> SavedJob:
        # Check if already saved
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

    async def get_saved_jobs(
        self,
        limit: int = 50,
        offset: int = 0,
        min_score: Optional[int] = None,
        is_viewed: Optional[bool] = None,
    ) -> List[SavedJob]:
        stmt = (
            select(SavedJob)
            .where(SavedJob.user_id == self.user_id)
            .order_by(desc(SavedJob.overall_score).nullslast())
            .offset(offset)
            .limit(limit)
        )

        if min_score is not None:
            stmt = stmt.where(SavedJob.overall_score >= min_score)

        if is_viewed is not None:
            stmt = stmt.where(SavedJob.is_viewed == is_viewed)

        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_saved_job(self, saved_job_id: UUID) -> Optional[SavedJob]:
        result = await self.db.execute(
            select(SavedJob).where(
                SavedJob.id == saved_job_id,
                SavedJob.user_id == self.user_id,
            )
        )
        return result.scalar_one_or_none()

    async def update_saved_job(self, saved_job_id: UUID, update_data: SavedJobUpdate) -> Optional[SavedJob]:
        result = await self.db.execute(
            select(SavedJob).where(
                SavedJob.id == saved_job_id,
                SavedJob.user_id == self.user_id,
            )
        )
        saved_job = result.scalar_one_or_none()
        if not saved_job:
            return None

        for field, value in update_data.model_dump(exclude_unset=True).items():
            setattr(saved_job, field, value)

        await self.db.commit()
        await self.db.refresh(saved_job)
        return saved_job

    async def unsave_job(self, saved_job_id: UUID) -> bool:
        result = await self.db.execute(
            select(SavedJob).where(
                SavedJob.id == saved_job_id,
                SavedJob.user_id == self.user_id,
            )
        )
        saved_job = result.scalar_one_or_none()
        if not saved_job:
            return False

        await self.db.delete(saved_job)
        await self.db.commit()
        return True

    # Applications
    async def create_application(self, app_data: ApplicationCreate) -> Application:
        # Check if already applied
        result = await self.db.execute(
            select(Application).where(
                Application.user_id == self.user_id,
                Application.job_id == app_data.job_id,
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            raise ValueError("Already applied to this job")

        application = Application(
            user_id=self.user_id,
            **app_data.model_dump(),
        )
        self.db.add(application)
        await self.db.commit()
        await self.db.refresh(application)
        return application

    async def get_applications(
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

    async def get_application(self, application_id: UUID) -> Optional[Application]:
        result = await self.db.execute(
            select(Application).where(
                Application.id == application_id,
                Application.user_id == self.user_id,
            )
        )
        return result.scalar_one_or_none()

    async def update_application(self, application_id: UUID, update_data: ApplicationUpdate) -> Optional[Application]:
        result = await self.db.execute(
            select(Application).where(
                Application.id == application_id,
                Application.user_id == self.user_id,
            )
        )
        application = result.scalar_one_or_none()
        if not application:
            return None

        for field, value in update_data.model_dump(exclude_unset=True).items():
            setattr(application, field, value)

        await self.db.commit()
        await self.db.refresh(application)
        return application

    # Generated Documents
    async def create_generated_document(
        self,
        document_type: str,
        file_path: str,
        latex_source_path: Optional[str] = None,
        content_json: Optional[dict] = None,
        application_id: Optional[UUID] = None,
    ) -> GeneratedDocument:
        doc = GeneratedDocument(
            user_id=self.user_id,
            document_type=document_type,
            file_path=file_path,
            latex_source_path=latex_source_path,
            content_json=content_json,
            application_id=application_id,
        )
        self.db.add(doc)
        await self.db.commit()
        await self.db.refresh(doc)
        return doc

    async def get_generated_documents(
        self,
        application_id: Optional[UUID] = None,
        document_type: Optional[str] = None,
    ) -> List[GeneratedDocument]:
        stmt = select(GeneratedDocument).where(GeneratedDocument.user_id == self.user_id)

        if application_id:
            stmt = stmt.where(GeneratedDocument.application_id == application_id)

        if document_type:
            stmt = stmt.where(GeneratedDocument.document_type == document_type)

        stmt = stmt.order_by(desc(GeneratedDocument.created_at))
        result = await self.db.execute(stmt)
        return list(result.scalars().all())
