"""Models package."""
from app.models.user import User, AIUsage
from app.models.profile import CandidateProfile, Resume
from app.models.job import Job, SavedJob, Application, ApplicationStatus, GeneratedDocument, JobSource, JobSourceType
from app.models.auto_apply import AutoApplyLog, UserAutoApplySettings, AutoApplyStatus, SubmissionProviderType
from app.models.ats_providers import (
    ATSProviderConfig,
    JobProviderMapping,
    ATSProviderType,
    ProviderSubmitMethod,
    ProviderAvailability,
    ATSDetectionResult,
)
from app.models.application_enhanced import (
    CompanyResearch,
    Contact,
    ContactType,
    ApplicationReminder,
    ReminderType,
    ReminderStatus,
    ApplicationChecklist,
    ChecklistCategory,
    ApplicationHistory,
    HistoryActionType,
)

__all__ = [
    "User",
    "AIUsage",
    "CandidateProfile",
    "Resume",
    "Job",
    "SavedJob",
    "Application",
    "ApplicationStatus",
    "GeneratedDocument",
    "JobSource",
    "JobSourceType",
    "AutoApplyLog",
    "UserAutoApplySettings",
    "AutoApplyStatus",
    "SubmissionProviderType",
    "ATSProviderConfig",
    "JobProviderMapping",
    "ATSProviderType",
    "ProviderSubmitMethod",
    "ProviderAvailability",
    "ATSDetectionResult",
    "CompanyResearch",
    "Contact",
    "ContactType",
    "ApplicationReminder",
    "ReminderType",
    "ReminderStatus",
    "ApplicationChecklist",
    "ChecklistCategory",
    "ApplicationHistory",
    "HistoryActionType",
]