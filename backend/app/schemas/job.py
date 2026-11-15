"""Job schemas."""
from typing import List, Optional
from pydantic import BaseModel, HttpUrl, Field, ConfigDict, field_validator
from uuid import UUID
from datetime import datetime
from app.models.job import ApplicationStatus, JobSourceType
from app.core.application_urls import sanitize_application_raw_data


def _sanitize_job_raw_data(value: Optional[dict]) -> dict:
    """Expose/store only verified direct LinkedIn and Indeed job links."""
    return sanitize_application_raw_data(value)


class JobBase(BaseModel):
    url: HttpUrl
    title: str = Field(..., max_length=255)
    company: Optional[str] = Field(default=None, max_length=255)
    location: Optional[str] = Field(default=None, max_length=255)
    portal: Optional[str] = Field(default=None, max_length=50)
    description: Optional[str] = None
    raw_data: dict = {}

    @field_validator("raw_data", mode="before")
    @classmethod
    def validate_application_links(cls, value):
        return _sanitize_job_raw_data(value)


class JobCreate(JobBase):
    pass


class JobUpdate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=255)
    company: Optional[str] = Field(default=None, max_length=255)
    location: Optional[str] = Field(default=None, max_length=255)
    portal: Optional[str] = Field(default=None, max_length=50)
    description: Optional[str] = None
    raw_data: Optional[dict] = None

    @field_validator("raw_data", mode="before")
    @classmethod
    def validate_application_links(cls, value):
        return _sanitize_job_raw_data(value) if value is not None else value


class JobResponse(JobBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    required_skills: List[str] = []
    preferred_skills: List[str] = []
    experience_years: Optional[int] = None
    education_level: Optional[str] = None
    languages_required: dict = {}
    remote_policy: Optional[str] = None
    salary_range: Optional[str] = None
    key_responsibilities: List[str] = []
    culture_signals: List[str] = []
    scraped_at: datetime
    created_at: datetime
    updated_at: datetime


class SavedJobBase(BaseModel):
    job_id: UUID
    notes: Optional[str] = None
    tags: List[str] = []


class SavedJobCreate(SavedJobBase):
    pass


class SavedJobUpdate(BaseModel):
    notes: Optional[str] = None
    tags: Optional[List[str]] = None
    is_viewed: Optional[bool] = None


class SavedJobResponse(SavedJobBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    is_viewed: bool
    overall_score: Optional[int] = None
    verdict: Optional[str] = None
    technical_score: Optional[int] = None
    experience_score: Optional[int] = None
    behavioral_score: Optional[int] = None
    career_score: Optional[int] = None
    strengths: List[str] = []
    gaps: List[str] = []
    location_verdict: Optional[str] = None
    language_gate: Optional[str] = None
    language_note: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    # Nested job details
    job: Optional[JobResponse] = None


class ApplicationBase(BaseModel):
    job_id: UUID
    cover_letter_text: Optional[str] = None
    notes: Optional[str] = None


class ApplicationCreate(ApplicationBase):
    pass


class ApplicationUpdate(BaseModel):
    cover_letter_text: Optional[str] = None
    notes: Optional[str] = None
    status: Optional[ApplicationStatus] = None
    interview_date: Optional[datetime] = None


class ApplicationResponse(ApplicationBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    status: ApplicationStatus
    applied_at: datetime
    submitted_at: Optional[datetime] = None
    interview_date: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    # Nested job details
    job: Optional[JobResponse] = None


class GeneratedDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    document_type: str
    file_path: str
    latex_source_path: Optional[str] = None
    content_json: dict
    application_id: Optional[UUID] = None
    created_at: datetime


class JobRankRequest(BaseModel):
    job_id: UUID


class JobScrapeRequest(BaseModel):
    url: HttpUrl


# JobSource schemas
class JobSourceBase(BaseModel):
    name: str = Field(..., max_length=100)
    source_type: JobSourceType
    url: str = Field(..., max_length=500, pattern=r'^https?://')
    headers: dict = {}
    params: dict = {}
    search_query: Optional[str] = Field(default=None, max_length=500)
    max_results: int = Field(default=20, ge=1, le=100)
    is_active: bool = True


class JobSourceCreate(JobSourceBase):
    pass


class JobSourceUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=100)
    url: Optional[str] = Field(default=None, max_length=500, pattern=r'^https?://')
    headers: Optional[dict] = None
    params: Optional[dict] = None
    search_query: Optional[str] = Field(default=None, max_length=500)
    max_results: Optional[int] = Field(default=None, ge=1, le=100)
    is_active: Optional[bool] = None


class JobSourceResponse(JobSourceBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    last_checked: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
