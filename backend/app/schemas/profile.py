"""Profile schemas."""
from typing import List, Optional
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from uuid import UUID
from datetime import datetime


class EducationEntry(BaseModel):
    degree: str
    field: str
    institution: str
    year_start: int
    year_end: int
    thesis: Optional[str] = None
    topics: List[str] = []


class ExperienceEntry(BaseModel):
    title: str
    company: str
    location: str
    start_date: str
    end_date: str
    responsibilities: List[str]
    achievements: List[str] = []


class BehavioralTrait(BaseModel):
    trait: str
    description: str


class TargetSector(BaseModel):
    sector: str
    example_companies: List[str] = []


class ProfileBase(BaseModel):
    name: str = Field(..., max_length=255)
    location: Optional[str] = Field(default=None, max_length=255)
    languages: List[str] = []
    cv_language: str = Field(default="en", max_length=10)
    employment_status: Optional[str] = Field(default=None, max_length=50)
    linkedin_headline: Optional[str] = Field(default=None, max_length=255)
    education: List[EducationEntry] = []
    experience: List[ExperienceEntry] = []
    technical_skills: List[str] = []
    certifications: List[str] = []
    publications: List[dict] = []
    awards: List[str] = []
    behavioral_traits: List[BehavioralTrait] = []
    strengths: List[str] = []
    growth_areas: List[str] = []
    ideal_environment: List[str] = []
    passions: List[str] = []
    target_sectors: List[TargetSector] = []
    dealbreakers: List[str] = []


class ProfileCreate(ProfileBase):
    pass


class ProfileUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=255)
    location: Optional[str] = Field(default=None, max_length=255)
    languages: Optional[List[str]] = None
    cv_language: Optional[str] = Field(default=None, max_length=10)
    employment_status: Optional[str] = Field(default=None, max_length=50)
    linkedin_headline: Optional[str] = Field(default=None, max_length=255)
    education: Optional[List[EducationEntry]] = None
    experience: Optional[List[ExperienceEntry]] = None
    technical_skills: Optional[List[str]] = None
    certifications: Optional[List[str]] = None
    publications: Optional[List[dict]] = None
    awards: Optional[List[str]] = None
    behavioral_traits: Optional[List[BehavioralTrait]] = None
    strengths: Optional[List[str]] = None
    growth_areas: Optional[List[str]] = None
    ideal_environment: Optional[List[str]] = None
    passions: Optional[List[str]] = None
    target_sectors: Optional[List[TargetSector]] = None
    dealbreakers: Optional[List[str]] = None
    is_active: Optional[bool] = None


class ProfileResponse(ProfileBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime


# Resume schemas
class ResumeUploadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    original_filename: str
    file_size: int
    content_type: str
    is_processed: bool
    created_at: datetime


class ResumeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    original_filename: str
    file_path: str
    file_size: int
    content_type: str
    extracted_text: Optional[str]
    parsed_profile_data: Optional[dict] = None
    is_processed: bool
    processing_error: Optional[str]
    created_at: datetime


class ResumeListResponse(BaseModel):
    resumes: List[ResumeResponse]