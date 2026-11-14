"""Manual Submission Provider - fallback for unsupported portals.

This provider marks applications as requiring manual action by the user.
It does NOT pretend to submit - it honestly reports that manual action is needed.
"""
import logging
from typing import Dict, Any, List
from uuid import UUID

from app.services.submission_providers import (
    SubmissionProvider,
    SubmissionResult,
    SubmissionResultType,
    JobApplicationData,
)

logger = logging.getLogger("providers.manual")


class ManualSubmissionProvider(SubmissionProvider):
    """Provider for jobs that require manual application.

    This is the fallback when no automated provider supports the portal.
    It creates an application record with status MANUAL_ACTION_REQUIRED
    and provides the user with the job URL to apply manually.
    """

    @property
    def provider_type(self) -> str:
        return "manual"

    @property
    def supported_portals(self) -> List[str]:
        # Manual provider "supports" everything as a fallback
        return ["*"]

    @property
    def requires_authentication(self) -> bool:
        return False

    async def can_submit(self, job: JobApplicationData) -> bool:
        # Manual provider can always "handle" a job by marking it for manual action
        return True

    async def submit(self, job: JobApplicationData) -> SubmissionResult:
        """Mark application as requiring manual action.

        This does NOT submit to any portal. It returns a result indicating
        the user needs to apply manually.
        """
        logger.info(f"Manual submission required for job {job.job_title} at {job.company}")

        return SubmissionResult.manual_required(
            portal_url=job.job_url,
            reason=f"No automated submission provider for portal '{job.portal}'. Please apply manually.",
            action_details={
                "job_title": job.job_title,
                "company": job.company,
                "portal": job.portal,
                "job_url": job.job_url,
                "required_action": "Visit the job URL and submit application manually",
                "documents_ready": bool(job.cv_pdf_path and job.cover_letter_pdf_path),
                "cv_path": job.cv_pdf_path,
                "cover_letter_path": job.cover_letter_pdf_path,
            }
        )

    async def check_application_status(
        self,
        portal_application_id: str
    ) -> SubmissionResult:
        """Manual provider cannot check status."""
        return SubmissionResult.failed_result(
            error_message="Manual provider cannot check application status",
            result_type=SubmissionResultType.PORTAL_UNSUPPORTED
        )

    async def close(self) -> None:
        """Nothing to close for manual provider."""
        pass


# Register the manual provider by default
from app.services.submission_providers import provider_registry
provider_registry.register(ManualSubmissionProvider())