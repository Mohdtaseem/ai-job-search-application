"""Resume parsing service using AI to extract profile data."""
import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Optional, Dict, Any, List, Union
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.profile import Resume, CandidateProfile
from app.services.ai_integration import AIIntegrationService
from app.schemas.profile import ProfileCreate
from app.services.resume_normalizer import parse_and_normalize_resume
from tools.ai.client import ModelRole
from tools.ai.schemas import CandidateProfile as AICandidateProfile

logger = logging.getLogger("services.resume_parser")
settings = get_settings()


class ResumeParserService:
    """Parse uploaded resumes and extract structured profile data using AI."""

    def __init__(self, db: AsyncSession, user_id: UUID):
        self.db = db
        self.user_id = user_id
        self.ai_integration = AIIntegrationService(db, user_id)

    async def parse_resume(self, resume_id: UUID) -> Optional[Dict[str, Any]]:
        """Parse a resume file and extract structured profile data."""
        # Get the resume
        from sqlalchemy import select
        result = await self.db.execute(
            select(Resume).where(
                Resume.id == resume_id,
                Resume.user_id == self.user_id,
            )
        )
        resume = result.scalar_one_or_none()
        if not resume:
            raise ValueError("Resume not found")

        # Extract text from file
        extracted_text = await self._extract_text(resume)
        if not extracted_text:
            await self._mark_failed(resume, "Could not extract text from file")
            return None

        # Update resume with extracted text
        await self._update_resume_text(resume, extracted_text)

        # Use AI to parse the resume into structured profile data
        try:
            profile_data = await self._parse_with_ai(extracted_text)
            await self._mark_processed(resume)
            return profile_data
        except Exception as e:
            logger.error(f"AI parsing failed for resume {resume_id}: {e}")
            await self._mark_failed(resume, f"AI parsing failed: {str(e)}")
            return None

    async def _extract_text(self, resume: Resume) -> Optional[str]:
        """Extract text from resume file based on content type."""
        file_path = Path(resume.file_path)
        if not file_path.exists():
            logger.error(f"Resume file not found: {file_path}")
            return None

        try:
            if resume.content_type == "application/pdf":
                return await self._extract_pdf_text(file_path)
            elif resume.content_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
                return await self._extract_docx_text(file_path)
            elif resume.content_type == "text/plain":
                return file_path.read_text(encoding="utf-8", errors="ignore")
            else:
                logger.warning(f"Unsupported content type: {resume.content_type}")
                return None
        except Exception as e:
            logger.error(f"Text extraction failed: {e}")
            return None

    async def _extract_pdf_text(self, file_path: Path) -> str:
        """Extract text from PDF using pypdf."""
        try:
            import pypdf
            reader = pypdf.PdfReader(str(file_path))
            text_parts = []
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    text_parts.append(text)
            return "\n\n".join(text_parts)
        except ImportError:
            logger.warning("pypdf not installed, trying pdftotext")
            return await self._extract_pdf_text_cli(file_path)
        except Exception as e:
            logger.error(f"PDF extraction error: {e}")
            return ""

    async def _extract_pdf_text_cli(self, file_path: Path) -> str:
        """Extract text from PDF using pdftotext CLI."""
        import subprocess
        try:
            result = subprocess.run(
                ["pdftotext", "-layout", "-enc", "UTF-8", str(file_path), "-"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            return result.stdout
        except Exception as e:
            logger.error(f"pdftotext failed: {e}")
            return ""

    async def _extract_docx_text(self, file_path: Path) -> str:
        """Extract text from DOCX file."""
        try:
            import docx
            doc = docx.Document(str(file_path))
            return "\n".join([para.text for para in doc.paragraphs])
        except ImportError:
            logger.warning("python-docx not installed")
            return ""
        except Exception as e:
            logger.error(f"DOCX extraction error: {e}")
            return ""

    async def _parse_with_ai(self, resume_text: str) -> Dict[str, Any]:
        """Use AI to parse resume text into structured profile data.

        Returns normalized profile data in backend ProfileCreate format.
        Handles both structured output (validated model) and JSON mode (raw string).
        """
        ai_client = await self.ai_integration._get_ai_client()

        prompt = f"""Parse this resume text and extract structured candidate profile data.
Return ONLY valid JSON with the following exact structure:

{{
  "name": "Full Name",
  "location": "City, Country",
  "cv_language": "English",
  "employment_status": "Full-time|Part-time|Contract|Freelance|Unemployed|Student",
  "linkedin_headline": "Current Title at Company",
  "languages": {{"English": "native", "Spanish": "B2"}},
  "education": [
    {{
      "degree": "Bachelor of Science",
      "field": "Computer Science",
      "institution": "University Name",
      "location": "City, Country",
      "start_year": 2018,
      "end_year": 2022,
      "thesis": "Optional thesis title"
    }}
  ],
  "experience": [
    {{
      "title": "Software Engineer",
      "company": "Company Name",
      "location": "City, Country",
      "start_date": "2022-01",
      "end_date": "Present",
      "bullets": ["Responsibility 1", "Achievement 2"]
    }}
  ],
  "technical_skills": {{"Programming": ["Python", "Java"], "Cloud": ["AWS"]}},
  "certifications": ["Cert Name"],
  "publications": ["Publication Title"],
  "awards": ["Award Name"],
  "behavioral_traits": {{"Trait": "Description"}},
  "strengths": ["Strength 1"],
  "growth_areas": ["Area 1"],
  "ideal_environment": ["Environment 1"],
  "passions": ["Passion 1"],
  "target_sectors": {{"Sector": ["Company1", "Company2"]}},
  "dealbreakers": ["Dealbreaker 1"]
}}

Important:
- All fields are required in the JSON (use empty strings/arrays/objects if unknown)
- languages: object with language names as keys, proficiency levels as values (native, C2, C1, B2, B1, A2, A1)
- education: array of objects with degree, field, institution, location, start_year (int), end_year (int)
- experience: array of objects with title, company, location, start_date (string), end_date (string), bullets (array of strings)
- technical_skills: object with categories as keys, arrays of skills as values
- behavioral_traits: object with trait names as keys, descriptions as values
- target_sectors: object with sector names as keys, arrays of example companies as values

Resume text:
{resume_text[:15000]}"""

        # Get raw response - could be validated model (structured output) or raw string (JSON mode)
        ai_response = await ai_client.complete_with_fallback(
            ModelRole.PROFILE_GENERATION,
            [{"role": "user", "content": prompt}],
            response_model=AICandidateProfile,
        )

        # Normalize to backend schema format
        # parse_and_normalize_resume handles both dict (from model_dump) and raw JSON string
        if hasattr(ai_response, 'model_dump'):
            # Validated Pydantic model from structured output
            raw_data = ai_response.model_dump()
        elif isinstance(ai_response, str):
            # Raw JSON string from JSON mode
            raw_data = ai_response
        elif isinstance(ai_response, dict):
            # Already a dict (shouldn't happen but handle it)
            raw_data = ai_response
        else:
            raise ValueError(f"Unexpected AI response type: {type(ai_response)}")

        # Apply normalization layer
        normalized = parse_and_normalize_resume(raw_data)

        logger.info(f"Successfully normalized resume profile: {normalized.get('name', 'Unknown')}")
        return normalized

    async def _update_resume_text(self, resume: Resume, extracted_text: str) -> None:
        """Update resume with extracted text."""
        resume.extracted_text = extracted_text
        await self.db.commit()

    async def _mark_processed(self, resume: Resume) -> None:
        """Mark resume as successfully processed."""
        resume.is_processed = True
        resume.processing_error = None
        await self.db.commit()

    async def _mark_failed(self, resume: Resume, error: str) -> None:
        """Mark resume as failed with error (keeps is_processed=False for retry)."""
        resume.is_processed = False
        resume.processing_error = error
        await self.db.commit()

    async def create_profile_from_resume(self, resume_id: UUID) -> Optional[CandidateProfile]:
        """Create a candidate profile from a parsed resume."""
        # Get the resume with parsed data
        from sqlalchemy import select
        result = await self.db.execute(
            select(Resume).where(
                Resume.id == resume_id,
                Resume.user_id == self.user_id,
            )
        )
        resume = result.scalar_one_or_none()
        if not resume:
            raise ValueError("Resume not found")

        profile_data = resume.parsed_profile_data
        if not profile_data:
            # Fallback: parse if not already done
            profile_data = await self.parse_resume(resume_id)
            if not profile_data:
                return None

        # Convert to ProfileCreate schema
        profile_create = ProfileCreate(**profile_data)

        # Create the profile (upsert to merge with existing)
        from app.services.profile_service import ProfileService
        profile_service = ProfileService(self.db, self.user_id)
        profile = await profile_service.upsert_profile(profile_create)

        return profile

    async def close(self):
        await self.ai_integration.close()