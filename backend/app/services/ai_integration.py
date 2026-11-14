"""Integration layer between existing AI services and the backend database."""
import asyncio
import json
import logging
import os
import tempfile
import uuid
from pathlib import Path
from typing import Optional, List, Dict, Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

# Import existing AI infrastructure
from tools.ai.client import AIClient, ModelRole
from tools.ai.config import build_ai_client, get_settings as get_ai_settings
from tools.ai.schemas import (
    CandidateProfile as AICandidateProfile,
    JobAnalysis,
    JobScore,
    CVContent,
    CoverLetterContent,
    InterviewPrep,
    JobRelevance,
)
from tools.fetch_page import fetch_page_text
from tools.verify_pdf import verify_pdf

from app.core.config import get_settings
from app.models.job import Job, SavedJob, Application
from app.models.profile import CandidateProfile, Resume
from datetime import datetime

logger = logging.getLogger("services.ai_integration")
settings = get_settings()


class AIIntegrationService:
    """Bridge between existing AI services and backend database models."""

    def __init__(self, db: AsyncSession, user_id: UUID):
        self.db = db
        self.user_id = user_id
        self._ai_client: Optional[AIClient] = None

    async def _get_ai_client(self) -> AIClient:
        """Get or create AI client with server-side API keys."""
        if self._ai_client is None:
            # Use server-side API keys from config
            os.environ["OPENROUTER_API_KEY"] = settings.OPENROUTER_API_KEY or ""
            os.environ["GEMINI_API_KEY"] = settings.GEMINI_API_KEY or ""
            os.environ["APP_DOMAIN"] = settings.APP_DOMAIN
            os.environ["AI_TIMEOUT_SECONDS"] = str(settings.AI_TIMEOUT_SECONDS)
            os.environ["AI_MAX_RETRIES"] = str(settings.AI_MAX_RETRIES)
            os.environ["AI_RATE_LIMIT_RPM"] = str(settings.AI_RATE_LIMIT_RPM)
            os.environ["AI_RATE_LIMIT_TPM"] = str(settings.AI_RATE_LIMIT_TPM)

            self._ai_client = build_ai_client()

        return self._ai_client

    async def close(self):
        if self._ai_client:
            await self._ai_client.close()
            self._ai_client = None

    def _db_profile_to_ai_profile(self, profile: CandidateProfile) -> AICandidateProfile:
        """Convert database profile to AI schema profile."""
        from tools.ai.schemas import LanguageLevel

        # Convert languages list to dict with default level
        languages_dict = {}
        for lang in (profile.languages or []):
            languages_dict[lang] = LanguageLevel.C1  # Default level

        # Convert technical_skills list to dict with category
        tech_skills_dict = {"primary": profile.technical_skills or []}

        # Convert behavioral_traits list to dict
        behavioral_dict = {}
        for trait in (profile.behavioral_traits or []):
            if isinstance(trait, dict) and "trait" in trait:
                behavioral_dict[trait["trait"]] = trait.get("description", "")
            elif isinstance(trait, str):
                behavioral_dict[trait] = ""

        # Convert target_sectors list to dict
        target_sectors_dict = {}
        for sector in (profile.target_sectors or []):
            if isinstance(sector, dict) and "sector" in sector:
                target_sectors_dict[sector["sector"]] = sector.get("example_companies", [])
            elif isinstance(sector, str):
                target_sectors_dict[sector] = []

        # Education and experience are stored as JSONB (List[dict]) in the database
        # Map database fields to AI schema fields
        education_entries = []
        for edu in (profile.education or []):
            # Map database fields (year_start, year_end) to AI fields (start_year, end_year)
            # Also add location if missing (use profile location or empty string)
            mapped_edu = {
                "degree": edu.get("degree", ""),
                "field": edu.get("field", ""),
                "institution": edu.get("institution", ""),
                "location": edu.get("location", profile.location or ""),
                "start_year": edu.get("year_start", edu.get("start_year", 0)),
                "end_year": edu.get("year_end", edu.get("end_year", 0)),
                "thesis": edu.get("thesis"),
            }
            education_entries.append(mapped_edu)

        experience_entries = []
        for exp in (profile.experience or []):
            # Map database fields (responsibilities) to AI fields (bullets)
            # Also add missing required fields
            mapped_exp = {
                "title": exp.get("title", ""),
                "company": exp.get("company", ""),
                "location": exp.get("location", ""),
                "start_date": exp.get("start_date", ""),
                "end_date": exp.get("end_date", ""),
                "bullets": exp.get("responsibilities", exp.get("bullets", [])),
            }
            experience_entries.append(mapped_exp)

        return AICandidateProfile(
            name=profile.name,
            location=profile.location or "",
            languages=languages_dict,
            cv_language=profile.cv_language,
            employment_status=profile.employment_status or "employed",
            linkedin_headline=profile.linkedin_headline or "",
            education=education_entries,
            experience=experience_entries,
            technical_skills=tech_skills_dict,
            certifications=profile.certifications,
            publications=profile.publications,
            awards=profile.awards,
            behavioral_traits=behavioral_dict,
            strengths=profile.strengths,
            growth_areas=profile.growth_areas,
            ideal_environment=profile.ideal_environment,
            passions=profile.passions,
            target_sectors=target_sectors_dict,
            dealbreakers=profile.dealbreakers,
        )

    async def analyze_job(self, job: Job) -> JobAnalysis:
        """Analyze a job posting using AI."""
        ai_client = await self._get_ai_client()

        # Fetch job text if not already stored
        if not job.description:
            job.description = await fetch_page_text(job.url)

        prompt = f"""Analyze this job posting and extract structured information.
Return ONLY valid JSON with these exact fields and formats:
- title (string): The job title
- company (string): The company name
- location (string): The job location
- required_skills (array of strings): Required technical skills
- preferred_skills (array of strings): Preferred/nice-to-have skills
- experience_years (integer or null): Years of experience required as a NUMBER (e.g., 4, not "4 years" or "Senior")
- education_level (string or null): Required education level (e.g., "Bachelor's degree", "Master's degree")
- languages_required (object): Required languages as OBJECT mapping language to proficiency (e.g., {{"English": "C1", "Spanish": "B2"}})
- remote_policy (string): MUST be exactly one of: "onsite", "hybrid", "remote", "unknown" (lowercase)
- salary_range (string or null): Salary range as a string (e.g., "$100k-$150k")
- key_responsibilities (array of strings): Key job responsibilities
- culture_signals (array of strings): Company culture signals

Job posting text:
{job.description}"""

        analysis = await ai_client.complete_with_fallback(
            ModelRole.JOB_ANALYSIS,
            [{"role": "user", "content": prompt}],
            response_model=JobAnalysis,
        )

        # Update job with analysis
        job.required_skills = analysis.required_skills
        job.preferred_skills = analysis.preferred_skills
        job.experience_years = analysis.experience_years
        job.education_level = analysis.education_level
        job.languages_required = analysis.languages_required
        job.remote_policy = analysis.remote_policy
        job.salary_range = analysis.salary_range
        job.key_responsibilities = analysis.key_responsibilities
        job.culture_signals = analysis.culture_signals

        await self.db.commit()
        return analysis

    async def rank_job_against_profile(
        self, job: Job, profile: CandidateProfile
    ) -> JobScore:
        """Rank a job against user's profile using AI."""
        ai_client = await self._get_ai_client()
        ai_profile = self._db_profile_to_ai_profile(profile)

        # Ensure job is analyzed
        if not job.required_skills:
            await self.analyze_job(job)

        profile_json = ai_profile.model_dump_json()

        # Define the exact JSON structure expected to guide the model
        job_score_schema = """{
  "technical": integer (0-100),
  "experience": integer (0-100),
  "behavioral": integer (0-100),
  "career": integer (0-100),
  "overall": integer (0-100),
  "verdict": "Strong Fit" | "Good Fit" | "Moderate Fit" | "Weak Fit" | "Poor Fit",
  "strengths": string[] (max 3 items),
  "gaps": string[] (max 3 items),
  "location_verdict": "PASS" | "FAIL" | "FLAG",
  "language_gate": "PASS" | "FAIL" | "FLAG",
  "language_note": string or null
}"""

        prompt = f"""Score this job against the candidate profile.
Return ONLY valid JSON matching exactly this schema:
{job_score_schema}

All fields are REQUIRED except language_note. Use these EXACT field names.
- technical, experience, behavioral, career, overall: integers 0-100
- verdict: MUST be exactly one of: Strong Fit, Good Fit, Moderate Fit, Weak Fit, Poor Fit
- strengths: array of up to 3 strings
- gaps: array of up to 3 strings
- location_verdict, language_gate: MUST be exactly PASS, FAIL, or FLAG

Candidate profile:
{profile_json}

Job analysis:
Title: {job.title}
Company: {job.company or 'Unknown'}
Location: {job.location or 'Unknown'}
Required skills: {job.required_skills}
Preferred skills: {job.preferred_skills}
Experience years: {job.experience_years}
Education level: {job.education_level}
Languages required: {job.languages_required}
Remote policy: {job.remote_policy}
Salary range: {job.salary_range}
Key responsibilities: {job.key_responsibilities}
Culture signals: {job.culture_signals}"""

        score = await ai_client.complete_with_fallback(
            ModelRole.JOB_RANKING,
            [{"role": "user", "content": prompt}],
            response_model=JobScore,
        )

        # Normalize strengths and gaps to max 3 items if model returns more
        if len(score.strengths) > 3:
            score.strengths = score.strengths[:3]
        if len(score.gaps) > 3:
            score.gaps = score.gaps[:3]

        return score

    async def rank_saved_job(self, saved_job_id: UUID, profile: CandidateProfile) -> Optional[SavedJob]:
        """Rank a saved job and update its scores."""
        result = await self.db.execute(
            select(SavedJob).where(
                SavedJob.id == saved_job_id,
                SavedJob.user_id == self.user_id,
            )
        )
        saved_job = result.scalar_one_or_none()
        if not saved_job:
            return None

        # Get the job
        job_result = await self.db.execute(select(Job).where(Job.id == saved_job.job_id))
        job = job_result.scalar_one_or_none()
        if not job:
            return None

        # Rank
        score = await self.rank_job_against_profile(job, profile)

        # Update saved job with ranking
        saved_job.overall_score = score.overall
        saved_job.verdict = score.verdict
        saved_job.technical_score = score.technical
        saved_job.experience_score = score.experience
        saved_job.behavioral_score = score.behavioral
        saved_job.career_score = score.career
        saved_job.strengths = score.strengths
        saved_job.gaps = score.gaps
        saved_job.location_verdict = score.location_verdict
        saved_job.language_gate = score.language_gate
        saved_job.language_note = score.language_note

        await self.db.commit()
        await self.db.refresh(saved_job)
        return saved_job

    async def rank_all_saved_jobs(
        self,
        profile: CandidateProfile,
        job_ids: Optional[List[UUID]] = None,
    ) -> int:
        """Rank all unranked saved jobs for a user."""
        stmt = select(SavedJob).where(
            SavedJob.user_id == self.user_id,
            SavedJob.overall_score.is_(None),
        )
        if job_ids:
            stmt = stmt.where(SavedJob.job_id.in_(job_ids))
        result = await self.db.execute(stmt)
        saved_jobs = list(result.scalars().all())

        ranked_count = 0
        failed_count = 0
        for saved_job in saved_jobs:
            job_result = await self.db.execute(select(Job).where(Job.id == saved_job.job_id))
            job = job_result.scalar_one_or_none()
            if job:
                try:
                    await self.rank_saved_job(saved_job.id, profile)
                    ranked_count += 1
                    logger.info(f"Ranked job {job.id} ({job.title}) for user {self.user_id}")
                except Exception as e:
                    failed_count += 1
                    logger.error(f"Failed to rank job {job.id} ({job.title}) for user {self.user_id}: {e}")
                    # Continue with next job instead of failing the entire batch
                # Add delay between requests to respect API rate limits
                if ranked_count + failed_count < len(saved_jobs):
                    await asyncio.sleep(8)  # ~7.5 requests per minute with 8s delay

        if failed_count > 0:
            logger.warning(f"Rank all completed with {failed_count} failures out of {len(saved_jobs)} jobs for user {self.user_id}")

        return ranked_count

    async def generate_cv(self, job: Job, profile: CandidateProfile) -> Dict[str, Any]:
        """Generate tailored CV for a job."""
        ai_client = await self._get_ai_client()
        ai_profile = self._db_profile_to_ai_profile(profile)

        # Ensure job is analyzed
        if not job.required_skills:
            await self.analyze_job(job)

        prompt = f"""Generate tailored CV content for this job.
Return ONLY valid JSON with these exact fields:
- profile_statement (string): Professional summary tailored to the job
- experience_bullets (object): Dictionary mapping job titles to lists of tailored bullet points
- skills_highlight (array of strings): Key skills to highlight for this role
- projects_highlight (array of strings): Relevant projects to showcase

Job: {job.title} at {job.company or 'Unknown'}
Required skills: {job.required_skills}
Preferred skills: {job.preferred_skills}
Key responsibilities: {job.key_responsibilities}

Candidate profile:
{ai_profile.model_dump_json(indent=2)}"""

        cv_content = await ai_client.complete_with_fallback(
            ModelRole.CV_GENERATION,
            [{"role": "user", "content": prompt}],
            response_model=CVContent,
        )

        return cv_content.model_dump()

    async def generate_cover_letter(self, job: Job, profile: CandidateProfile) -> Dict[str, Any]:
        """Generate tailored cover letter for a job."""
        ai_client = await self._get_ai_client()
        ai_profile = self._db_profile_to_ai_profile(profile)

        # Ensure job is analyzed
        if not job.required_skills:
            await self.analyze_job(job)

        prompt = f"""Generate a tailored cover letter for this job.
Return ONLY valid JSON with these exact fields:
- opening (string): Opening paragraph addressing the hiring manager
- body_paragraphs (array of strings): 2-3 body paragraphs highlighting relevant experience
- closing (string): Closing paragraph with call to action
- ps (string or null): Optional postscript

Job: {job.title} at {job.company or 'Unknown'}
Location: {job.location or 'Unknown'}
Key responsibilities: {job.key_responsibilities}
Culture signals: {job.culture_signals}

Candidate profile:
{ai_profile.model_dump_json(indent=2)}"""

        cl_content = await ai_client.complete_with_fallback(
            ModelRole.COVER_LETTER,
            [{"role": "user", "content": prompt}],
            response_model=CoverLetterContent,
        )

        return cl_content.model_dump()

    async def prepare_interview(
        self, job: Job, profile: CandidateProfile, stage: str = "initial"
    ) -> Dict[str, Any]:
        """Generate interview preparation materials."""
        ai_client = await self._get_ai_client()
        ai_profile = self._db_profile_to_ai_profile(profile)

        # Ensure job is analyzed
        if not job.required_skills:
            await self.analyze_job(job)

        prompt = f"""Generate interview preparation materials for this job.
Return ONLY valid JSON with these exact fields:
- company_research (string): Research summary about the company
- likely_questions (array of objects): Each with "question" and "answer" fields
- questions_to_ask (array of strings): Questions to ask the interviewer
- talking_points (array of strings): Key talking points for the interview
- behavioral_examples (array of objects): Each with "situation" and "response" fields

Job: {job.title} at {job.company or 'Unknown'}
Location: {job.location or 'Unknown'}
Key responsibilities: {job.key_responsibilities}
Required skills: {job.required_skills}
Culture signals: {job.culture_signals}

Candidate profile:
{ai_profile.model_dump_json(indent=2)}

Interview stage: {stage}"""

        prep = await ai_client.complete_with_fallback(
            ModelRole.INTERVIEW_PREP,
            [{"role": "user", "content": prompt}],
            response_model=InterviewPrep,
        )

        return prep.model_dump()

    async def get_job_by_url(self, url: str) -> Optional[Job]:
        """Check if a job with this URL already exists."""
        result = await self.db.execute(select(Job).where(Job.url == url))
        return result.scalar_one_or_none()

    async def scrape_job_from_url(self, url: str) -> Optional[Job]:
        """Scrape a single job from a URL."""
        try:
            job_text = await fetch_page_text(url)

            # Check if job already exists
            existing = await self.get_job_by_url(url)
            if existing:
                return existing

            # Create basic job entry - full analysis done later
            job = Job(
                url=url,
                title="Unknown",
                company="Unknown",
                description=job_text,
                scraped_at=datetime.now(),
                raw_data={},
            )
            self.db.add(job)
            await self.db.commit()
            await self.db.refresh(job)

            # Analyze in background
            await self.analyze_job(job)

            return job
        except Exception as e:
            logger.error(f"Failed to scrape job from {url}: {e}")
            return None

    async def get_user_profile(self) -> Optional[CandidateProfile]:
        """Get user's active profile."""
        result = await self.db.execute(
            select(CandidateProfile).where(
                CandidateProfile.user_id == self.user_id,
                CandidateProfile.is_active == True,
            )
        )
        return result.scalar_one_or_none()

    async def check_job_relevance(self, job: Job, profile: CandidateProfile) -> JobRelevance:
        """
        Lightweight AI relevance check (not full ranking).
        Uses fast model, focused prompt, returns {relevant, confidence, reason}.
        """
        ai_client = await self._get_ai_client()

        # Ensure job has description
        if not job.description:
            job.description = await fetch_page_text(job.url)

        ai_profile = self._db_profile_to_ai_profile(profile)

        # Build concise profile summary for relevance check
        profile_summary = {
            "name": profile.name,
            "location": profile.location,
            "technical_skills": profile.technical_skills,
            "target_sectors": profile.target_sectors,
            "passions": profile.passions,
            "experience_titles": [e.get("title", "") for e in (profile.experience or [])],
            "education_fields": [e.get("field", "") for e in (profile.education or [])],
            "employment_status": profile.employment_status,
        }

        import json
        prompt = f"""Assess if this job is relevant for the candidate.
Return ONLY valid JSON with these exact fields:
{{
  "relevant": true/false,
  "confidence": 0.0-1.0,
  "reason": "brief explanation"
}}

Candidate Profile:
{json.dumps(profile_summary, indent=2)}

Job:
Title: {job.title}
Company: {job.company or 'Unknown'}
Location: {job.location or 'Unknown'}
Description: {job.description[:3000]}"""

        try:
            result = await ai_client.complete_with_fallback(
                ModelRole.JOB_RELEVANCE,
                [{"role": "user", "content": prompt}],
                response_model=JobRelevance,
            )
            return result
        except Exception as e:
            logger.warning(f"AI relevance check failed, defaulting to relevant: {e}")
            # Default to relevant with low confidence on failure to avoid blocking
            return JobRelevance(relevant=True, confidence=0.3, reason=f"AI check failed: {e}")
