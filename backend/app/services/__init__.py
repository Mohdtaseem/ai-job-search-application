"""Services package."""
from app.services.auth_service import AuthService
from app.services.profile_service import ProfileService
from app.services.job_service import JobService
from app.services.ai_integration import AIIntegrationService
from app.services.document_service import DocumentService
from app.services.application_service import ApplicationService
from app.services.auto_apply_service import AutoApplyService
from app.services.eligibility_engine import EligibilityEngine
from app.services.submission_providers import SubmissionProvider, SubmissionResult, JobApplicationData, provider_registry
from app.services.ats_detector import detect_ats_provider, ATSDetector
from app.services.provider_registry import get_provider_registry, ProviderRegistry, ProviderCapabilityInfo, ProviderCapability, ProviderAvailability

__all__ = [
    "AuthService",
    "ProfileService",
    "JobService",
    "AIIntegrationService",
    "DocumentService",
    "ApplicationService",
    "AutoApplyService",
    "EligibilityEngine",
    "SubmissionProvider",
    "SubmissionResult",
    "JobApplicationData",
    "provider_registry",
    "detect_ats_provider",
    "ATSDetector",
    "get_provider_registry",
    "ProviderRegistry",
    "ProviderCapabilityInfo",
    "ProviderCapability",
    "ProviderAvailability",
]