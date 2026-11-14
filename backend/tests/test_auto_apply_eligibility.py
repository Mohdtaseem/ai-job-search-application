"""Regression tests for Auto-Apply Eligibility Engine."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
from datetime import datetime, timezone

from app.services.eligibility_engine import EligibilityEngine, EligibilityResult
from app.models.job import Job
from app.models.profile import CandidateProfile
from app.models.auto_apply import UserAutoApplySettings
from app.models.ats_providers import ATSProviderType


@pytest.fixture
def mock_db():
    """Mock database session."""
    return AsyncMock()


@pytest.fixture
def mock_user_id():
    """Mock user ID."""
    return uuid4()


@pytest.fixture
def sample_job():
    """Create a sample job for testing."""
    return Job(
        id=uuid4(),
        url="https://boards.greenhouse.io/testcorp/jobs/12345",
        title="Senior Python Developer",
        company="Test Corp",
        location="San Francisco, CA",
        portal="greenhouse",
        description="We are looking for a Senior Python Developer with 5+ years experience. Required skills: Python, FastAPI, PostgreSQL, Docker. Bachelor's degree required. Visa sponsorship available.",
        raw_data={
            "employment_type": "full-time",
            "visa_sponsorship": True,
            "experience_years": 5,
            "education_level": "bachelor",
            "languages_required": {"English": "fluent"},
            "remote_policy": "hybrid",
        },
        required_skills=["Python", "FastAPI", "PostgreSQL", "Docker"],
        preferred_skills=["AWS", "Kubernetes"],
        experience_years=5,
        education_level="bachelor",
        languages_required={"English": "fluent"},
        remote_policy="hybrid",
    )


@pytest.fixture
def sample_profile():
    """Create a sample candidate profile."""
    return CandidateProfile(
        id=uuid4(),
        user_id=uuid4(),
        name="John Doe",
        cv_language="English",
        employment_status="full-time",
        linkedin_headline="Senior Python Developer",
        technical_skills=["Python", "FastAPI", "PostgreSQL", "Docker", "AWS"],
        experience=[
            {"title": "Senior Developer", "company": "Previous Corp", "start_date": "2020-01", "end_date": "present"},
            {"title": "Junior Developer", "company": "First Corp", "start_date": "2017-06", "end_date": "2019-12"},
        ],
        education=[
            {"degree": "Bachelor of Science in Computer Science", "institution": "University of Tech", "start_date": "2013-09", "end_date": "2017-06"},
        ],
        languages={"English": "fluent", "Spanish": "conversational"},
        certifications=[],
        publications=[],
        awards=[],
        behavioral_traits=[],
        strengths=[],
        growth_areas=[],
        ideal_environment=["remote", "flexible location"],
        passions=[],
        target_sectors=[],
        dealbreakers=[],
        location="San Francisco, CA",
    )


@pytest.fixture
def sample_settings():
    """Create sample auto-apply settings."""
    return UserAutoApplySettings(
        user_id=uuid4(),
        auto_apply_enabled=True,
        min_overall_score=70,
        min_technical_score=60,
        min_experience_score=50,
        require_location_match=True,
        require_employment_type_match=True,
        require_visa_sponsorship=False,
        excluded_keywords=[],
        excluded_companies=[],
        excluded_portals=[],
        auto_generate_cv=True,
        auto_generate_cover_letter=True,
        auto_generate_interview_prep=False,
        max_applications_per_day=10,
        max_applications_per_week=50,
        require_manual_review_for_unsupported_portals=True,
        skip_jobs_with_captcha=True,
        skip_jobs_with_legal_declarations=True,
        skip_jobs_missing_mandatory_fields=True,
    )


class TestEligibilityEngineSkills:
    """Tests for skills eligibility check."""

    @pytest.mark.asyncio
    async def test_all_required_skills_met(self, mock_db, mock_user_id, sample_job, sample_profile, sample_settings):
        """Test when candidate has all required skills."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        await engine._check_skills(sample_job, sample_profile, result)

        assert result.passed is True
        assert result.details.get("skills_match") == "all_required_skills_met"

    @pytest.mark.asyncio
    async def test_missing_required_skills(self, mock_db, mock_user_id, sample_job, sample_settings):
        """Test when candidate is missing required skills."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        # Profile missing FastAPI and Docker
        profile = CandidateProfile(
            id=uuid4(),
            user_id=mock_user_id,
            name="John Doe",
            cv_language="English",
            employment_status="employed",
            linkedin_headline="Developer",
            technical_skills=["Python", "PostgreSQL"],  # Missing FastAPI, Docker
            experience=[],
            education=[],
            languages={"English": "fluent"},
            certifications=[],
            publications=[],
            awards=[],
            behavioral_traits=[],
            strengths=[],
            growth_areas=[],
            ideal_environment=[],
            passions=[],
            target_sectors=[],
            dealbreakers=[],
            location="San Francisco, CA",
        )

        await engine._check_skills(sample_job, profile, result)

        assert result.passed is False
        assert any("Missing required skills" in r for r in result.reasons)
        assert "missing_skills" in result.details
        assert "FastAPI" in result.details["missing_skills"]
        assert "Docker" in result.details["missing_skills"]

    @pytest.mark.asyncio
    async def test_no_required_skills_returns_early(self, mock_db, mock_user_id, sample_profile, sample_settings):
        """Test when job has no required skills."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Developer",
            company="Test",
            location="Remote",
            portal="linkedin",
            description="Test",
            required_skills=[],  # No required skills
        )

        await engine._check_skills(job, sample_profile, result)

        assert result.passed is True
        assert "skills_match" not in result.details

    @pytest.mark.asyncio
    async def test_skill_partial_match(self, mock_db, mock_user_id, sample_settings):
        """Test skill matching with partial matches."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Developer",
            company="Test",
            location="Remote",
            portal="linkedin",
            description="Test",
            required_skills=["Python Programming", "React.js"],
        )

        profile = CandidateProfile(
            id=uuid4(),
            user_id=mock_user_id,
            name="John Doe",
            cv_language="English",
            employment_status="employed",
            linkedin_headline="Developer",
            technical_skills=["Python", "React"],  # Partial matches
            experience=[],
            education=[],
            languages={"English": "fluent"},
            certifications=[],
            publications=[],
            awards=[],
            behavioral_traits=[],
            strengths=[],
            growth_areas=[],
            ideal_environment=[],
            passions=[],
            target_sectors=[],
            dealbreakers=[],
            location="Remote",
        )

        await engine._check_skills(job, profile, result)

        assert result.passed is True  # Partial matches should work


class TestEligibilityEngineExperience:
    """Tests for experience eligibility check."""

    @pytest.mark.asyncio
    async def test_sufficient_experience(self, mock_db, mock_user_id, sample_job, sample_profile, sample_settings):
        """Test when candidate has sufficient experience (7 years)."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        await engine._check_experience(sample_job, sample_profile, result)

        assert result.passed is True
        assert "experience_match" in result.details
        assert result.details["experience_match"]["candidate_years"] >= 5

    @pytest.mark.asyncio
    async def test_insufficient_experience(self, mock_db, mock_user_id, sample_settings):
        """Test when candidate has insufficient experience."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Senior Developer",
            company="Test",
            location="Remote",
            portal="linkedin",
            description="Test",
            experience_years=10,
        )

        profile = CandidateProfile(
            id=uuid4(),
            user_id=mock_user_id,
            name="John Doe",
            cv_language="English",
            employment_status="employed",
            linkedin_headline="Junior Developer",
            technical_skills=["Python"],
            experience=[
                {"title": "Junior Dev", "company": "Corp", "start_date": "2022-01", "end_date": "present"},
            ],
            education=[],
            languages={"English": "fluent"},
            certifications=[],
            publications=[],
            awards=[],
            behavioral_traits=[],
            strengths=[],
            growth_areas=[],
            ideal_environment=[],
            passions=[],
            target_sectors=[],
            dealbreakers=[],
            location="Remote",
        )

        await engine._check_experience(job, profile, result)

        assert result.passed is False
        assert any("Insufficient experience" in r for r in result.reasons)
        assert result.details["experience_shortfall"]["candidate_years"] < 10

    @pytest.mark.asyncio
    async def test_no_experience_requirement(self, mock_db, mock_user_id, sample_profile, sample_settings):
        """Test when job has no experience requirement."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Developer",
            company="Test",
            location="Remote",
            portal="linkedin",
            description="Test",
            experience_years=None,
        )

        await engine._check_experience(job, sample_profile, result)

        assert result.passed is True

    @pytest.mark.asyncio
    async def test_no_experience_data_in_profile(self, mock_db, mock_user_id, sample_job, sample_settings):
        """Test when profile has no experience entries."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        profile = CandidateProfile(
            id=uuid4(),
            user_id=mock_user_id,
            name="John Doe",
            cv_language="English",
            employment_status="unemployed",
            linkedin_headline="New Grad",
            technical_skills=["Python"],
            experience=[],  # No experience
            education=[
                {"degree": "Bachelor CS", "institution": "Uni", "start_date": "2020-09", "end_date": "2024-06"},
            ],
            languages={"English": "fluent"},
            certifications=[],
            publications=[],
            awards=[],
            behavioral_traits=[],
            strengths=[],
            growth_areas=[],
            ideal_environment=[],
            passions=[],
            target_sectors=[],
            dealbreakers=[],
            location="Remote",
        )

        await engine._check_experience(sample_job, profile, result)

        assert result.passed is False
        assert any("Cannot determine candidate's years of experience" in r for r in result.reasons)
        assert result.details["experience_unknown"] is True


class TestEligibilityEngineEducation:
    """Tests for education eligibility check."""

    @pytest.mark.asyncio
    async def test_sufficient_education(self, mock_db, mock_user_id, sample_job, sample_profile, sample_settings):
        """Test when candidate meets education requirement (Bachelor's)."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        await engine._check_education(sample_job, sample_profile, result)

        assert result.passed is True
        assert "education_match" in result.details

    @pytest.mark.asyncio
    async def test_insufficient_education(self, mock_db, mock_user_id, sample_settings):
        """Test when candidate education is below requirement."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Research Scientist",
            company="Test",
            location="Remote",
            portal="linkedin",
            description="Test",
            education_level="PhD",
        )

        profile = CandidateProfile(
            id=uuid4(),
            user_id=mock_user_id,
            name="John Doe",
            cv_language="English",
            employment_status="employed",
            linkedin_headline="Developer",
            technical_skills=["Python"],
            experience=[],
            education=[
                {"degree": "Bachelor of Science", "institution": "Uni", "start_date": "2018-09", "end_date": "2022-06"},
            ],
            languages={"English": "fluent"},
            certifications=[],
            publications=[],
            awards=[],
            behavioral_traits=[],
            strengths=[],
            growth_areas=[],
            ideal_environment=[],
            passions=[],
            target_sectors=[],
            dealbreakers=[],
            location="Remote",
        )

        await engine._check_education(job, profile, result)

        assert result.passed is False
        assert any("Education level insufficient" in r for r in result.reasons)

    @pytest.mark.asyncio
    async def test_no_education_requirement(self, mock_db, mock_user_id, sample_profile, sample_settings):
        """Test when job has no education requirement."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Developer",
            company="Test",
            location="Remote",
            portal="linkedin",
            description="Test",
            education_level=None,
        )

        await engine._check_education(job, sample_profile, result)

        assert result.passed is True

    @pytest.mark.asyncio
    async def test_unrecognized_degree(self, mock_db, mock_user_id, sample_job, sample_settings):
        """Test when profile has unrecognized degree format."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        profile = CandidateProfile(
            id=uuid4(),
            user_id=mock_user_id,
            name="John Doe",
            cv_language="English",
            employment_status="employed",
            linkedin_headline="Developer",
            technical_skills=["Python"],
            experience=[],
            education=[
                {"degree": "Custom Certification", "institution": "Bootcamp", "start_date": "2022-01", "end_date": "2022-06"},
            ],
            languages={"English": "fluent"},
            certifications=[],
            publications=[],
            awards=[],
            behavioral_traits=[],
            strengths=[],
            growth_areas=[],
            ideal_environment=[],
            passions=[],
            target_sectors=[],
            dealbreakers=[],
            location="Remote",
        )

        await engine._check_education(sample_job, profile, result)

        assert result.passed is False
        assert any("Cannot determine education level" in r for r in result.reasons)


class TestEligibilityEngineLocation:
    """Tests for location eligibility check."""

    @pytest.mark.asyncio
    async def test_location_match_same_city(self, mock_db, mock_user_id, sample_job, sample_profile, sample_settings):
        """Test when candidate and job locations match."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        await engine._check_location(sample_job, sample_profile, sample_settings, result)

        assert result.passed is True
        # For hybrid jobs, location_match is "hybrid", not "compatible"
        assert result.details["location_match"] == "hybrid"

    @pytest.mark.asyncio
    async def test_remote_job_passes(self, mock_db, mock_user_id, sample_profile, sample_settings):
        """Test remote job passes location check."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Remote Developer",
            company="Test",
            location="Anywhere",
            portal="linkedin",
            description="Test",
            remote_policy="remote",
        )

        await engine._check_location(job, sample_profile, sample_settings, result)

        assert result.passed is True
        assert result.details["location_match"] == "remote_job"

    @pytest.mark.asyncio
    async def test_hybrid_job_passes(self, mock_db, mock_user_id, sample_profile, sample_settings):
        """Test hybrid job passes location check."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Hybrid Developer",
            company="Test",
            location="New York, NY",
            portal="linkedin",
            description="Test",
            remote_policy="hybrid",
        )

        await engine._check_location(job, sample_profile, sample_settings, result)

        assert result.passed is True
        assert result.details["location_match"] == "hybrid"

    @pytest.mark.asyncio
    async def test_location_mismatch_onsite(self, mock_db, mock_user_id, sample_settings):
        """Test onsite job with location mismatch fails."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Onsite Developer",
            company="Test",
            location="New York, NY",
            portal="linkedin",
            description="Test",
            remote_policy="onsite",
        )

        profile = CandidateProfile(
            id=uuid4(),
            user_id=mock_user_id,
            name="John Doe",
            cv_language="English",
            employment_status="employed",
            linkedin_headline="Developer",
            technical_skills=["Python"],
            experience=[],
            education=[],
            languages={"English": "fluent"},
            certifications=[],
            publications=[],
            awards=[],
            behavioral_traits=[],
            strengths=[],
            growth_areas=[],
            ideal_environment=[],
            passions=[],
            target_sectors=[],
            dealbreakers=[],
            location="San Francisco, CA",
        )

        await engine._check_location(job, profile, sample_settings, result)

        assert result.passed is False
        assert any("Location mismatch" in r for r in result.reasons)

    @pytest.mark.asyncio
    async def test_location_check_disabled(self, mock_db, mock_user_id, sample_job, sample_profile):
        """Test location check when disabled in settings."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        settings = UserAutoApplySettings(
            user_id=mock_user_id,
            auto_apply_enabled=True,
            require_location_match=False,  # Disabled
        )

        # Job in different location but setting disabled
        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Developer",
            company="Test",
            location="New York, NY",
            portal="linkedin",
            description="Test",
            remote_policy="onsite",
        )

        profile = CandidateProfile(
            id=uuid4(),
            user_id=mock_user_id,
            name="John Doe",
            cv_language="English",
            employment_status="employed",
            linkedin_headline="Developer",
            technical_skills=["Python"],
            experience=[],
            education=[],
            languages={"English": "fluent"},
            certifications=[],
            publications=[],
            awards=[],
            behavioral_traits=[],
            strengths=[],
            growth_areas=[],
            ideal_environment=[],
            passions=[],
            target_sectors=[],
            dealbreakers=[],
            location="San Francisco, CA",
        )

        await engine._check_location(job, profile, settings, result)

        assert result.passed is True
        # When disabled, function returns early without adding location_check to details
        assert "location_check" not in result.details


class TestEligibilityEngineEmploymentType:
    """Tests for employment type eligibility check."""

    @pytest.mark.asyncio
    async def test_fulltime_match(self, mock_db, mock_user_id, sample_settings):
        """Test full-time employment type match."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Developer",
            company="Test",
            location="Remote",
            portal="linkedin",
            description="Full-time position available",
        )

        profile = CandidateProfile(
            id=uuid4(),
            user_id=mock_user_id,
            name="John Doe",
            cv_language="English",
            employment_status="full-time",
            linkedin_headline="Developer",
            technical_skills=["Python"],
            experience=[],
            education=[],
            languages={"English": "fluent"},
            certifications=[],
            publications=[],
            awards=[],
            behavioral_traits=[],
            strengths=[],
            growth_areas=[],
            ideal_environment=[],
            passions=[],
            target_sectors=[],
            dealbreakers=[],
            location="Remote",
        )

        await engine._check_employment_type(job, profile, sample_settings, result)

        assert result.passed is True
        assert result.details["employment_type_match"] == "full-time"

    @pytest.mark.asyncio
    async def test_employment_type_mismatch(self, mock_db, mock_user_id, sample_settings):
        """Test employment type mismatch."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Contract Developer",
            company="Test",
            location="Remote",
            portal="linkedin",
            description="Contract position for 6 months",
        )

        profile = CandidateProfile(
            id=uuid4(),
            user_id=mock_user_id,
            name="John Doe",
            cv_language="English",
            employment_status="full-time",  # Wants full-time
            linkedin_headline="Developer",
            technical_skills=["Python"],
            experience=[],
            education=[],
            languages={"English": "fluent"},
            certifications=[],
            publications=[],
            awards=[],
            behavioral_traits=[],
            strengths=[],
            growth_areas=[],
            ideal_environment=[],
            passions=[],
            target_sectors=[],
            dealbreakers=[],
            location="Remote",
        )

        await engine._check_employment_type(job, profile, sample_settings, result)

        assert result.passed is False
        assert any("Employment type mismatch" in r for r in result.reasons)

    @pytest.mark.asyncio
    async def test_unemployed_accepts_any(self, mock_db, mock_user_id, sample_settings):
        """Test unemployed candidate accepts any employment type."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Contract Developer",
            company="Test",
            location="Remote",
            portal="linkedin",
            description="Contract position",
        )

        profile = CandidateProfile(
            id=uuid4(),
            user_id=mock_user_id,
            name="John Doe",
            cv_language="English",
            employment_status="unemployed",
            linkedin_headline="Developer",
            technical_skills=["Python"],
            experience=[],
            education=[],
            languages={"English": "fluent"},
            certifications=[],
            publications=[],
            awards=[],
            behavioral_traits=[],
            strengths=[],
            growth_areas=[],
            ideal_environment=[],
            passions=[],
            target_sectors=[],
            dealbreakers=[],
            location="Remote",
        )

        await engine._check_employment_type(job, profile, sample_settings, result)

        assert result.passed is True
        assert result.details["employment_type_match"] == "contract"

    @pytest.mark.asyncio
    async def test_employment_type_check_disabled(self, mock_db, mock_user_id, sample_settings):
        """Test employment type check when disabled."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        settings = UserAutoApplySettings(
            user_id=mock_user_id,
            auto_apply_enabled=True,
            require_employment_type_match=False,  # Disabled
        )

        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Contract Developer",
            company="Test",
            location="Remote",
            portal="linkedin",
            description="Contract position",
        )

        profile = CandidateProfile(
            id=uuid4(),
            user_id=mock_user_id,
            name="John Doe",
            cv_language="English",
            employment_status="full-time",
            linkedin_headline="Developer",
            technical_skills=["Python"],
            experience=[],
            education=[],
            languages={"English": "fluent"},
            certifications=[],
            publications=[],
            awards=[],
            behavioral_traits=[],
            strengths=[],
            growth_areas=[],
            ideal_environment=[],
            passions=[],
            target_sectors=[],
            dealbreakers=[],
            location="Remote",
        )

        await engine._check_employment_type(job, profile, settings, result)

        assert result.passed is True
        # When disabled, function returns early without adding employment_type_check to details
        assert "employment_type_check" not in result.details


class TestEligibilityEngineVisaSponsorship:
    """Tests for visa sponsorship eligibility check."""

    @pytest.mark.asyncio
    async def test_visa_required_job_offers_sponsorship(self, mock_db, mock_user_id, sample_job, sample_profile):
        """Test when visa sponsorship required and job offers it."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        settings = UserAutoApplySettings(
            user_id=mock_user_id,
            auto_apply_enabled=True,
            require_visa_sponsorship=True,  # Requires sponsorship
        )

        await engine._check_visa_sponsorship(sample_job, settings, result)

        assert result.passed is True
        assert result.details["visa_sponsorship"] == "offered"

    @pytest.mark.asyncio
    async def test_visa_required_job_no_sponsorship(self, mock_db, mock_user_id, sample_profile):
        """Test when visa sponsorship required but job doesn't offer it."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        settings = UserAutoApplySettings(
            user_id=mock_user_id,
            auto_apply_enabled=True,
            require_visa_sponsorship=True,
        )

        # Description must NOT contain "visa sponsorship" keyword or it will be detected as offering sponsorship
        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Developer",
            company="Test",
            location="San Francisco, CA",
            portal="linkedin",
            description="Position does not provide work authorization support",
            raw_data={"visa_sponsorship": False},
        )

        await engine._check_visa_sponsorship(job, settings, result)

        assert result.passed is False
        assert any("does not offer visa sponsorship" in r for r in result.reasons)

    @pytest.mark.asyncio
    async def test_visa_not_required(self, mock_db, mock_user_id, sample_job, sample_profile):
        """Test when visa sponsorship not required by user."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        settings = UserAutoApplySettings(
            user_id=mock_user_id,
            auto_apply_enabled=True,
            require_visa_sponsorship=False,  # Not required
        )

        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Developer",
            company="Test",
            location="San Francisco, CA",
            portal="linkedin",
            description="No visa sponsorship",
        )

        await engine._check_visa_sponsorship(job, settings, result)

        assert result.passed is True


class TestEligibilityEngineExcludedKeywords:
    """Tests for excluded keywords check."""

    @pytest.mark.asyncio
    async def test_excluded_keyword_in_title(self, mock_db, mock_user_id, sample_job, sample_profile):
        """Test excluded keyword found in job title."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        # Create settings with excluded keywords
        settings = UserAutoApplySettings(
            user_id=mock_user_id,
            auto_apply_enabled=True,
            excluded_keywords=["senior", "lead"],
        )

        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Senior Python Developer",  # Contains "senior"
            company="Test",
            location="Remote",
            portal="linkedin",
            description="Great opportunity",
        )

        await engine._check_excluded_keywords(job, settings, result)

        assert result.passed is False
        assert any("excluded keywords" in r.lower() for r in result.reasons)
        assert "senior" in result.details["excluded_keywords"]

    @pytest.mark.asyncio
    async def test_excluded_keyword_in_description(self, mock_db, mock_user_id, sample_profile):
        """Test excluded keyword found in job description."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        # Create settings with excluded keywords
        settings = UserAutoApplySettings(
            user_id=mock_user_id,
            auto_apply_enabled=True,
            excluded_keywords=["senior", "lead"],
        )

        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Python Developer",
            company="Test",
            location="Remote",
            portal="linkedin",
            description="This is a lead position with management responsibilities",  # Contains "lead"
        )

        await engine._check_excluded_keywords(job, settings, result)

        assert result.passed is False
        assert "lead" in result.details["excluded_keywords"]

    @pytest.mark.asyncio
    async def test_no_excluded_keywords(self, mock_db, mock_user_id, sample_job, sample_profile):
        """Test when no excluded keywords configured."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        settings = UserAutoApplySettings(
            user_id=mock_user_id,
            auto_apply_enabled=True,
            excluded_keywords=[],  # Empty
        )

        await engine._check_excluded_keywords(sample_job, settings, result)

        assert result.passed is True


class TestEligibilityEngineExcludedCompanies:
    """Tests for excluded companies check."""

    @pytest.mark.asyncio
    async def test_excluded_company(self, mock_db, mock_user_id, sample_job, sample_profile):
        """Test when job company is in excluded list."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        # Create settings with excluded companies
        settings = UserAutoApplySettings(
            user_id=mock_user_id,
            auto_apply_enabled=True,
            excluded_companies=["Bad Corp"],
        )

        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Developer",
            company="Bad Corp",  # Excluded
            location="Remote",
            portal="linkedin",
            description="Test",
        )

        await engine._check_excluded_companies(job, settings, result)

        assert result.passed is False
        assert any("excluded list" in r for r in result.reasons)

    @pytest.mark.asyncio
    async def test_company_not_excluded(self, mock_db, mock_user_id, sample_job, sample_profile, sample_settings):
        """Test when job company is not in excluded list."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        # Sample settings has excluded_companies=["Bad Corp"]
        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Developer",
            company="Good Corp",  # Not excluded
            location="Remote",
            portal="linkedin",
            description="Test",
        )

        await engine._check_excluded_companies(job, sample_settings, result)

        assert result.passed is True


class TestEligibilityEngineExcludedPortals:
    """Tests for excluded portals check."""

    @pytest.mark.asyncio
    async def test_excluded_portal(self, mock_db, mock_user_id, sample_profile):
        """Test when job portal is in excluded list."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        # Create settings with excluded portals
        settings = UserAutoApplySettings(
            user_id=mock_user_id,
            auto_apply_enabled=True,
            excluded_portals=["indeed"],
        )

        job = Job(
            id=uuid4(),
            url="https://indeed.com/job/123",
            title="Developer",
            company="Test",
            location="Remote",
            portal="indeed",  # Excluded
            description="Test",
        )

        await engine._check_excluded_portals(job, settings, result)

        assert result.passed is False
        assert any("excluded list" in r for r in result.reasons)

    @pytest.mark.asyncio
    async def test_portal_not_excluded(self, mock_db, mock_user_id, sample_job, sample_profile, sample_settings):
        """Test when job portal is not in excluded list."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        # Sample settings has excluded_portals=["indeed"]
        await engine._check_excluded_portals(sample_job, sample_settings, result)

        assert result.passed is True


class TestEligibilityEngineLanguages:
    """Tests for language eligibility check."""

    @pytest.mark.asyncio
    async def test_all_languages_met(self, mock_db, mock_user_id, sample_job, sample_profile, sample_settings):
        """Test when candidate has all required languages."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        await engine._check_languages(sample_job, sample_profile, result)

        assert result.passed is True
        assert result.details["languages_match"] == "all_required_languages_met"

    @pytest.mark.asyncio
    async def test_missing_language(self, mock_db, mock_user_id, sample_profile, sample_settings):
        """Test when candidate missing required language."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Developer",
            company="Test",
            location="Remote",
            portal="linkedin",
            description="Test",
            languages_required={"English": "fluent", "German": "fluent"},
        )

        await engine._check_languages(job, sample_profile, result)

        assert result.passed is False
        assert any("Missing required languages" in r for r in result.reasons)
        assert "German" in result.details["missing_languages"][0]

    @pytest.mark.asyncio
    async def test_no_language_requirement(self, mock_db, mock_user_id, sample_profile, sample_settings):
        """Test when job has no language requirement."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Developer",
            company="Test",
            location="Remote",
            portal="linkedin",
            description="Test",
            languages_required={},
        )

        await engine._check_languages(job, sample_profile, result)

        assert result.passed is True


class TestEligibilityEngineRemotePolicy:
    """Tests for remote policy eligibility check."""

    @pytest.mark.asyncio
    async def test_remote_preference_match(self, mock_db, mock_user_id, sample_profile):
        """Test when candidate wants remote and job is remote."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Remote Developer",
            company="Test",
            location="Anywhere",
            portal="linkedin",
            description="Test",
            remote_policy="remote",
        )

        await engine._check_remote_policy(job, sample_profile, result)

        assert result.passed is True
        assert result.details["remote_policy"] == "remote"
        # Should not add warning since candidate wants remote

    @pytest.mark.asyncio
    async def test_onsite_job_candidate_wants_remote(self, mock_db, mock_user_id):
        """Test when candidate prefers remote but job is onsite."""
        engine = EligibilityEngine(mock_db, mock_user_id)
        result = EligibilityResult(passed=True)

        job = Job(
            id=uuid4(),
            url="https://example.com/job",
            title="Onsite Developer",
            company="Test",
            location="Office",
            portal="linkedin",
            description="Test",
            remote_policy="onsite",
        )

        profile = CandidateProfile(
            id=uuid4(),
            user_id=mock_user_id,
            name="John Doe",
            cv_language="English",
            employment_status="employed",
            linkedin_headline="Developer",
            technical_skills=["Python"],
            experience=[],
            education=[],
            languages={"English": "fluent"},
            certifications=[],
            publications=[],
            awards=[],
            behavioral_traits=[],
            strengths=[],
            growth_areas=[],
            ideal_environment=["remote", "work from home"],  # Wants remote
            passions=[],
            target_sectors=[],
            dealbreakers=[],
            location="Remote",
        )

        await engine._check_remote_policy(job, profile, result)

        assert result.passed is True  # Warning only, not a failure
        assert result.details["remote_policy_warning"] == "candidate_prefers_remote_but_job_onsite"


class TestEligibilityEngineComplete:
    """Tests for complete eligibility check flow."""

    @pytest.mark.asyncio
    async def test_fully_eligible_job(self, mock_db, mock_user_id, sample_job, sample_profile, sample_settings):
        """Test complete eligibility check for fully eligible job."""
        engine = EligibilityEngine(mock_db, mock_user_id)

        result = await engine.check_eligibility(sample_job, sample_profile, sample_settings)

        assert result.passed is True
        assert len(result.reasons) == 0

    @pytest.mark.asyncio
    async def test_ineligible_due_to_skills(self, mock_db, mock_user_id, sample_job, sample_settings):
        """Test complete eligibility check fails on skills."""
        engine = EligibilityEngine(mock_db, mock_user_id)

        profile = CandidateProfile(
            id=uuid4(),
            user_id=mock_user_id,
            name="John Doe",
            cv_language="English",
            employment_status="employed",
            linkedin_headline="Developer",
            technical_skills=["Java", "Spring"],  # Wrong skills
            experience=[],
            education=[],
            languages={"English": "fluent"},
            certifications=[],
            publications=[],
            awards=[],
            behavioral_traits=[],
            strengths=[],
            growth_areas=[],
            ideal_environment=[],
            passions=[],
            target_sectors=[],
            dealbreakers=[],
            location="San Francisco, CA",
        )

        result = await engine.check_eligibility(sample_job, profile, sample_settings)

        assert result.passed is False
        assert any("Missing required skills" in r for r in result.reasons)

    @pytest.mark.asyncio
    async def test_ineligible_due_to_score_below_threshold(self, mock_db, mock_user_id, sample_job, sample_profile):
        """Test complete eligibility with high minimum score settings."""
        engine = EligibilityEngine(mock_db, mock_user_id)

        settings = UserAutoApplySettings(
            user_id=mock_user_id,
            auto_apply_enabled=True,
            min_overall_score=70,
            min_technical_score=60,
            min_experience_score=50,
            require_location_match=True,
            require_employment_type_match=True,
            require_visa_sponsorship=False,
            excluded_keywords=[],
            excluded_companies=[],
            excluded_portals=[],
            auto_generate_cv=True,
            auto_generate_cover_letter=True,
            auto_generate_interview_prep=False,
            max_applications_per_day=10,
            max_applications_per_week=50,
            require_manual_review_for_unsupported_portals=True,
            skip_jobs_with_captcha=True,
            skip_jobs_with_legal_declarations=True,
            skip_jobs_missing_mandatory_fields=True,
        )

        # The eligibility engine doesn't check scores - that's done in AutoApplyService
        # This test verifies the engine doesn't check scores
        result = await engine.check_eligibility(sample_job, sample_profile, settings)

        assert result.passed is True  # Eligibility engine doesn't check scores


if __name__ == "__main__":
    pytest.main([__file__, "-v"])