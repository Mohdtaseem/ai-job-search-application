"""Submission Provider Interface for Auto-Apply system.

Defines the adapter pattern for external job portal submissions.
Each portal implementation must implement this interface.
"""
import abc
from dataclasses import dataclass
from typing import Optional, Dict, Any, List
from uuid import UUID
from enum import Enum


class SubmissionResultType(str, Enum):
    """Result type of a submission attempt."""
    SUCCESS = "success"
    FAILED = "failed"
    MANUAL_REQUIRED = "manual_required"
    CAPTCHA_REQUIRED = "captcha_required"
    LEGAL_DECLARATION_REQUIRED = "legal_declaration_required"
    MISSING_MANDATORY_FIELDS = "missing_mandatory_fields"
    RATE_LIMITED = "rate_limited"
    AUTHENTICATION_REQUIRED = "authentication_required"
    PORTAL_UNSUPPORTED = "portal_unsupported"


@dataclass
class SubmissionResult:
    """Result of a submission attempt."""
    result_type: SubmissionResultType
    success: bool
    portal_application_id: Optional[str] = None
    portal_url: Optional[str] = None
    error_message: Optional[str] = None
    error_details: Optional[Dict[str, Any]] = None
    requires_user_action: bool = False
    user_action_details: Optional[Dict[str, Any]] = None

    @classmethod
    def success_result(
        cls,
        portal_application_id: str,
        portal_url: str,
        **kwargs
    ) -> "SubmissionResult":
        return cls(
            result_type=SubmissionResultType.SUCCESS,
            success=True,
            portal_application_id=portal_application_id,
            portal_url=portal_url,
            **kwargs
        )

    @classmethod
    def failed_result(
        cls,
        error_message: str,
        error_details: Optional[Dict[str, Any]] = None,
        result_type: SubmissionResultType = SubmissionResultType.FAILED,
        **kwargs
    ) -> "SubmissionResult":
        return cls(
            result_type=result_type,
            success=False,
            error_message=error_message,
            error_details=error_details,
            **kwargs
        )

    @classmethod
    def manual_required(
        cls,
        portal_url: str,
        reason: str,
        action_details: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> "SubmissionResult":
        return cls(
            result_type=SubmissionResultType.MANUAL_REQUIRED,
            success=False,
            portal_url=portal_url,
            error_message=reason,
            requires_user_action=True,
            user_action_details=action_details,
            **kwargs
        )


@dataclass
class JobApplicationData:
    """Complete data package for a job application."""
    job_id: UUID
    job_title: str
    company: str
    location: str
    job_url: str
    job_description: str
    portal: str
    # Candidate data
    candidate_name: str
    candidate_email: str
    # Documents
    cv_content: Dict[str, Any]
    cover_letter_content: Dict[str, Any]
    # Optional candidate data
    candidate_phone: Optional[str] = None
    candidate_location: Optional[str] = None
    candidate_linkedin: Optional[str] = None
    candidate_website: Optional[str] = None
    # Optional documents
    cv_pdf_path: Optional[str] = None
    cover_letter_pdf_path: Optional[str] = None
    # Profile data
    technical_skills: List[str] = None
    experience_years: Optional[int] = None
    education_level: Optional[str] = None
    languages: Dict[str, str] = None
    # Additional
    salary_expectation: Optional[str] = None
    notice_period: Optional[str] = None
    availability: Optional[str] = None
    # Custom questions/answers
    custom_answers: Dict[str, str] = None
    # ATS-specific identifiers (populated by ATS detector)
    provider_job_id: Optional[str] = None
    board_token: Optional[str] = None
    company_slug: Optional[str] = None

    def __post_init__(self):
        if self.technical_skills is None:
            self.technical_skills = []
        if self.languages is None:
            self.languages = {}
        if self.custom_answers is None:
            self.custom_answers = {}


class SubmissionProvider(abc.ABC):
    """Abstract base class for submission providers.

    Each job portal (LinkedIn, Indeed, Greenhouse, Lever, etc.)
    should implement this interface.
    """

    @property
    @abc.abstractmethod
    def provider_type(self) -> str:
        """Unique identifier for this provider."""
        pass

    @property
    @abc.abstractmethod
    def supported_portals(self) -> List[str]:
        """List of portal names this provider can handle."""
        pass

    @property
    @abc.abstractmethod
    def requires_authentication(self) -> bool:
        """Whether this provider requires user authentication."""
        pass

    @abc.abstractmethod
    async def can_submit(self, job: JobApplicationData) -> bool:
        """Check if this provider can submit to the given job.

        Returns True if the job URL/portal is supported by this provider.
        """
        pass

    @abc.abstractmethod
    async def submit(self, job: JobApplicationData) -> SubmissionResult:
        """Submit an application to the job portal.

        This is the main submission method. It should:
        1. Navigate to the job application page
        2. Fill in the application form
        3. Upload documents
        4. Answer screening questions
        5. Submit the application
        6. Return the result with portal application ID

        Must NOT mark as SUCCESS unless external portal confirms submission.
        """
        pass

    @abc.abstractmethod
    async def check_application_status(
        self,
        portal_application_id: str
    ) -> SubmissionResult:
        """Check the status of a previously submitted application."""
        pass

    @abc.abstractmethod
    async def close(self) -> None:
        """Close any resources (browser sessions, connections, etc.)."""
        pass


class ProviderRegistry:
    """Registry for submission providers."""

    def __init__(self):
        self._providers: List[SubmissionProvider] = []

    def register(self, provider: SubmissionProvider) -> None:
        """Register a provider."""
        self._providers.append(provider)

    def get_provider_for_job(self, job: JobApplicationData) -> Optional[SubmissionProvider]:
        """Find a provider that can handle the given job."""
        for provider in self._providers:
            if provider.can_submit(job):
                return provider
        return None

    def get_provider_by_type(self, provider_type: str) -> Optional[SubmissionProvider]:
        """Get provider by type identifier."""
        for provider in self._providers:
            if provider.provider_type == provider_type:
                return provider
        return None

    def get_all_providers(self) -> List[SubmissionProvider]:
        """Get all registered providers."""
        return self._providers.copy()

    async def close_all(self) -> None:
        """Close all providers."""
        for provider in self._providers:
            try:
                await provider.close()
            except Exception as e:
                # Log but continue closing others
                import logging
                logging.getLogger("providers.registry").warning(
                    f"Error closing provider {provider.provider_type}: {e}"
                )


# Global registry instance
provider_registry = ProviderRegistry()

# ATS provider instances (initialized lazily with DB session)
_ats_providers: Dict[str, SubmissionProvider] = {}


def get_ats_provider(db, provider_type: str) -> Optional[SubmissionProvider]:
    """Get or create ATS provider instance with DB session."""
    from app.services.ats_providers import get_ats_provider as get_ats_provider_impl
    return get_ats_provider_impl(db, provider_type)


async def get_provider_for_job(db, job: JobApplicationData) -> Optional[SubmissionProvider]:
    """Find a provider that can handle the given job, including ATS-specific providers."""
    # Capability checks are async. Await them so the manual fallback is not
    # selected just because a coroutine object is truthy.
    for provider in provider_registry.get_all_providers():
        if provider.provider_type == "manual":
            continue
        if await provider.can_submit(job):
            return provider

    # Search sources label results with their source name (for example Google
    # Jobs), not the ATS. Detect the actual destination from the job URL.
    from app.services.ats_detector import detect_ats_provider
    detection = detect_ats_provider(job.job_url)
    if detection.provider_type.value != "unknown":
        job.provider_job_id = detection.provider_job_id
        job.board_token = detection.board_token
        job.company_slug = detection.company_slug

    ats_provider = (
        get_ats_provider(db, detection.provider_type.value)
        if detection.provider_type.value != "unknown"
        else None
    )
    if ats_provider is None:
        # Keep support for jobs imported with an explicit ATS portal value.
        ats_provider = get_ats_provider(db, job.portal)
    if ats_provider:
        return ats_provider

    # Fallback to manual provider
    return provider_registry.get_provider_by_type("manual")


def get_provider_registry() -> ProviderRegistry:
    """Get the global provider registry."""
    return provider_registry
