"""ATS-Specific Submission Providers.

Implements submission providers for major ATS platforms.
Each provider handles API-based submission where available,
and falls back to manual guidance where not.
"""
import asyncio
import hashlib
import logging
from typing import Dict, Any, List, Optional
from uuid import UUID
from dataclasses import dataclass

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ats_providers import (
    ATSProviderConfig,
    ATSProviderType,
    ProviderSubmitMethod,
    ProviderAvailability,
)
from app.services.submission_providers import (
    SubmissionProvider,
    SubmissionResult,
    SubmissionResultType,
    JobApplicationData,
)

logger = logging.getLogger("providers.ats")


@dataclass
class ProviderCredentials:
    """Decrypted provider credentials."""
    api_key: str
    api_base_url: str
    additional_config: Dict[str, Any]


class BaseATSProvider(SubmissionProvider):
    """Base class for ATS providers with common functionality."""

    # Retry configuration
    MAX_RETRIES = 3
    BASE_RETRY_DELAY = 2.0  # seconds
    MAX_RETRY_DELAY = 30.0  # seconds
    RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}

    def __init__(self, db: AsyncSession, provider_type: ATSProviderType):
        self.db = db
        self._provider_type = provider_type
        self._config: Optional[ATSProviderConfig] = None
        self._credentials: Optional[ProviderCredentials] = None

    @property
    def provider_type(self) -> str:
        return self._provider_type.value

    @property
    def supported_portals(self) -> List[str]:
        return [self._provider_type.value]

    @property
    def requires_authentication(self) -> bool:
        return True

    def _generate_idempotency_key(self, job: JobApplicationData) -> str:
        """Generate a deterministic idempotency key for a job application.

        Uses job ID, candidate email, and provider type to ensure the same
        application attempt produces the same key, preventing duplicates.
        """
        key_data = f"{self._provider_type.value}:{job.provider_job_id}:{job.candidate_email}"
        return hashlib.sha256(key_data.encode()).hexdigest()[:32]

    def _get_idempotency_header_name(self) -> str:
        """Get the idempotency header name for this provider.

        Can be overridden by subclasses for provider-specific headers.
        """
        return "Idempotency-Key"

    async def _load_config(self) -> bool:
        """Load provider configuration and credentials."""
        if self._config is not None:
            return self._config.is_active and self._config.our_credentials_encrypted is not None

        result = await self.db.execute(
            select(ATSProviderConfig).where(ATSProviderConfig.provider_type == self._provider_type.value)
        )
        self._config = result.scalar_one_or_none()

        if not self._config or not self._config.is_active or not self._config.our_credentials_encrypted:
            return False

        # In production, decrypt credentials here
        # For now, we parse the encrypted field as JSON config
        try:
            import json
            creds_data = json.loads(self._config.our_credentials_encrypted)
            self._credentials = ProviderCredentials(
                api_key=creds_data.get("api_key", ""),
                api_base_url=creds_data.get("api_base_url", self._config.our_api_base_url or ""),
                additional_config=creds_data.get("additional_config", {}),
            )
            return True
        except Exception as e:
            logger.error(f"Failed to parse credentials for {self._provider_type}: {e}")
            return False

    async def can_submit(self, job: JobApplicationData) -> bool:
        """Check if this provider can submit to the given job."""
        if not await self._load_config():
            return False
        # Check if the job portal matches this provider
        return job.portal.lower() == self._provider_type.value

    async def close(self) -> None:
        """Close any resources."""
        pass

    async def _make_api_request_with_retry(
        self,
        method: str,
        url: str,
        payload: Dict[str, Any],
        headers: Optional[Dict[str, str]] = None,
        idempotency_key: Optional[str] = None
    ) -> tuple[bool, Any]:
        """Make an HTTP API request with retry logic and idempotency.

        Implements exponential backoff for retryable errors (429, 5xx, timeouts).
        Includes idempotency key to prevent duplicate submissions on retry.
        """
        if headers is None:
            headers = {}

        default_headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._credentials.api_key}",
        }
        default_headers.update(headers)

        # Add idempotency key if provided
        if idempotency_key:
            default_headers[self._get_idempotency_header_name()] = idempotency_key

        last_error = None

        for attempt in range(self.MAX_RETRIES + 1):
            try:
                async with httpx.AsyncClient(timeout=30.0) as client:
                    if method.upper() == "POST":
                        resp = await client.post(url, json=payload, headers=default_headers)
                    elif method.upper() == "GET":
                        resp = await client.get(url, headers=default_headers, params=payload)
                    else:
                        return False, f"Unsupported HTTP method: {method}"

                    if resp.status_code == 200 or resp.status_code == 201:
                        try:
                            return True, resp.json()
                        except Exception:
                            return True, {"status": "success", "raw_response": resp.text}
                    elif resp.status_code == 401:
                        return False, {"error": "Authentication failed", "status_code": 401, "retryable": False}
                    elif resp.status_code == 409:
                        # Conflict - likely duplicate submission
                        try:
                            error_data = resp.json()
                            return False, {"error": "Duplicate submission detected", "status_code": 409, "retryable": False, "details": error_data}
                        except Exception:
                            return False, {"error": "Duplicate submission detected (409)", "status_code": 409, "retryable": False}
                    elif resp.status_code in self.RETRYABLE_STATUS_CODES:
                        retry_after = resp.headers.get("Retry-After")
                        if retry_after and retry_after.isdigit():
                            delay = min(float(retry_after), self.MAX_RETRY_DELAY)
                        else:
                            delay = min(self.BASE_RETRY_DELAY * (2 ** attempt), self.MAX_RETRY_DELAY)

                        logger.warning(
                            f"{self._provider_type.value} API returned {resp.status_code}, "
                            f"retrying in {delay:.1f}s (attempt {attempt + 1}/{self.MAX_RETRIES})"
                        )
                        last_error = {
                            "error": f"API error: {resp.status_code}",
                            "details": resp.text,
                            "status_code": resp.status_code,
                            "retryable": True
                        }
                        if attempt < self.MAX_RETRIES:
                            await asyncio.sleep(delay)
                            continue
                        return False, last_error
                    else:
                        return False, {"error": f"API error: {resp.status_code}", "details": resp.text, "status_code": resp.status_code, "retryable": False}

            except httpx.TimeoutException:
                delay = min(self.BASE_RETRY_DELAY * (2 ** attempt), self.MAX_RETRY_DELAY)
                logger.warning(f"{self._provider_type.value} API timeout, retrying in {delay:.1f}s (attempt {attempt + 1}/{self.MAX_RETRIES})")
                last_error = {"error": "Request timeout", "retryable": True}
                if attempt < self.MAX_RETRIES:
                    await asyncio.sleep(delay)
                    continue
                return False, last_error
            except httpx.RequestError as e:
                delay = min(self.BASE_RETRY_DELAY * (2 ** attempt), self.MAX_RETRY_DELAY)
                logger.warning(f"{self._provider_type.value} API request error: {e}, retrying in {delay:.1f}s (attempt {attempt + 1}/{self.MAX_RETRIES})")
                last_error = {"error": f"Request failed: {str(e)}", "retryable": True}
                if attempt < self.MAX_RETRIES:
                    await asyncio.sleep(delay)
                    continue
                return False, last_error
            except Exception as e:
                logger.error(f"{self._provider_type.value} unexpected error: {e}")
                return False, {"error": f"Unexpected error: {str(e)}", "retryable": False}

        return False, last_error or {"error": "Max retries exceeded", "retryable": False}

    # Backward compatibility method
    async def _make_api_request(
        self,
        method: str,
        url: str,
        payload: Dict[str, Any],
        headers: Optional[Dict[str, str]] = None
    ) -> tuple[bool, Any]:
        """Backward compatibility wrapper - calls new method without idempotency key."""
        return await self._make_api_request_with_retry(method, url, payload, headers)


class GreenhouseProvider(BaseATSProvider):
    """Greenhouse Job Board API submission provider.

    Greenhouse has a public Job Board API for submitting applications.
    Requires partnership and API credentials.
    """

    def __init__(self, db: AsyncSession):
        super().__init__(db, ATSProviderType.GREENHOUSE)

    async def submit(self, job: JobApplicationData) -> SubmissionResult:
        """Submit application via Greenhouse Job Board API."""
        if not await self._load_config() or not self._credentials:
            return SubmissionResult.failed_result(
                error_message="Greenhouse provider not configured or missing credentials",
                result_type=SubmissionResultType.AUTHENTICATION_REQUIRED,
            )

        if not job.provider_job_id:
            return SubmissionResult.failed_result(
                error_message="Missing Greenhouse job ID (provider_job_id)",
                result_type=SubmissionResultType.MISSING_MANDATORY_FIELDS,
            )

        try:
            # Greenhouse Job Board API endpoint
            # POST /v1/boards/{board_token}/jobs/{job_id}/applications
            board_token = job.board_token or self._credentials.additional_config.get("board_token")
            if not board_token:
                return SubmissionResult.failed_result(
                    error_message="Missing Greenhouse board token",
                    result_type=SubmissionResultType.MISSING_MANDATORY_FIELDS,
                )

            # Build application payload for Greenhouse API
            payload = self._build_greenhouse_payload(job, board_token)

            # Generate idempotency key to prevent duplicate submissions
            idempotency_key = self._generate_idempotency_key(job)

            # Make actual API call with retry logic and idempotency
            api_url = f"https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs/{job.provider_job_id}/applications"
            success, response = await self._make_api_request_with_retry(
                "POST", api_url, payload, idempotency_key=idempotency_key
            )

            if success:
                portal_app_id = response.get("id") or response.get("application_id") or "unknown"
                return SubmissionResult.success_result(
                    portal_application_id=str(portal_app_id),
                    portal_url=job.job_url,
                    error_details={"api_response": response},
                )
            else:
                # Check if it's a duplicate submission (409)
                if response.get("status_code") == 409:
                    logger.info(f"Greenhouse duplicate submission detected for job {job.provider_job_id}")
                    # Try to extract existing application ID from response
                    existing_app_id = response.get("details", {}).get("id") or response.get("details", {}).get("application_id")
                    if existing_app_id:
                        return SubmissionResult.success_result(
                            portal_application_id=str(existing_app_id),
                            portal_url=job.job_url,
                            error_details={"api_response": response, "duplicate": True},
                        )

                # Check for authentication failure (401)
                if response.get("status_code") == 401:
                    return SubmissionResult.failed_result(
                        error_message="Greenhouse API authentication failed",
                        error_details={"api_response": response},
                        result_type=SubmissionResultType.AUTHENTICATION_REQUIRED,
                    )

                # Check if retries were exhausted
                if response.get("retryable") is True:
                    return SubmissionResult.failed_result(
                        error_message=f"Greenhouse API failed after retries: {response.get('error', 'Unknown error')}",
                        error_details={"api_response": response},
                        result_type=SubmissionResultType.FAILED,
                    )

                logger.warning(f"Greenhouse API submission failed, falling back to manual: {response}")
                # Fall back to manual with API payload preview
                return SubmissionResult.manual_required(
                    portal_url=job.job_url,
                    reason="Greenhouse API submission failed. Please apply manually.",
                    action_details={
                        "job_title": job.job_title,
                        "company": job.company,
                        "portal": "greenhouse",
                        "job_url": job.job_url,
                        "provider_job_id": job.provider_job_id,
                        "board_token": board_token,
                        "required_action": "Visit the job URL and submit application manually",
                        "documents_ready": bool(job.cv_pdf_path and job.cover_letter_pdf_path),
                        "cv_path": job.cv_pdf_path,
                        "cover_letter_path": job.cover_letter_pdf_path,
                        "api_payload_preview": payload,
                        "api_error": response,
                    }
                )
        except Exception as e:
            logger.error(f"Greenhouse submission error: {e}")
            return SubmissionResult.failed_result(
                error_message=f"Greenhouse submission failed: {str(e)}",
                result_type=SubmissionResultType.FAILED,
            )

    def _build_greenhouse_payload(self, job: JobApplicationData, board_token: str) -> Dict[str, Any]:
        """Build Greenhouse API payload."""
        return {
            "board_token": board_token,
            "job_id": job.provider_job_id,
            "application": {
                "first_name": job.candidate_name.split()[0] if job.candidate_name else "",
                "last_name": " ".join(job.candidate_name.split()[1:]) if job.candidate_name and len(job.candidate_name.split()) > 1 else "",
                "email": job.candidate_email,
                "phone": job.candidate_phone or "",
                "resume_text": self._extract_resume_text(job.cv_content),
                "cover_letter_text": self._extract_cover_letter_text(job.cover_letter_content),
                "question_answers": self._format_custom_answers(job.custom_answers),
                "metadata": {
                    "source": "auto_apply",
                    "candidate_location": job.candidate_location,
                    "linkedin": job.candidate_linkedin,
                    "website": job.candidate_website,
                }
            }
        }

    def _extract_resume_text(self, cv_content: Dict[str, Any]) -> str:
        """Extract plain text from CV content."""
        if isinstance(cv_content, dict):
            sections = []
            for key, value in cv_content.items():
                if isinstance(value, list):
                    sections.append(f"{key}: {', '.join(str(v) for v in value)}")
                elif isinstance(value, str):
                    sections.append(f"{key}: {value}")
            return "\n\n".join(sections)
        return str(cv_content)

    def _extract_cover_letter_text(self, cover_letter_content: Dict[str, Any]) -> str:
        """Extract plain text from cover letter content."""
        if isinstance(cover_letter_content, dict):
            return cover_letter_content.get("content", str(cover_letter_content))
        return str(cover_letter_content)

    def _format_custom_answers(self, custom_answers: Dict[str, str]) -> List[Dict[str, str]]:
        """Format custom answers for Greenhouse API."""
        return [
            {"question_id": k, "answer": v}
            for k, v in custom_answers.items()
        ]

    async def check_application_status(self, portal_application_id: str) -> SubmissionResult:
        """Check Greenhouse application status."""
        if not await self._load_config():
            return SubmissionResult.failed_result(
                error_message="Greenhouse provider not configured",
                result_type=SubmissionResultType.PORTAL_UNSUPPORTED,
            )
        # In production, call Greenhouse API to check status
        return SubmissionResult.failed_result(
            error_message="Status check not implemented",
            result_type=SubmissionResultType.PORTAL_UNSUPPORTED,
        )


class LeverProvider(BaseATSProvider):
    """Lever submission provider.

    Lever does NOT have a public job board API for application submission.
    Falls back to manual application guidance.
    """

    def __init__(self, db: AsyncSession):
        super().__init__(db, ATSProviderType.LEVER)

    async def submit(self, job: JobApplicationData) -> SubmissionResult:
        """Lever requires manual application - no public API."""
        logger.info(f"Lever manual submission required for: {job.job_title} at {job.company}")

        return SubmissionResult.manual_required(
            portal_url=job.job_url,
            reason="Lever does not provide a public job board API for application submission.",
            action_details={
                "job_title": job.job_title,
                "company": job.company,
                "portal": "lever",
                "job_url": job.job_url,
                "provider_job_id": job.provider_job_id,
                "company_slug": job.company_slug,
                "required_action": "Visit the Lever job URL and submit application manually",
                "documents_ready": bool(job.cv_pdf_path and job.cover_letter_pdf_path),
                "cv_path": job.cv_pdf_path,
                "cover_letter_path": job.cover_letter_pdf_path,
                "note": "Lever applications typically require filling out a web form on the company's Lever-hosted career page.",
            }
        )

    async def check_application_status(self, portal_application_id: str) -> SubmissionResult:
        return SubmissionResult.failed_result(
            error_message="Lever does not support automated status checking",
            result_type=SubmissionResultType.PORTAL_UNSUPPORTED,
        )


class AshbyProvider(BaseATSProvider):
    """Ashby submission provider.

    Ashby has an applicationForm.submit API for submitting applications.
    Requires partnership and API credentials.
    """

    def __init__(self, db: AsyncSession):
        super().__init__(db, ATSProviderType.ASHBY)

    async def submit(self, job: JobApplicationData) -> SubmissionResult:
        """Submit application via Ashby API."""
        if not await self._load_config() or not self._credentials:
            return SubmissionResult.failed_result(
                error_message="Ashby provider not configured or missing credentials",
                result_type=SubmissionResultType.AUTHENTICATION_REQUIRED,
            )

        if not job.provider_job_id:
            return SubmissionResult.failed_result(
                error_message="Missing Ashby job ID (provider_job_id)",
                result_type=SubmissionResultType.MISSING_MANDATORY_FIELDS,
            )

        try:
            # Ashby API: POST /applicationForm.submit
            # Requires postingId and applicationForm data
            posting_id = job.provider_job_id

            payload = self._build_ashby_payload(job, posting_id)

            # Generate idempotency key to prevent duplicate submissions
            idempotency_key = self._generate_idempotency_key(job)

            # Make actual API call with retry logic and idempotency
            api_url = f"{self._credentials.api_base_url}/applicationForm.submit"
            if not api_url or not api_url.startswith("http"):
                api_url = "https://api.ashbyhq.com/applicationForm.submit"

            success, response = await self._make_api_request_with_retry(
                "POST", api_url, payload, idempotency_key=idempotency_key
            )

            if success:
                portal_app_id = response.get("applicationId") or response.get("id") or "unknown"
                return SubmissionResult.success_result(
                    portal_application_id=str(portal_app_id),
                    portal_url=job.job_url,
                    error_details={"api_response": response},
                )
            else:
                # Check if it's a duplicate submission (409)
                if response.get("status_code") == 409:
                    logger.info(f"Ashby duplicate submission detected for job {job.provider_job_id}")
                    existing_app_id = response.get("details", {}).get("applicationId") or response.get("details", {}).get("id")
                    if existing_app_id:
                        return SubmissionResult.success_result(
                            portal_application_id=str(existing_app_id),
                            portal_url=job.job_url,
                            error_details={"api_response": response, "duplicate": True},
                        )

                # Check for authentication failure (401)
                if response.get("status_code") == 401:
                    return SubmissionResult.failed_result(
                        error_message="Ashby API authentication failed",
                        error_details={"api_response": response},
                        result_type=SubmissionResultType.AUTHENTICATION_REQUIRED,
                    )

                # Check if retries were exhausted
                if response.get("retryable") is True:
                    return SubmissionResult.failed_result(
                        error_message=f"Ashby API failed after retries: {response.get('error', 'Unknown error')}",
                        error_details={"api_response": response},
                        result_type=SubmissionResultType.FAILED,
                    )

                logger.warning(f"Ashby API submission failed, falling back to manual: {response}")
                # Fall back to manual with API payload preview
                return SubmissionResult.manual_required(
                    portal_url=job.job_url,
                    reason="Ashby API submission failed. Please apply manually.",
                    action_details={
                        "job_title": job.job_title,
                        "company": job.company,
                        "portal": "ashby",
                        "job_url": job.job_url,
                        "provider_job_id": job.provider_job_id,
                        "posting_id": posting_id,
                        "required_action": "Visit the job URL and submit application manually",
                        "documents_ready": bool(job.cv_pdf_path and job.cover_letter_pdf_path),
                        "cv_path": job.cv_pdf_path,
                        "cover_letter_path": job.cover_letter_pdf_path,
                        "api_payload_preview": payload,
                        "api_error": response,
                    }
                )

        except Exception as e:
            logger.error(f"Ashby submission error: {e}")
            return SubmissionResult.failed_result(
                error_message=f"Ashby submission failed: {str(e)}",
                result_type=SubmissionResultType.FAILED,
            )

    def _build_ashby_payload(self, job: JobApplicationData, posting_id: str) -> Dict[str, Any]:
        """Build Ashby applicationForm.submit payload."""
        return {
            "postingId": posting_id,
            "applicationForm": {
                "name": job.candidate_name,
                "email": job.candidate_email,
                "phone": job.candidate_phone or "",
                "location": job.candidate_location or "",
                "linkedin": job.candidate_linkedin or "",
                "website": job.candidate_website or "",
                "resume": job.cv_pdf_path or "",
                "coverLetter": job.cover_letter_pdf_path or "",
                "customFields": self._format_custom_fields(job.custom_answers),
            }
        }

    def _format_custom_fields(self, custom_answers: Dict[str, str]) -> List[Dict[str, str]]:
        """Format custom fields for Ashby API."""
        return [
            {"fieldId": k, "value": v}
            for k, v in custom_answers.items()
        ]

    async def check_application_status(self, portal_application_id: str) -> SubmissionResult:
        if not await self._load_config():
            return SubmissionResult.failed_result(
                error_message="Ashby provider not configured",
                result_type=SubmissionResultType.PORTAL_UNSUPPORTED,
            )
        return SubmissionResult.failed_result(
            error_message="Status check not implemented",
            result_type=SubmissionResultType.PORTAL_UNSUPPORTED,
        )


class WorkdayProvider(BaseATSProvider):
    """Workday submission provider.

    Workday does NOT have a public job board API for application submission.
    Falls back to manual application guidance.
    """

    def __init__(self, db: AsyncSession):
        super().__init__(db, ATSProviderType.WORKDAY)

    async def submit(self, job: JobApplicationData) -> SubmissionResult:
        """Workday requires manual application - no public API."""
        logger.info(f"Workday manual submission required for: {job.job_title} at {job.company}")

        return SubmissionResult.manual_required(
            portal_url=job.job_url,
            reason="Workday does not provide a public job board API for application submission.",
            action_details={
                "job_title": job.job_title,
                "company": job.company,
                "portal": "workday",
                "job_url": job.job_url,
                "provider_job_id": job.provider_job_id,
                "company_slug": job.company_slug,
                "required_action": "Visit the Workday job URL and submit application manually",
                "documents_ready": bool(job.cv_pdf_path and job.cover_letter_pdf_path),
                "cv_path": job.cv_pdf_path,
                "cover_letter_path": job.cover_letter_pdf_path,
                "note": "Workday applications typically involve multi-step forms on the company's Workday-hosted career site.",
            }
        )

    async def check_application_status(self, portal_application_id: str) -> SubmissionResult:
        return SubmissionResult.failed_result(
            error_message="Workday does not support automated status checking",
            result_type=SubmissionResultType.PORTAL_UNSUPPORTED,
        )


class ICIMSProvider(BaseATSProvider):
    """iCIMS submission provider.

    iCIMS does NOT have a public job board API for application submission.
    Falls back to manual application guidance.
    """

    def __init__(self, db: AsyncSession):
        super().__init__(db, ATSProviderType.ICIMS)

    async def submit(self, job: JobApplicationData) -> SubmissionResult:
        """iCIMS requires manual application - no public API."""
        logger.info(f"iCIMS manual submission required for: {job.job_title} at {job.company}")

        return SubmissionResult.manual_required(
            portal_url=job.job_url,
            reason="iCIMS does not provide a public job board API for application submission.",
            action_details={
                "job_title": job.job_title,
                "company": job.company,
                "portal": "icims",
                "job_url": job.job_url,
                "provider_job_id": job.provider_job_id,
                "company_slug": job.company_slug,
                "required_action": "Visit the iCIMS job URL and submit application manually",
                "documents_ready": bool(job.cv_pdf_path and job.cover_letter_pdf_path),
                "cv_path": job.cv_pdf_path,
                "cover_letter_path": job.cover_letter_pdf_path,
                "note": "iCIMS applications typically require creating a profile and filling out forms on the company's iCIMS-hosted career site.",
            }
        )

    async def check_application_status(self, portal_application_id: str) -> SubmissionResult:
        return SubmissionResult.failed_result(
            error_message="iCIMS does not support automated status checking",
            result_type=SubmissionResultType.PORTAL_UNSUPPORTED,
        )


class SmartRecruitersProvider(BaseATSProvider):
    """SmartRecruiters submission provider.

    SmartRecruiters does NOT have a public job board API for application submission.
    Falls back to manual application guidance.
    """

    def __init__(self, db: AsyncSession):
        super().__init__(db, ATSProviderType.SMARTRECRUITERS)

    async def submit(self, job: JobApplicationData) -> SubmissionResult:
        """SmartRecruiters requires manual application - no public API."""
        logger.info(f"SmartRecruiters manual submission required for: {job.job_title} at {job.company}")

        return SubmissionResult.manual_required(
            portal_url=job.job_url,
            reason="SmartRecruiters does not provide a public job board API for application submission.",
            action_details={
                "job_title": job.job_title,
                "company": job.company,
                "portal": "smartrecruiters",
                "job_url": job.job_url,
                "provider_job_id": job.provider_job_id,
                "company_slug": job.company_slug,
                "required_action": "Visit the SmartRecruiters job URL and submit application manually",
                "documents_ready": bool(job.cv_pdf_path and job.cover_letter_pdf_path),
                "cv_path": job.cv_pdf_path,
                "cover_letter_path": job.cover_letter_pdf_path,
                "note": "SmartRecruiters applications typically require filling out forms on the company's SmartRecruiters-hosted career page.",
            }
        )

    async def check_application_status(self, portal_application_id: str) -> SubmissionResult:
        return SubmissionResult.failed_result(
            error_message="SmartRecruiters does not support automated status checking",
            result_type=SubmissionResultType.PORTAL_UNSUPPORTED,
        )


def get_ats_provider(db: AsyncSession, provider_type: str) -> Optional[SubmissionProvider]:
    """Factory function to get ATS provider instance."""
    provider_map = {
        "greenhouse": GreenhouseProvider,
        "lever": LeverProvider,
        "ashby": AshbyProvider,
        "workday": WorkdayProvider,
        "icims": ICIMSProvider,
        "smartrecruiters": SmartRecruitersProvider,
    }

    provider_class = provider_map.get(provider_type.lower())
    if provider_class:
        return provider_class(db)
    return None