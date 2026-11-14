from __future__ import annotations
from typing import Optional, List, Dict, Literal
from pydantic import BaseModel, Field, field_validator
from enum import Enum

class LanguageLevel(str, Enum):
    NATIVE = "native"
    C2 = "C2"
    C1 = "C1"
    B2 = "B2"
    B1 = "B1"
    A2 = "A2"
    A1 = "A1"

class ExperienceEntry(BaseModel):
    title: str
    company: str
    location: str
    start_date: str
    end_date: Optional[str] = None
    bullets: List[str] = Field(default_factory=list, min_length=1, max_length=8)

class EducationEntry(BaseModel):
    degree: str
    field: str
    institution: str
    location: str
    start_year: int
    end_year: int
    thesis: Optional[str] = None

class CandidateProfile(BaseModel):
    name: str
    location: str
    languages: Dict[str, LanguageLevel] = Field(default_factory=dict)
    cv_language: str = "English"
    employment_status: str
    linkedin_headline: str
    education: List[EducationEntry] = Field(default_factory=list)
    experience: List[ExperienceEntry] = Field(default_factory=list)
    technical_skills: Dict[str, List[str]] = Field(default_factory=dict)
    certifications: List[str] = Field(default_factory=list)
    publications: List[str] = Field(default_factory=list)
    awards: List[str] = Field(default_factory=list)
    behavioral_traits: Dict[str, str] = Field(default_factory=dict)
    strengths: List[str] = Field(default_factory=list)
    growth_areas: List[str] = Field(default_factory=list)
    ideal_environment: List[str] = Field(default_factory=list)
    passions: List[str] = Field(default_factory=list)
    target_sectors: Dict[str, List[str]] = Field(default_factory=dict)
    dealbreakers: List[str] = Field(default_factory=list)

class JobAnalysis(BaseModel):
    title: str
    company: Optional[str] = "Unknown"
    location: Optional[str] = "Unknown"
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    experience_years: Optional[int] = None
    education_level: Optional[str] = None
    languages_required: Dict[str, str] = Field(default_factory=dict)  # Simplified for Gemini compatibility
    remote_policy: Literal["onsite", "hybrid", "remote", "unknown"] = "unknown"
    salary_range: Optional[str] = None
    key_responsibilities: List[str] = Field(default_factory=list)
    culture_signals: List[str] = Field(default_factory=list)

    @field_validator("company", "location", mode="before")
    @classmethod
    def convert_none_to_default(cls, v: Optional[str]) -> str:
        if v is None:
            return "Unknown"
        return v

class JobScore(BaseModel):
    technical: int = Field(ge=0, le=100)
    experience: int = Field(ge=0, le=100)
    behavioral: int = Field(ge=0, le=100)
    career: int = Field(ge=0, le=100)
    overall: int = Field(ge=0, le=100)
    verdict: Literal["Strong Fit", "Good Fit", "Moderate Fit", "Weak Fit", "Poor Fit"]
    strengths: List[str] = Field(default_factory=list, max_length=3)
    gaps: List[str] = Field(default_factory=list, max_length=3)
    location_verdict: Literal["PASS", "FAIL", "FLAG"] = "PASS"
    language_gate: Literal["PASS", "FAIL", "FLAG"] = "PASS"
    language_note: Optional[str] = None

class CVContent(BaseModel):
    profile_statement: str
    experience_bullets: Dict[str, List[str]] = Field(default_factory=dict)
    skills_highlight: List[str] = Field(default_factory=list)
    projects_highlight: List[str] = Field(default_factory=list)

class CoverLetterContent(BaseModel):
    opening: str
    body_paragraphs: List[str] = Field(default_factory=list)
    closing: str
    ps: Optional[str] = None

class InterviewPrep(BaseModel):
    company_research: str
    likely_questions: List[Dict[str, str]] = Field(default_factory=list)
    questions_to_ask: List[str] = Field(default_factory=list)
    talking_points: List[str] = Field(default_factory=list)
    behavioral_examples: List[Dict[str, str]] = Field(default_factory=list)


class JobRelevance(BaseModel):
    relevant: bool
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str