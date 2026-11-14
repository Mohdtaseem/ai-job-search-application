"""Profile service integrating with database and AI services."""
import json
import uuid
from pathlib import Path
from typing import Optional, List
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.profile import CandidateProfile, Resume
from app.schemas.profile import ProfileCreate, ProfileUpdate

settings = get_settings()


class ProfileService:
    def __init__(self, db: AsyncSession, user_id: UUID):
        self.db = db
        self.user_id = user_id

    async def create_profile(self, profile_data: ProfileCreate) -> CandidateProfile:
        # Check if user already has an active profile
        result = await self.db.execute(
            select(CandidateProfile).where(
                CandidateProfile.user_id == self.user_id,
                CandidateProfile.is_active == True,
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            raise ValueError("Active profile already exists. Update it instead.")

        profile = CandidateProfile(
            user_id=self.user_id,
            **profile_data.model_dump(),
        )
        self.db.add(profile)
        await self.db.commit()
        await self.db.refresh(profile)
        return profile

    async def upsert_profile(self, profile_data: ProfileCreate) -> CandidateProfile:
        """Create a new profile or merge with existing active profile."""
        # Check if user already has an active profile
        result = await self.db.execute(
            select(CandidateProfile).where(
                CandidateProfile.user_id == self.user_id,
                CandidateProfile.is_active == True,
            )
        )
        existing = result.scalar_one_or_none()

        # Convert to dict for merging
        new_data = profile_data.model_dump()

        if existing:
            # Merge new data with existing profile - new data overwrites existing
            # Only update fields that are provided in new_data (non-empty)
            for field, value in new_data.items():
                if value is not None and value != [] and value != {} and value != "":
                    setattr(existing, field, value)
            await self.db.commit()
            await self.db.refresh(existing)
            return existing
        else:
            # Create new profile
            profile = CandidateProfile(
                user_id=self.user_id,
                **new_data,
            )
            self.db.add(profile)
            await self.db.commit()
            await self.db.refresh(profile)
            return profile

    async def get_profile(self) -> Optional[CandidateProfile]:
        result = await self.db.execute(
            select(CandidateProfile).where(
                CandidateProfile.user_id == self.user_id,
                CandidateProfile.is_active == True,
            )
        )
        return result.scalar_one_or_none()

    async def update_profile(self, profile_data: ProfileUpdate) -> Optional[CandidateProfile]:
        result = await self.db.execute(
            select(CandidateProfile).where(
                CandidateProfile.user_id == self.user_id,
                CandidateProfile.is_active == True,
            )
        )
        profile = result.scalar_one_or_none()
        if not profile:
            return None

        update_data = profile_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(profile, field, value)

        await self.db.commit()
        await self.db.refresh(profile)
        return profile

    async def delete_profile(self) -> bool:
        result = await self.db.execute(
            select(CandidateProfile).where(
                CandidateProfile.user_id == self.user_id,
                CandidateProfile.is_active == True,
            )
        )
        profile = result.scalar_one_or_none()
        if not profile:
            return False

        profile.is_active = False
        await self.db.commit()
        return True

    async def save_resume(
        self,
        filename: str,
        original_filename: str,
        file_path: str,
        file_size: int,
        content_type: str,
    ) -> Resume:
        resume = Resume(
            user_id=self.user_id,
            filename=filename,
            original_filename=original_filename,
            file_path=file_path,
            file_size=file_size,
            content_type=content_type,
        )
        self.db.add(resume)
        await self.db.commit()
        await self.db.refresh(resume)
        return resume

    async def get_resumes(self) -> List[Resume]:
        result = await self.db.execute(
            select(Resume).where(Resume.user_id == self.user_id).order_by(Resume.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_resume(self, resume_id: UUID) -> Optional[Resume]:
        result = await self.db.execute(
            select(Resume).where(Resume.id == resume_id, Resume.user_id == self.user_id)
        )
        return result.scalar_one_or_none()

    async def mark_resume_processed(
        self, resume_id: UUID, extracted_text: str, error: Optional[str] = None
    ) -> Optional[Resume]:
        result = await self.db.execute(
            select(Resume).where(Resume.id == resume_id, Resume.user_id == self.user_id)
        )
        resume = result.scalar_one_or_none()
        if not resume:
            return None

        resume.extracted_text = extracted_text
        resume.is_processed = True
        resume.processing_error = error
        await self.db.commit()
        await self.db.refresh(resume)
        return resume

    async def delete_resume(self, resume_id: UUID) -> bool:
        result = await self.db.execute(
            select(Resume).where(Resume.id == resume_id, Resume.user_id == self.user_id)
        )
        resume = result.scalar_one_or_none()
        if not resume:
            return False

        # Delete file
        try:
            Path(resume.file_path).unlink(missing_ok=True)
        except Exception:
            pass

        await self.db.delete(resume)
        await self.db.commit()
        return True