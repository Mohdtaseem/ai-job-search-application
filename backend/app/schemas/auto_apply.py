"""Auto-Apply schemas."""
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict
from uuid import UUID
from datetime import datetime

from app.models.auto_apply import AutoApplyStatus, SubmissionProviderType


class JobBasic(BaseModel):
    """Basic job info for log responses."""
    model_config = ConfigDict(from_attributes=True)

    title: str
    company: Optional[str] = None
    location: Optional[str] = None
    portal: Optional[str] = None


class AutoApplySettingsBase(BaseModel):
    """Base auto-apply settings."""
    auto_apply_enabled: bool = False
    min_overall_score: int = Field(default=70, ge=0, le=100)
    min_technical_score: int = Field(default=60, ge=0, le=100)
    min_experience_score: int = Field(default=50, ge=0, le=100)

    require_location_match: bool = True
    require_employment_type_match: bool = True
    require_visa_sponsorship: bool = False
    excluded_keywords: List[str] = []
    excluded_companies: List[str] = []
    excluded_portals: List[str] = []

    auto_generate_cv: bool = True
    auto_generate_cover_letter: bool = True
    auto_generate_interview_prep: bool = False

    max_applications_per_day: int = Field(default=10, ge=1, le=100)
    max_applications_per_week: int = Field(default=50, ge=1, le=500)
    require_manual_review_for_unsupported_portals: bool = True

    skip_jobs_with_captcha: bool = True
    skip_jobs_with_legal_declarations: bool = True
    skip_jobs_missing_mandatory_fields: bool = True


class AutoApplySettingsUpdate(AutoApplySettingsBase):
    """Update auto-apply settings (all optional)."""
    auto_apply_enabled: Optional[bool] = None
    min_overall_score: Optional[int] = Field(default=None, ge=0, le=100)
    min_technical_score: Optional[int] = Field(default=None, ge=0, le=100)
    min_experience_score: Optional[int] = Field(default=None, ge=0, le=100)
    require_location_match: Optional[bool] = None
    require_employment_type_match: Optional[bool] = None
    require_visa_sponsorship: Optional[bool] = None
    excluded_keywords: Optional[List[str]] = None
    excluded_companies: Optional[List[str]] = None
    excluded_portals: Optional[List[str]] = None
    auto_generate_cv: Optional[bool] = None
    auto_generate_cover_letter: Optional[bool] = None
    auto_generate_interview_prep: Optional[bool] = None
    max_applications_per_day: Optional[int] = Field(default=None, ge=1, le=100)
    max_applications_per_week: Optional[int] = Field(default=None, ge=1, le=500)
    require_manual_review_for_unsupported_portals: Optional[bool] = None
    skip_jobs_with_captcha: Optional[bool] = None
    skip_jobs_with_legal_declarations: Optional[bool] = None
    skip_jobs_missing_mandatory_fields: Optional[bool] = None


class AutoApplySettingsResponse(AutoApplySettingsBase):
    """Auto-apply settings response."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    created_at: datetime
    updated_at: datetime


class AutoApplyLogResponse(BaseModel):
    """Auto-apply log response."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    job_id: UUID
    application_id: Optional[UUID] = None
    status: AutoApplyStatus
    previous_status: Optional[AutoApplyStatus] = None
    eligibility_passed: Optional[bool] = None
    eligibility_reasons: List[str] = []
    eligibility_details: Dict[str, Any] = {}
    job_score: Optional[int] = None
    min_score_threshold: Optional[int] = None
    portal_provider: Optional[SubmissionProviderType] = None
    portal_url: Optional[str] = None
    portal_application_id: Optional[str] = None
    submission_response: Optional[Dict[str, Any]] = None
    cv_document_id: Optional[UUID] = None
    cover_letter_document_id: Optional[UUID] = None
    error_message: Optional[str] = None
    error_stage: Optional[str] = None
    retry_count: int = 0
    max_retries: int = 3
    started_at: datetime
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    job: Optional[JobBasic] = None


class AutoApplyStatsResponse(BaseModel):
    """Auto-apply statistics response."""
    by_status: Dict[str, int] = {}
    daily_count: int = 0
    weekly_count: int = 0
    monthly_count: int = 0
    total_processed: int = 0
    successful_submissions: int = 0
    success_rate: float = 0.0