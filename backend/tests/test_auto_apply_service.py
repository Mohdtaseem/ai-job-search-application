"""Regression tests for Auto-Apply Service pipeline - aligned with actual implementation."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
from datetime import datetime, timezone, timedelta

from app.services.auto_apply_service import AutoApplyService
from app.models.job import Job, SavedJob, Application, ApplicationStatus, GeneratedDocument
from app.models.profile import CandidateProfile
from app.models.auto_apply import (
    UserAutoApplySettings,
    AutoApplyLog,
    AutoApplyStatus,
)
from app.models.user import User
from app.services.eligibility_engine import EligibilityResult


@pytest.fixture
def mock_db():
    """Mock database session."""
    # Use a regular MagicMock for the session, not AsyncMock
    # This avoids the issue where AsyncMock creates coroutines for attribute access
    db = MagicMock()
    db.add = MagicMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    db.execute = AsyncMock()
    return db


@pytest.fixture
def mock_user_id():
    """Mock user ID."""
    return uuid4()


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


@pytest.fixture
def sample_profile():
    """Create sample candidate profile."""
    return CandidateProfile(
        id=uuid4(),
        user_id=uuid4(),
        name="John Doe",
        cv_language="English",
        employment_status="employed",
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
def sample_saved_job(sample_job, mock_user_id):
    """Create a sample saved job."""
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


class TestAutoApplyServiceSettings:
    """Tests for settings management."""

    @pytest.mark.asyncio
    async def test_get_or_create_settings_creates_defaults(self, mock_db, mock_user_id):
        """Test that settings are created with defaults if not exist."""
        service = AutoApplyService(mock_db, mock_user_id)

        # First call to execute returns None (no existing settings)
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        settings = await service.get_or_create_settings()

        assert settings.user_id == mock_user_id
        # Settings object was created, check that add/commit/refresh were called
        mock_db.add.assert_called_once()
        mock_db.commit.assert_awaited_once()
        mock_db.refresh.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_get_or_create_settings_returns_existing(self, mock_db, mock_user_id, sample_settings):
        """Test that existing settings are returned."""
        service = AutoApplyService(mock_db, mock_user_id)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_settings
        mock_db.execute.return_value = mock_result

        settings = await service.get_or_create_settings()

        assert settings == sample_settings
        mock_db.add.assert_not_called()

    @pytest.mark.asyncio
    async def test_update_settings(self, mock_db, mock_user_id, sample_settings):
        """Test updating settings."""
        service = AutoApplyService(mock_db, mock_user_id)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_settings
        mock_db.execute.return_value = mock_result

        updated = await service.update_settings({"auto_apply_enabled": True, "min_overall_score": 80})

        assert updated.auto_apply_enabled is True
        assert updated.min_overall_score == 80
        mock_db.commit.assert_awaited_once()
        mock_db.refresh.assert_awaited_once()


class TestAutoApplyServiceProcessJobs:
    """Tests for process_newly_discovered_jobs."""

    @pytest.mark.asyncio
    async def test_process_newly_discovered_jobs_disabled(self, mock_db, mock_user_id, sample_settings):
        """Test returns early when auto-apply disabled."""
        service = AutoApplyService(mock_db, mock_user_id)

        sample_settings.auto_apply_enabled = False
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_settings
        mock_db.execute.return_value = mock_result

        result = await service.process_newly_discovered_jobs([uuid4(), uuid4()])

        assert result["processed"] == 0
        assert result["skipped"] == "auto_apply_disabled"

    @pytest.mark.asyncio
    async def test_process_newly_discovered_jobs_rate_limited(self, mock_db, mock_user_id, sample_settings):
        """Test returns early when rate limit exceeded."""
        service = AutoApplyService(mock_db, mock_user_id)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_settings
        mock_db.execute.return_value = mock_result

        with patch.object(service, '_check_rate_limits') as mock_check:
            mock_check.return_value = False

            result = await service.process_newly_discovered_jobs([uuid4()])

            assert result["processed"] == 0
            assert result["skipped"] == "rate_limit_exceeded"

    @pytest.mark.asyncio
    async def test_process_newly_discovered_jobs_processes_multiple(self, mock_db, mock_user_id, sample_settings):
        """Test processing multiple jobs."""
        service = AutoApplyService(mock_db, mock_user_id)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_settings
        mock_db.execute.return_value = mock_result

        with patch.object(service, '_check_rate_limits') as mock_check, \
             patch.object(service, '_process_single_job') as mock_process:

            mock_check.return_value = True
            mock_process.side_effect = [
                {"job_id": str(uuid4()), "status": "applied"},
                {"job_id": str(uuid4()), "status": "skipped", "reason": "below_min_score"},
                {"job_id": str(uuid4()), "status": "failed", "error": "CV generation failed"},
            ]

            job_ids = [uuid4(), uuid4(), uuid4()]
            result = await service.process_newly_discovered_jobs(job_ids)

            assert result["processed"] == 3
            assert result["applied"] == 1
            assert result["skipped"] == 1
            assert result["failed"] == 1
            assert len(result["details"]) == 3


class TestAutoApplyServiceProcessSingleJob:
    """Tests for _process_single_job private method."""

    @pytest.mark.asyncio
    async def test_process_single_job_not_found(self, mock_db, mock_user_id, sample_settings):
        """Test job not found returns skipped."""
        service = AutoApplyService(mock_db, mock_user_id)

        # Mock execute calls in order:
        # 1. Job query - returns None
        # 2. Existing log query - returns None
        # 3. Existing app query - returns None
        # 4. Saved job query - returns None
        job_result = MagicMock()
        job_result.scalar_one_or_none.return_value = None

        empty_result = MagicMock()
        empty_result.scalar_one_or_none.return_value = None

        call_count = [0]
        def execute_side_effect(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] == 1:
                return job_result
            return empty_result
        mock_db.execute.side_effect = execute_side_effect

        job_id = uuid4()
        result = await service._process_single_job(job_id, sample_settings)

        assert result["status"] == "skipped"
        assert result["reason"] == "job_not_found"

    @pytest.mark.asyncio
    async def test_process_single_job_already_processed(self, mock_db, mock_user_id, sample_settings, sample_job):
        """Test already processed job returns skipped."""
        service = AutoApplyService(mock_db, mock_user_id)

        job_result = MagicMock()
        job_result.scalar_one_or_none.return_value = sample_job

        log_result = MagicMock()
        log_result.scalar_one_or_none.return_value = AutoApplyLog(id=uuid4(), user_id=mock_user_id, job_id=sample_job.id)

        empty_result = MagicMock()
        empty_result.scalar_one_or_none.return_value = None

        call_count = [0]
        def execute_side_effect(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] == 1:
                return job_result
            elif call_count[0] == 2:
                return log_result
            return empty_result
        mock_db.execute.side_effect = execute_side_effect

        result = await service._process_single_job(sample_job.id, sample_settings)

        assert result["status"] == "skipped"
        assert result["reason"] == "already_processed"

    @pytest.mark.asyncio
    async def test_process_single_job_already_applied(self, mock_db, mock_user_id, sample_settings, sample_job):
        """Test already applied job returns skipped."""
        service = AutoApplyService(mock_db, mock_user_id)

        job_result = MagicMock()
        job_result.scalar_one_or_none.return_value = sample_job

        log_result = MagicMock()
        log_result.scalar_one_or_none.return_value = None

        app_result = MagicMock()
        app_result.scalar_one_or_none.return_value = Application(id=uuid4(), user_id=mock_user_id, job_id=sample_job.id)

        empty_result = MagicMock()
        empty_result.scalar_one_or_none.return_value = None

        call_count = [0]
        def execute_side_effect(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] == 1:
                return job_result
            elif call_count[0] == 2:
                return log_result
            elif call_count[0] == 3:
                return app_result
            return empty_result
        mock_db.execute.side_effect = execute_side_effect

        result = await service._process_single_job(sample_job.id, sample_settings)

        assert result["status"] == "skipped"
        assert result["reason"] == "already_applied"

    @pytest.mark.asyncio
    async def test_process_single_job_not_ranked(self, mock_db, mock_user_id, sample_settings, sample_job):
        """Test job not ranked returns skipped."""
        service = AutoApplyService(mock_db, mock_user_id)

        job_result = MagicMock()
        job_result.scalar_one_or_none.return_value = sample_job

        log_result = MagicMock()
        log_result.scalar_one_or_none.return_value = None

        app_result = MagicMock()
        app_result.scalar_one_or_none.return_value = None

        saved_result = MagicMock()
        saved_result.scalar_one_or_none.return_value = None  # Not saved/ranked

        call_count = [0]
        def execute_side_effect(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] == 1:
                return job_result
            elif call_count[0] == 2:
                return log_result
            elif call_count[0] == 3:
                return app_result
            elif call_count[0] == 4:
                return saved_result
            return MagicMock()
        mock_db.execute.side_effect = execute_side_effect

        result = await service._process_single_job(sample_job.id, sample_settings)

        assert result["status"] == "skipped"
        assert result["reason"] == "not_ranked"

    @pytest.mark.asyncio
    async def test_process_single_job_below_min_score(self, mock_db, mock_user_id, sample_settings, sample_job, sample_saved_job):
        """Test job below minimum score returns skipped."""
        service = AutoApplyService(mock_db, mock_user_id)

        sample_saved_job.overall_score = 50  # Below threshold of 70

        job_result = MagicMock()
        job_result.scalar_one_or_none.return_value = sample_job

        log_result = MagicMock()
        log_result.scalar_one_or_none.return_value = None

        app_result = MagicMock()
        app_result.scalar_one_or_none.return_value = None

        saved_result = MagicMock()
        saved_result.scalar_one_or_none.return_value = sample_saved_job

        call_count = [0]
        def execute_side_effect(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] == 1:
                return job_result
            elif call_count[0] == 2:
                return log_result
            elif call_count[0] == 3:
                return app_result
            elif call_count[0] == 4:
                return saved_result
            return MagicMock()
        mock_db.execute.side_effect = execute_side_effect

        result = await service._process_single_job(sample_job.id, sample_settings)

        assert result["status"] == "skipped"
        assert result["reason"] == "below_min_score"
        assert result["score"] == 50
        assert result["threshold"] == 70

    @pytest.mark.asyncio
    async def test_process_single_job_no_profile(self, mock_db, mock_user_id, sample_settings, sample_job, sample_saved_job):
        """Test no profile returns failed."""
        service = AutoApplyService(mock_db, mock_user_id)

        job_result = MagicMock()
        job_result.scalar_one_or_none.return_value = sample_job

        log_result = MagicMock()
        log_result.scalar_one_or_none.return_value = None

        app_result = MagicMock()
        app_result.scalar_one_or_none.return_value = None

        saved_result = MagicMock()
        saved_result.scalar_one_or_none.return_value = sample_saved_job

        # Mock AI integration to return None profile
        service.ai_integration.get_user_profile = AsyncMock(return_value=None)

        call_count = [0]
        def execute_side_effect(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] == 1:
                return job_result
            elif call_count[0] == 2:
                return log_result
            elif call_count[0] == 3:
                return app_result
            elif call_count[0] == 4:
                return saved_result
            return MagicMock()
        mock_db.execute.side_effect = execute_side_effect

        result = await service._process_single_job(sample_job.id, sample_settings)

        assert result["status"] == "failed"
        assert result["reason"] == "no_profile"


class TestAutoApplyServiceConfirmAndSubmit:
    """Tests for confirm_and_submit method."""

    @pytest.mark.asyncio
    async def test_confirm_and_submit_log_not_found(self, mock_db, mock_user_id):
        """Test confirm with non-existent log."""
        service = AutoApplyService(mock_db, mock_user_id)

        mock_log_result = MagicMock()
        mock_log_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_log_result

        result = await service.confirm_and_submit(uuid4())

        assert result["success"] is False
        assert result["error"] == "Log not found"

    @pytest.mark.asyncio
    async def test_confirm_and_submit_invalid_status(self, mock_db, mock_user_id):
        """Test confirm from invalid status."""
        service = AutoApplyService(mock_db, mock_user_id)

        log = AutoApplyLog(
            id=uuid4(),
            user_id=mock_user_id,
            job_id=uuid4(),
            status=AutoApplyStatus.SUBMITTED,  # Already submitted
        )

        mock_log_result = MagicMock()
        mock_log_result.scalar_one_or_none.return_value = log
        mock_db.execute.return_value = mock_log_result

        result = await service.confirm_and_submit(log.id)

        assert result["success"] is False
        assert "Cannot submit from status" in result["error"]

    @pytest.mark.asyncio
    async def test_confirm_and_submit_no_application(self, mock_db, mock_user_id):
        """Test confirm with log that has no application."""
        service = AutoApplyService(mock_db, mock_user_id)

        log = AutoApplyLog(
            id=uuid4(),
            user_id=mock_user_id,
            job_id=uuid4(),
            status=AutoApplyStatus.PREPARED,
            application_id=None,
        )

        mock_log_result = MagicMock()
        mock_log_result.scalar_one_or_none.return_value = log
        mock_db.execute.return_value = mock_log_result

        result = await service.confirm_and_submit(log.id)

        assert result["success"] is False
        assert result["error"] == "No application linked to this log"


class TestAutoApplyServicePreparedApplications:
    """Tests for get_prepared_applications."""

    @pytest.mark.asyncio
    async def test_get_prepared_applications_empty(self, mock_db, mock_user_id):
        """Test empty prepared applications list."""
        service = AutoApplyService(mock_db, mock_user_id)

        mock_logs_result = MagicMock()
        mock_logs_result.scalars.return_value.all.return_value = []
        mock_db.execute.return_value = mock_logs_result

        result = await service.get_prepared_applications()

        assert result == []

    @pytest.mark.asyncio
    async def test_get_prepared_applications_returns_data(self, mock_db, mock_user_id):
        """Test returns prepared applications with job and application info."""
        service = AutoApplyService(mock_db, mock_user_id)

        log = AutoApplyLog(
            id=uuid4(),
            user_id=mock_user_id,
            job_id=uuid4(),
            application_id=uuid4(),
            status=AutoApplyStatus.AWAITING_USER_REVIEW,
            created_at=datetime.now(timezone.utc),
            cv_document_id=uuid4(),
            cover_letter_document_id=uuid4(),
        )
        job = Job(id=log.job_id, title="Test Job", company="Test Corp", url="https://example.com/job")
        application = Application(id=log.application_id, status=ApplicationStatus.DRAFT)

        mock_logs_result = MagicMock()
        mock_logs_result.scalars.return_value.all.return_value = [log]

        mock_app_result = MagicMock()
        mock_app_result.scalar_one_or_none.return_value = application

        mock_job_result = MagicMock()
        mock_job_result.scalar_one_or_none.return_value = job

        call_count = [0]
        def execute_side_effect(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] == 1:
                return mock_logs_result
            elif call_count[0] == 2:
                return mock_app_result
            elif call_count[0] == 3:
                return mock_job_result
            return MagicMock()
        mock_db.execute.side_effect = execute_side_effect

        result = await service.get_prepared_applications()

        assert len(result) == 1
        assert result[0]["log_id"] == str(log.id)
        assert result[0]["application_id"] == str(log.application_id)
        assert result[0]["job_title"] == "Test Job"
        assert result[0]["company"] == "Test Corp"
        assert result[0]["status"] == "awaiting_user_review"


class TestAutoApplyServiceLogs:
    """Tests for get_auto_apply_logs."""

    @pytest.mark.asyncio
    async def test_get_auto_apply_logs_with_filters(self, mock_db, mock_user_id):
        """Test getting logs with status filter."""
        service = AutoApplyService(mock_db, mock_user_id)

        log = AutoApplyLog(
            id=uuid4(),
            user_id=mock_user_id,
            job_id=uuid4(),
            status=AutoApplyStatus.SUBMITTED,
            created_at=datetime.now(timezone.utc),
        )

        mock_result = MagicMock()
        mock_result.unique.return_value.scalars.return_value.all.return_value = [log]
        mock_db.execute.return_value = mock_result

        result = await service.get_auto_apply_logs(limit=10, offset=0, status=AutoApplyStatus.SUBMITTED)

        assert len(result) == 1
        assert result[0].status == AutoApplyStatus.SUBMITTED


class TestAutoApplyServiceRetry:
    """Tests for retry_failed_job."""

    @pytest.mark.asyncio
    async def test_retry_failed_job_not_found(self, mock_db, mock_user_id):
        """Test retry non-existent log."""
        service = AutoApplyService(mock_db, mock_user_id)

        mock_log_result = MagicMock()
        mock_log_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_log_result

        result = await service.retry_failed_job(uuid4())

        assert result["success"] is False
        assert result["error"] == "Log not found"

    @pytest.mark.asyncio
    async def test_retry_failed_job_wrong_status(self, mock_db, mock_user_id):
        """Test retry log with wrong status."""
        service = AutoApplyService(mock_db, mock_user_id)

        log = AutoApplyLog(
            id=uuid4(),
            user_id=mock_user_id,
            job_id=uuid4(),
            status=AutoApplyStatus.SUBMITTED,  # Not failed
        )

        mock_log_result = MagicMock()
        mock_log_result.scalar_one_or_none.return_value = log
        mock_db.execute.return_value = mock_log_result

        result = await service.retry_failed_job(log.id)

        assert result["success"] is False
        assert "Can only retry failed or manual-action jobs" in result["error"]

    @pytest.mark.asyncio
    async def test_retry_failed_job_max_retries(self, mock_db, mock_user_id):
        """Test retry when max retries exceeded."""
        service = AutoApplyService(mock_db, mock_user_id)

        log = AutoApplyLog(
            id=uuid4(),
            user_id=mock_user_id,
            job_id=uuid4(),
            status=AutoApplyStatus.FAILED,
            retry_count=3,
            max_retries=3,
        )

        mock_log_result = MagicMock()
        mock_log_result.scalar_one_or_none.return_value = log
        mock_db.execute.return_value = mock_log_result

        result = await service.retry_failed_job(log.id)

        assert result["success"] is False
        assert result["error"] == "Max retries exceeded"


class TestAutoApplyServiceRateLimits:
    """Tests for _check_rate_limits private method."""

    @pytest.mark.asyncio
    async def test_check_rate_limits_daily_ok(self, mock_db, mock_user_id, sample_settings):
        """Test daily rate limit not exceeded."""
        service = AutoApplyService(mock_db, mock_user_id)

        mock_result = MagicMock()
        mock_result.scalar.return_value = 5  # 5 applications today
        mock_db.execute.return_value = mock_result

        result = await service._check_rate_limits(sample_settings)

        assert result is True

    @pytest.mark.asyncio
    async def test_check_rate_limits_daily_exceeded(self, mock_db, mock_user_id, sample_settings):
        """Test daily rate limit exceeded."""
        service = AutoApplyService(mock_db, mock_user_id)

        mock_result = MagicMock()
        mock_result.scalar.return_value = 10  # At limit (10)
        mock_db.execute.return_value = mock_result

        result = await service._check_rate_limits(sample_settings)

        assert result is False

    @pytest.mark.asyncio
    async def test_check_rate_limits_weekly_exceeded(self, mock_db, mock_user_id, sample_settings):
        """Test weekly rate limit exceeded."""
        service = AutoApplyService(mock_db, mock_user_id)

        call_count = [0]
        def mock_execute(*args, **kwargs):
            call_count[0] += 1
            mock_result = MagicMock()
            if call_count[0] == 1:
                mock_result.scalar.return_value = 5  # Daily
            else:
                mock_result.scalar.return_value = 50  # Weekly at limit
            return mock_result
        mock_db.execute.side_effect = mock_execute

        result = await service._check_rate_limits(sample_settings)

        assert result is False


class TestAutoApplyServiceEdgeCases:
    """Tests for edge cases."""

    @pytest.mark.asyncio
    async def test_process_job_auto_apply_disabled(self, mock_db, mock_user_id, sample_job, sample_saved_job, sample_profile):
        """Test when auto-apply is disabled in settings."""
        service = AutoApplyService(mock_db, mock_user_id)

        disabled_settings = UserAutoApplySettings(
            user_id=mock_user_id,
            auto_apply_enabled=False,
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

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = disabled_settings
        mock_db.execute.return_value = mock_result

        with patch.object(service, '_process_single_job') as mock_process:
            result = await service.process_newly_discovered_jobs([sample_job.id])

            assert result["processed"] == 0
            assert result["skipped"] == "auto_apply_disabled"
            mock_process.assert_not_called()


class TestInterviewPrepIntegration:
    """Tests for interview prep generation in auto-apply pipeline."""

    @pytest.mark.asyncio
    async def test_interview_prep_enabled_generates_document(
        self, mock_db, mock_user_id, sample_settings, sample_job, sample_saved_job, sample_profile
    ):
        """Test that interview prep is generated when auto_generate_interview_prep is True."""
        service = AutoApplyService(mock_db, mock_user_id)

        # Enable interview prep generation
        enabled_settings = UserAutoApplySettings(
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
            auto_generate_interview_prep=True,  # ENABLED
            max_applications_per_day=10,
            max_applications_per_week=50,
            require_manual_review_for_unsupported_portals=True,
            skip_jobs_with_captcha=True,
            skip_jobs_with_legal_declarations=True,
            skip_jobs_missing_mandatory_fields=True,
        )

        # Mock initial database queries (job, existing log, existing app, saved job)
        job_result = MagicMock()
        job_result.scalar_one_or_none.return_value = sample_job

        log_result = MagicMock()
        log_result.scalar_one_or_none.return_value = None

        app_result = MagicMock()
        app_result.scalar_one_or_none.return_value = None

        saved_result = MagicMock()
        saved_result.scalar_one_or_none.return_value = sample_saved_job

        call_count = [0]
        def execute_side_effect(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] == 1:
                return job_result
            elif call_count[0] == 2:
                return log_result
            elif call_count[0] == 3:
                return app_result
            elif call_count[0] == 4:
                return saved_result
            return MagicMock()
        mock_db.execute.side_effect = execute_side_effect

        # Mock AI integration to return profile
        service.ai_integration.get_user_profile = AsyncMock(return_value=sample_profile)

        # Mock eligibility engine and document service methods
        with patch.object(service.eligibility_engine, 'check_eligibility') as mock_eligibility, \
             patch.object(service.document_service, 'generate_cv_pdf') as mock_cv, \
             patch.object(service.document_service, 'generate_cover_letter_pdf') as mock_cl, \
             patch.object(service.document_service, 'generate_interview_prep') as mock_prep:

            mock_eligibility.return_value = EligibilityResult(passed=True, reasons=[], details={})

            cv_doc = GeneratedDocument(
                id=uuid4(), user_id=mock_user_id,
                document_type="cv", file_path="/tmp/cv.pdf", content_json={"hash": "abc123"}
            )
            mock_cv.return_value = cv_doc

            cl_doc = GeneratedDocument(
                id=uuid4(), user_id=mock_user_id,
                document_type="cover_letter", file_path="/tmp/cover_letter.pdf", content_json={"hash": "def456"}
            )
            mock_cl.return_value = cl_doc

            prep_doc = GeneratedDocument(
                id=uuid4(), user_id=mock_user_id,
                document_type="interview_prep", file_path="/tmp/interview_prep.pdf", content_json={"hash": "ghi789"}
            )
            mock_prep.return_value = prep_doc

            with patch("app.services.auto_apply_service.get_provider_registry") as registry_factory:
                registry = MagicMock()
                registry.select_submission_provider = AsyncMock(return_value=("manual", "manual", None))
                registry_factory.return_value = registry
                result = await service._process_single_job(sample_job.id, enabled_settings)

            # Verify interview prep was generated
            assert result["status"] == "awaiting_review"
            assert "interview_prep_document_id" in result
            assert result["interview_prep_document_id"] is not None
            assert str(prep_doc.id) == result["interview_prep_document_id"]

            # Verify all three document services were called
            mock_cv.assert_called_once()
            mock_cl.assert_called_once()
            mock_prep.assert_called_once()

    @pytest.mark.asyncio
    async def test_interview_prep_disabled_skips_generation(
        self, mock_db, mock_user_id, sample_settings, sample_job, sample_saved_job, sample_profile
    ):
        """Test that interview prep is NOT generated when auto_generate_interview_prep is False."""
        service = AutoApplyService(mock_db, mock_user_id)

        # Ensure interview prep is disabled (default in sample_settings)
        assert sample_settings.auto_generate_interview_prep is False

        # Mock initial database queries
        job_result = MagicMock()
        job_result.scalar_one_or_none.return_value = sample_job

        log_result = MagicMock()
        log_result.scalar_one_or_none.return_value = None

        app_result = MagicMock()
        app_result.scalar_one_or_none.return_value = None

        saved_result = MagicMock()
        saved_result.scalar_one_or_none.return_value = sample_saved_job

        call_count = [0]
        def execute_side_effect(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] == 1:
                return job_result
            elif call_count[0] == 2:
                return log_result
            elif call_count[0] == 3:
                return app_result
            elif call_count[0] == 4:
                return saved_result
            return MagicMock()
        mock_db.execute.side_effect = execute_side_effect

        # Mock AI integration to return profile
        service.ai_integration.get_user_profile = AsyncMock(return_value=sample_profile)

        with patch.object(service.eligibility_engine, 'check_eligibility') as mock_eligibility, \
             patch.object(service.document_service, 'generate_cv_pdf') as mock_cv, \
             patch.object(service.document_service, 'generate_cover_letter_pdf') as mock_cl, \
             patch.object(service.document_service, 'generate_interview_prep') as mock_prep:

            mock_eligibility.return_value = EligibilityResult(passed=True, reasons=[], details={})

            cv_doc = GeneratedDocument(
                id=uuid4(), user_id=mock_user_id,
                document_type="cv", file_path="/tmp/cv.pdf", content_json={"hash": "abc123"}
            )
            mock_cv.return_value = cv_doc

            cl_doc = GeneratedDocument(
                id=uuid4(), user_id=mock_user_id,
                document_type="cover_letter", file_path="/tmp/cover_letter.pdf", content_json={"hash": "def456"}
            )
            mock_cl.return_value = cl_doc

            with patch("app.services.auto_apply_service.get_provider_registry") as registry_factory:
                registry = MagicMock()
                registry.select_submission_provider = AsyncMock(return_value=("manual", "manual", None))
                registry_factory.return_value = registry
                result = await service._process_single_job(sample_job.id, sample_settings)

            # Verify interview prep was NOT generated
            assert result["status"] == "awaiting_review"
            assert result.get("interview_prep_document_id") is None

            # Verify CV and cover letter were called, but NOT interview prep
            mock_cv.assert_called_once()
            mock_cl.assert_called_once()
            mock_prep.assert_not_called()

    @pytest.mark.asyncio
    async def test_interview_prep_generation_failure_returns_failed(
        self, mock_db, mock_user_id, sample_settings, sample_job, sample_saved_job, sample_profile
    ):
        """Test that interview prep generation failure returns failed status."""
        service = AutoApplyService(mock_db, mock_user_id)

        # Enable interview prep generation
        enabled_settings = UserAutoApplySettings(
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
            auto_generate_interview_prep=True,  # ENABLED
            max_applications_per_day=10,
            max_applications_per_week=50,
            require_manual_review_for_unsupported_portals=True,
            skip_jobs_with_captcha=True,
            skip_jobs_with_legal_declarations=True,
            skip_jobs_missing_mandatory_fields=True,
        )

        # Mock initial database queries
        job_result = MagicMock()
        job_result.scalar_one_or_none.return_value = sample_job

        log_result = MagicMock()
        log_result.scalar_one_or_none.return_value = None

        app_result = MagicMock()
        app_result.scalar_one_or_none.return_value = None

        saved_result = MagicMock()
        saved_result.scalar_one_or_none.return_value = sample_saved_job

        call_count = [0]
        def execute_side_effect(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] == 1:
                return job_result
            elif call_count[0] == 2:
                return log_result
            elif call_count[0] == 3:
                return app_result
            elif call_count[0] == 4:
                return saved_result
            return MagicMock()
        mock_db.execute.side_effect = execute_side_effect

        # Mock AI integration to return profile
        service.ai_integration.get_user_profile = AsyncMock(return_value=sample_profile)

        with patch.object(service.eligibility_engine, 'check_eligibility') as mock_eligibility, \
             patch.object(service.document_service, 'generate_cv_pdf') as mock_cv, \
             patch.object(service.document_service, 'generate_cover_letter_pdf') as mock_cl, \
             patch.object(service.document_service, 'generate_interview_prep') as mock_prep:

            mock_eligibility.return_value = EligibilityResult(passed=True, reasons=[], details={})

            cv_doc = GeneratedDocument(
                id=uuid4(), user_id=mock_user_id,
                document_type="cv", file_path="/tmp/cv.pdf", content_json={"hash": "abc123"}
            )
            mock_cv.return_value = cv_doc

            cl_doc = GeneratedDocument(
                id=uuid4(), user_id=mock_user_id,
                document_type="cover_letter", file_path="/tmp/cover_letter.pdf", content_json={"hash": "def456"}
            )
            mock_cl.return_value = cl_doc

            # Interview prep generation fails
            mock_prep.side_effect = Exception("Interview prep generation failed")

            result = await service._process_single_job(sample_job.id, enabled_settings)

            # Verify interview prep failure returns failed status
            assert result["status"] == "failed"
            assert result["reason"] == "interview_prep_generation_failed"
            # Note: error message is logged but not returned in result (per implementation)

            # Verify CV and cover letter were called, interview prep was called but failed
            mock_cv.assert_called_once()
            mock_cl.assert_called_once()
            mock_prep.assert_called_once()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
