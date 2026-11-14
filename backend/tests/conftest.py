"""Pytest configuration and shared fixtures for Auto-Apply tests."""
import sys
from pathlib import Path

# Add project root to Python path so 'tools' module can be imported
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
from datetime import datetime, timezone

# Configure pytest-asyncio
pytest_plugins = ['pytest_asyncio']


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    import asyncio
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def mock_db():
    """Mock database session."""
    return AsyncMock()


@pytest.fixture
def client():
    """Create a TestClient without running database startup for auth error tests."""
    from fastapi.testclient import TestClient
    from app.main import app

    return TestClient(app)


@pytest.fixture
def mock_user_id():
    """Mock user ID."""
    return uuid4()


@pytest.fixture
def sample_profile(mock_user_id):
    """Create sample candidate profile."""
    from app.models.profile import CandidateProfile

    return CandidateProfile(
        id=uuid4(),
        user_id=mock_user_id,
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
        # Required fields for submission
        email="john.doe@example.com",
        phone="+1-555-123-4567",
        linkedin_url="https://linkedin.com/in/johndoe",
        github_url="https://github.com/johndoe",
        portfolio_url="https://johndoe.dev",
        work_authorization="us_citizen",
        visa_status="none",
        notice_period_weeks=4,
        expected_salary_min=150000,
        expected_salary_max=200000,
        salary_currency="USD",
        remote_preference="hybrid",
        willing_to_relocate=False,
        preferred_locations=["San Francisco, CA", "Remote"],
    )


@pytest.fixture
def sample_job():
    """Create a sample job."""
    from app.models.job import Job

    return Job(
        id=uuid4(),
        url="https://boards.greenhouse.io/testcorp/jobs/12345",
        title="Senior Python Developer",
        company="Test Corp",
        location="San Francisco, CA",
        portal="greenhouse",
        description="We are looking for a Senior Python Developer with 5+ years experience. Required skills: Python, FastAPI, PostgreSQL, Docker.",
        raw_data={
            "employment_type": "full-time",
            "visa_sponsorship": True,
            "experience_years": 5,
            "education_level": "bachelor",
            "languages_required": {"English": "fluent"},
            "remote_policy": "hybrid",
            "greenhouse_job_id": "12345",
            "greenhouse_board_token": "testcorp",
        },
        required_skills=["Python", "FastAPI", "PostgreSQL", "Docker"],
        preferred_skills=["AWS", "Kubernetes"],
        experience_years=5,
        education_level="bachelor",
        languages_required={"English": "fluent"},
        remote_policy="hybrid",
    )


@pytest.fixture
def sample_saved_job(mock_user_id, sample_job):
    """Create a sample saved job."""
    from app.models.job import SavedJob

    return SavedJob(
        id=uuid4(),
        user_id=mock_user_id,
        job_id=sample_job.id,
        overall_score=85,
        technical_score=90,
        experience_score=85,
        behavioral_score=80,
        career_score=85,
        verdict="Good Fit",
        strengths=["Python", "FastAPI"],
        gaps=["Rust"],
        location_verdict="PASS",
        language_gate="PASS",
    )


@pytest.fixture
def sample_settings(mock_user_id):
    """Create sample auto-apply settings."""
    from app.models.auto_apply import UserAutoApplySettings

    return UserAutoApplySettings(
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


@pytest.fixture
def sample_documents():
    """Create sample generated document IDs."""
    return {
        "cv_id": uuid4(),
        "cover_letter_id": uuid4(),
        "interview_prep_id": uuid4(),
    }


# Pytest markers for test categorization
def pytest_configure(config):
    """Configure custom pytest markers."""
    config.addinivalue_line("markers", "eligibility: Tests for eligibility engine")
    config.addinivalue_line("markers", "service: Tests for AutoApplyService pipeline")
    config.addinivalue_line("markers", "manual_review: Tests for manual review workflow")
    config.addinivalue_line("markers", "greenhouse: Tests for Greenhouse provider")
    config.addinivalue_line("markers", "ashby: Tests for Ashby provider")
    config.addinivalue_line("markers", "rate_limits: Tests for rate limiting")
    config.addinivalue_line("markers", "provider_registry: Tests for provider registry")
    config.addinivalue_line("markers", "integration: Integration tests")
    config.addinivalue_line("markers", "unit: Unit tests")


# Async fixture support
@pytest_asyncio.fixture
async def async_mock_db():
    """Async mock database session."""
    return AsyncMock()
