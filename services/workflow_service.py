from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict

from tools.ai.client import AIClient, ModelRole
from tools.ai.config import get_settings
from services.profile_service import ProfileService, CandidateProfile
from services.job_service import JobService, JobPosting, JobAnalysis, RankedJob
from services.document_service import DocumentService, VerificationResult
from services.interview_service import InterviewService, InterviewPrep
from services.tracker_service import TrackerService, ApplicationRecord

@dataclass
class ApplicationPackage:
    job: JobPosting
    analysis: JobAnalysis
    ranking: RankedJob
    cv_path: Path
    cover_letter_path: Path
    cv_verification: VerificationResult
    cl_verification: VerificationResult
    interview_prep: Optional[InterviewPrep] = None

@dataclass
class SubmissionResult:
    application_id: str
    portal: str
    submitted_at: str
    confirmation: str
    external_id: Optional[str] = None

class PortalSubmitter(ABC):
    """Abstract base class for portal submission implementations."""

    @property
    @abstractmethod
    def portal_name(self) -> str:
        """Name of the portal (e.g., 'linkedin', 'indeed', 'company_portal')."""
        pass

    @abstractmethod
    async def submit(
        self,
        package: ApplicationPackage,
        credentials: Dict[str, str],
    ) -> SubmissionResult:
        """Submit application to the portal."""
        pass

class WorkflowService:
    def __init__(self, data_dir: Path, ai_client: AIClient):
        self.ai = ai_client
        self.profile = ProfileService(ai_client, data_dir)
        self.jobs = JobService(ai_client, data_dir)
        self.docs = DocumentService(ai_client, data_dir)
        self.interview = InterviewService(ai_client, data_dir)
        self.tracker = TrackerService(data_dir)

    async def prepare_application(self, job_url: str, profile: CandidateProfile) -> ApplicationPackage:
        job_text = await self.jobs.fetch_job_text(job_url)
        analysis = await self.jobs.analyze(job_text)

        ranked = await self.jobs.rank([
            JobPosting(url=job_url, title=analysis.title, company=analysis.company, raw_text=job_text)
        ], profile)
        ranking = ranked[0]

        if ranking.score.overall < 45:
            raise ValueError(f"Job scores {ranking.score.overall} - below 45 threshold")

        cv_path = await self.docs.generate_cv(analysis, profile)
        cl_path = await self.docs.generate_cover_letter(analysis, profile)

        cv_verification = await self.docs.verify_pdf(cv_path.with_suffix(".pdf"), expected_pages=2)
        cl_verification = await self.docs.verify_pdf(cl_path.with_suffix(".pdf"), expected_pages=1)

        interview_prep = await self.interview.prepare(analysis, profile, stage="initial")

        return ApplicationPackage(
            job=JobPosting(url=job_url, title=analysis.title, company=analysis.company, raw_text=job_text),
            analysis=analysis,
            ranking=ranking,
            cv_path=cv_path,
            cover_letter_path=cl_path,
            cv_verification=cv_verification,
            cl_verification=cl_verification,
            interview_prep=interview_prep,
        )

    async def submit_application(self, package: ApplicationPackage,
                                  portal: str,
                                  credentials: dict,
                                  approved: bool = False) -> SubmissionResult:
        if not approved:
            raise ValueError("Candidate approval required. Call with approved=True after review.")

        # Try to find a registered submitter for this portal
        submitter = self._get_portal_submitter(portal)
        if submitter:
            return await submitter.submit(package, credentials)

        # Fallback: return a pending result for manual submission
        application_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        return SubmissionResult(
            application_id=application_id,
            portal=portal,
            submitted_at=datetime.now().isoformat(),
            confirmation=f"Application prepared for manual submission to {portal}. "
                         f"CV: {package.cv_path}, Cover Letter: {package.cover_letter_path}",
        )

    def _get_portal_submitter(self, portal: str) -> Optional[PortalSubmitter]:
        """Get portal submitter instance. Override in subclass or register submitters."""
        return None

    def register_portal_submitter(self, submitter: PortalSubmitter) -> None:
        """Register a portal submitter. Override _get_portal_submitter or use this."""
        if not hasattr(self, '_submitters'):
            self._submitters = {}
        self._submitters[submitter.portal_name] = submitter

    def _get_portal_submitter(self, portal: str) -> Optional[PortalSubmitter]:
        """Get portal submitter instance."""
        if hasattr(self, '_submitters'):
            return self._submitters.get(portal)
        return None

    async def track_application(self, package: ApplicationPackage,
                                 notes: str = "") -> ApplicationRecord:
        return self.tracker.record_application(
            job=package.job,
            cv_path=package.cv_path,
            cl_path=package.cover_letter_path,
            notes=notes,
            ranking_score=package.ranking.score.overall,
            ranking_verdict=package.ranking.score.verdict,
        )