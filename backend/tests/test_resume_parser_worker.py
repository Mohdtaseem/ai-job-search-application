"""Tests for Resume Parser Worker Tasks."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4, UUID
from datetime import datetime

from app.worker import parse_resume_task, create_profile_from_resume_task, get_worker_db_session
from app.models.profile import Resume, CandidateProfile
from app.schemas.profile import ProfileCreate


@pytest.fixture
def mock_db():
    """Create a mock database session."""
    db = AsyncMock()
    db.execute = AsyncMock()
    db.commit = AsyncMock()
    db.close = AsyncMock()
    return db


@pytest.fixture
def mock_redis():
    """Create a mock Redis pool."""
    redis = AsyncMock()
    # Mock the enqueue_job to return a job with job_id
    mock_job = MagicMock()
    mock_job.job_id = "test-job-id-123"
    redis.enqueue_job = AsyncMock(return_value=mock_job)
    return redis


@pytest.fixture
def sample_resume():
    """Create a sample resume."""
    return Resume(
        id=uuid4(),
        user_id=uuid4(),
        filename="test_resume.pdf",
        original_filename="resume.pdf",
        file_path="/uploads/resumes/test_resume.pdf",
        file_size=1024,
        content_type="application/pdf",
        extracted_text="Sample resume text",
        parsed_profile_data=None,
        is_processed=False,
        processing_error=None,
        created_at=datetime.now(),
    )


@pytest.fixture
def sample_profile_data():
    """Create sample profile data that matches the ProfileCreate schema."""
    return {
        "name": "John Doe",
        "location": "San Francisco, CA",
        "cv_language": "English",
        "employment_status": "Full-time",
        "linkedin_headline": "Senior Software Engineer",
        "languages": ["English"],
        "education": [
            {
                "degree": "Bachelor of Science",
                "field": "Computer Science",
                "institution": "Stanford University",
                "year_start": 2018,
                "year_end": 2022,
                "thesis": "Distributed Systems",
                "topics": ["Algorithms", "Machine Learning"],
            }
        ],
        "experience": [
            {
                "title": "Software Engineer",
                "company": "TechCorp",
                "location": "San Francisco, CA",
                "start_date": "2022-01",
                "end_date": "Present",
                "responsibilities": ["Built scalable systems", "Led team of 5"],
                "achievements": ["Reduced latency by 50%"],
            }
        ],
        "technical_skills": ["Python", "JavaScript", "AWS", "Docker"],
        "certifications": ["AWS Solutions Architect"],
        "publications": [],
        "awards": [],
        "behavioral_traits": [
            {"trait": "Problem Solving", "description": "Excels at debugging complex issues"}
        ],
        "strengths": ["Problem solving", "Leadership"],
        "growth_areas": ["Public speaking"],
        "ideal_environment": ["Collaborative", "Remote-friendly"],
        "passions": ["Open source", "Mentoring"],
        "target_sectors": [
            {"sector": "Tech", "example_companies": ["Google", "Microsoft"]}
        ],
        "dealbreakers": ["No remote work"],
    }


class TestParseResumeTask:
    """Tests for parse_resume_task."""

    @pytest.mark.asyncio
    async def test_parse_resume_task_success_chains_to_create_profile(
        self, mock_db, mock_redis, sample_resume, sample_profile_data
    ):
        """Test that parse_resume_task successfully enqueues create_profile_from_resume_task."""
        user_id = str(sample_resume.user_id)
        resume_id = str(sample_resume.id)

        # Mock the database query to return the sample resume
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_resume
        mock_db.execute.return_value = mock_result

        # Mock the parser service (imported inside the function)
        with patch('app.services.resume_parser.ResumeParserService') as mock_parser_class:
            mock_parser = AsyncMock()
            mock_parser_class.return_value = mock_parser
            mock_parser.parse_resume = AsyncMock(return_value=sample_profile_data)
            mock_parser.close = AsyncMock()

            # Mock get_redis_pool to return our mock redis
            with patch('app.worker.get_redis_pool', return_value=mock_redis):
                # Mock get_worker_db_session to return our mock db
                with patch('app.worker.get_worker_db_session', return_value=mock_db):
                    ctx = {}
                    result = await parse_resume_task(ctx, resume_id, user_id)

        # Verify the result
        assert result["status"] == "success"
        assert result["profile_data"] == sample_profile_data
        assert result["next_task"] == "create_profile_from_resume_task"

        # Verify the resume was updated with parsed_profile_data
        assert sample_resume.parsed_profile_data == sample_profile_data
        mock_db.commit.assert_called()

        # Verify the chained task was enqueued
        mock_redis.enqueue_job.assert_called_once_with(
            "create_profile_from_resume_task",
            resume_id,
            user_id,
        )

    @pytest.mark.asyncio
    async def test_parse_resume_task_fails_when_enqueue_fails(
        self, mock_db, sample_resume, sample_profile_data
    ):
        """Test that parse_resume_task fails when enqueue_job raises an exception."""
        user_id = str(sample_resume.user_id)
        resume_id = str(sample_resume.id)

        # Mock the database query to return the sample resume
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_resume
        mock_db.execute.return_value = mock_result

        # Mock the parser service (imported inside the function)
        with patch('app.services.resume_parser.ResumeParserService') as mock_parser_class:
            mock_parser = AsyncMock()
            mock_parser_class.return_value = mock_parser
            mock_parser.parse_resume = AsyncMock(return_value=sample_profile_data)
            mock_parser.close = AsyncMock()

            # Mock get_redis_pool to return a redis that raises on enqueue_job
            mock_redis_fail = AsyncMock()
            mock_redis_fail.enqueue_job = AsyncMock(side_effect=Exception("Redis connection failed"))
            with patch('app.worker.get_redis_pool', return_value=mock_redis_fail):
                with patch('app.worker.get_worker_db_session', return_value=mock_db):
                    ctx = {}
                    result = await parse_resume_task(ctx, resume_id, user_id)

        # Verify the result is an error (not success)
        assert result["status"] == "error"
        assert "Failed to enqueue profile creation task" in result["message"]

    @pytest.mark.asyncio
    async def test_parse_resume_task_fails_when_parser_returns_none(
        self, mock_db, mock_redis, sample_resume
    ):
        """Test that parse_resume_task fails when parser returns None."""
        user_id = str(sample_resume.user_id)
        resume_id = str(sample_resume.id)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_resume
        mock_db.execute.return_value = mock_result

        with patch('app.services.resume_parser.ResumeParserService') as mock_parser_class:
            mock_parser = AsyncMock()
            mock_parser_class.return_value = mock_parser
            mock_parser.parse_resume = AsyncMock(return_value=None)
            mock_parser.close = AsyncMock()

            with patch('app.worker.get_redis_pool', return_value=mock_redis):
                with patch('app.worker.get_worker_db_session', return_value=mock_db):
                    ctx = {}
                    result = await parse_resume_task(ctx, resume_id, user_id)

        assert result["status"] == "error"
        assert "no profile data extracted" in result["message"]


class TestCreateProfileFromResumeTask:
    """Tests for create_profile_from_resume_task."""

    @pytest.mark.asyncio
    async def test_create_profile_from_resume_task_success(
        self, mock_db, sample_resume, sample_profile_data
    ):
        """Test successful profile creation from parsed resume data."""
        user_id = str(sample_resume.user_id)
        resume_id = str(sample_resume.id)

        # Set parsed_profile_data on the resume
        sample_resume.parsed_profile_data = sample_profile_data

        # Mock the database query to return the sample resume
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_resume
        mock_db.execute.return_value = mock_result

        # Mock ProfileService.upsert_profile to return a profile
        mock_profile = CandidateProfile(
            id=uuid4(),
            user_id=sample_resume.user_id,
            name="John Doe",
            location="San Francisco, CA",
            languages=["English"],
            cv_language="English",
            employment_status="Full-time",
            linkedin_headline="Senior Software Engineer",
            education=[],
            experience=[],
            technical_skills=[],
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
            is_active=True,
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )

        with patch('app.services.profile_service.ProfileService') as mock_profile_service_class:
            mock_profile_service = AsyncMock()
            mock_profile_service_class.return_value = mock_profile_service
            mock_profile_service.upsert_profile = AsyncMock(return_value=mock_profile)

            with patch('app.worker.get_worker_db_session', return_value=mock_db):
                ctx = {}
                result = await create_profile_from_resume_task(ctx, resume_id, user_id)

        # Verify the result
        assert result["status"] == "success"
        assert "profile_id" in result
        assert result["user_id"] == user_id

        # Verify upsert_profile was called
        mock_profile_service.upsert_profile.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_profile_from_resume_task_fails_when_resume_not_found(
        self, mock_db
    ):
        """Test failure when resume is not found."""
        user_id = str(uuid4())
        resume_id = str(uuid4())

        # Mock the database query to return None (resume not found)
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        with patch('app.worker.get_worker_db_session', return_value=mock_db):
            ctx = {}
            result = await create_profile_from_resume_task(ctx, resume_id, user_id)

        assert result["status"] == "error"
        assert "Resume not found" in result["message"]

    @pytest.mark.asyncio
    async def test_create_profile_from_resume_task_fails_when_no_parsed_data(
        self, mock_db, sample_resume
    ):
        """Test failure when resume has no parsed profile data."""
        user_id = str(sample_resume.user_id)
        resume_id = str(sample_resume.id)

        # parsed_profile_data is None
        sample_resume.parsed_profile_data = None

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_resume
        mock_db.execute.return_value = mock_result

        with patch('app.worker.get_worker_db_session', return_value=mock_db):
            ctx = {}
            result = await create_profile_from_resume_task(ctx, resume_id, user_id)

        assert result["status"] == "error"
        assert "No parsed profile data found" in result["message"]


class TestResumeParserTaskChain:
    """Integration-style tests for the full resume parser task chain."""

    @pytest.mark.asyncio
    async def test_full_chain_parse_then_create_profile(
        self, mock_db, mock_redis, sample_resume, sample_profile_data
    ):
        """Test the full chain: parse_resume_task -> create_profile_from_resume_task."""
        user_id = str(sample_resume.user_id)
        resume_id = str(sample_resume.id)

        # Setup for parse_resume_task
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_resume
        mock_db.execute.return_value = mock_result

        with patch('app.services.resume_parser.ResumeParserService') as mock_parser_class:
            mock_parser = AsyncMock()
            mock_parser_class.return_value = mock_parser
            mock_parser.parse_resume = AsyncMock(return_value=sample_profile_data)
            mock_parser.close = AsyncMock()

            with patch('app.worker.get_redis_pool', return_value=mock_redis):
                with patch('app.worker.get_worker_db_session', return_value=mock_db):
                    ctx = {}
                    parse_result = await parse_resume_task(ctx, resume_id, user_id)

        # Verify parse task succeeded and enqueued the next task
        assert parse_result["status"] == "success"
        assert parse_result["next_task"] == "create_profile_from_resume_task"
        mock_redis.enqueue_job.assert_called_once_with(
            "create_profile_from_resume_task",
            resume_id,
            user_id,
        )

        # Now test the create_profile_from_resume_task
        # Update the mock to return the resume with parsed_profile_data
        sample_resume.parsed_profile_data = sample_profile_data
        mock_result.scalar_one_or_none.return_value = sample_resume

        mock_profile = CandidateProfile(
            id=uuid4(),
            user_id=sample_resume.user_id,
            name="John Doe",
            location="San Francisco, CA",
            languages=["English"],
            cv_language="English",
            employment_status="Full-time",
            linkedin_headline="Senior Software Engineer",
            education=[],
            experience=[],
            technical_skills=[],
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
            is_active=True,
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )

        with patch('app.services.profile_service.ProfileService') as mock_profile_service_class:
            mock_profile_service = AsyncMock()
            mock_profile_service_class.return_value = mock_profile_service
            mock_profile_service.upsert_profile = AsyncMock(return_value=mock_profile)

            with patch('app.worker.get_worker_db_session', return_value=mock_db):
                ctx = {}
                create_result = await create_profile_from_resume_task(ctx, resume_id, user_id)

        # Verify create task succeeded
        assert create_result["status"] == "success"
        assert "profile_id" in create_result
        assert create_result["user_id"] == user_id
        mock_profile_service.upsert_profile.assert_called_once()