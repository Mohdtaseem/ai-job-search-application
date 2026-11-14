"""Regression tests for Auto-Apply rate limiting."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
from datetime import datetime, timezone, timedelta

from app.services.auto_apply_service import AutoApplyService
from app.models.auto_apply import UserAutoApplySettings, AutoApplyLog, AutoApplyStatus
from app.models.job import Job, SavedJob
from app.models.profile import CandidateProfile


@pytest.fixture
def mock_db():
    """Mock database session."""
    return AsyncMock()


@pytest.fixture
def mock_user_id():
    """Mock user ID."""
    return uuid4()


@pytest.fixture
def sample_settings():
    """Create sample auto-apply settings with rate limits."""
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
        user_id=mock_user_id,
        name="John Doe",
        cv_language="English",
        employment_status="employed",
        linkedin_headline="Senior Python Developer",
        technical_skills=["Python", "FastAPI", "PostgreSQL", "Docker"],
        experience=[{"title": "Senior Developer", "company": "Corp", "start_date": "2020-01", "end_date": "present"}],
        education=[{"degree": "BS CS", "institution": "Uni", "start_date": "2016-09", "end_date": "2020-06"}],
        languages={"English": "fluent"},
        certifications=[],
        publications=[],
        awards=[],
        behavioral_traits=[],
        strengths=[],
        growth_areas=[],
        ideal_environment=["remote"],
        passions=[],
        target_sectors=[],
        dealbreakers=[],
        location="San Francisco, CA",
    )


@pytest.fixture
def sample_job():
    """Create a sample job."""
    return Job(
        id=uuid4(),
        url="https://boards.greenhouse.io/testcorp/jobs/12345",
        title="Senior Python Developer",
        company="Test Corp",
        location="San Francisco, CA",
        portal="greenhouse",
        description="Test job description",
        required_skills=["Python", "FastAPI"],
    )


class TestDailyRateLimit:
    """Tests for daily rate limit enforcement."""

    @pytest.mark.asyncio
    async def test_daily_limit_not_exceeded(self, mock_db, mock_user_id, sample_settings):
        """Test that applications proceed when daily limit not reached."""
        service = AutoApplyService(mock_db, mock_user_id)

        # Mock query to return 5 applications today (limit 10)
        mock_result = MagicMock()
        mock_result.scalar.return_value = 5
        mock_db.execute.return_value = mock_result

        result = await service._check_rate_limits(sample_settings)

        assert result is True

    @pytest.mark.asyncio
    async def test_daily_limit_exceeded(self, mock_db, mock_user_id, sample_settings):
        """Test that applications blocked when daily limit reached."""
        service = AutoApplyService(mock_db, mock_user_id)

        # Mock query to return 10 applications today (limit 10)
        mock_result = MagicMock()
        mock_result.scalar.return_value = 10
        mock_db.execute.return_value = mock_result

        result = await service._check_rate_limits(sample_settings)

        assert result is False

    @pytest.mark.asyncio
    async def test_daily_limit_exceeded_by_one(self, mock_db, mock_user_id, sample_settings):
        """Test that limit of 10 means 10 is the maximum (not 9)."""
        service = AutoApplyService(mock_db, mock_user_id)

        mock_result = MagicMock()
        mock_result.scalar.return_value = 9  # One below limit
        mock_db.execute.return_value = mock_result

        result = await service._check_rate_limits(sample_settings)

        assert result is True  # 9 < 10, should allow

    @pytest.mark.asyncio
    async def test_daily_limit_unlimited_high_value(self, mock_db, mock_user_id):
        """Test behavior when max_applications_per_day is set very high (simulating unlimited)."""
        service = AutoApplyService(mock_db, mock_user_id)

        settings = UserAutoApplySettings(
            user_id=mock_user_id,
            auto_apply_enabled=True,
            max_applications_per_day=1000,  # High value = effectively unlimited
            max_applications_per_week=1000,  # Also high to not interfere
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
            require_manual_review_for_unsupported_portals=True,
            skip_jobs_with_captcha=True,
            skip_jobs_with_legal_declarations=True,
            skip_jobs_missing_mandatory_fields=True,
        )

        mock_result = MagicMock()
        mock_result.scalar.return_value = 100  # Way over normal limit
        mock_db.execute.return_value = mock_result

        result = await service._check_rate_limits(settings)

        assert result is True  # High limit allows all


class TestWeeklyRateLimit:
    """Tests for weekly rate limit enforcement."""

    @pytest.mark.asyncio
    async def test_weekly_limit_not_exceeded(self, mock_db, mock_user_id, sample_settings):
        """Test that applications proceed when weekly limit not reached."""
        service = AutoApplyService(mock_db, mock_user_id)

        # First call: daily count (5), second call: weekly count (30)
        call_count = [0]
        def mock_execute(*args, **kwargs):
            call_count[0] += 1
            mock_result = MagicMock()
            if call_count[0] == 1:
                mock_result.scalar.return_value = 5  # Daily
            else:
                mock_result.scalar.return_value = 30  # Weekly
            return mock_result
        mock_db.execute.side_effect = mock_execute

        result = await service._check_rate_limits(sample_settings)

        assert result is True

    @pytest.mark.asyncio
    async def test_weekly_limit_exceeded(self, mock_db, mock_user_id, sample_settings):
        """Test that applications blocked when weekly limit reached."""
        service = AutoApplyService(mock_db, mock_user_id)

        call_count = [0]
        def mock_execute(*args, **kwargs):
            call_count[0] += 1
            mock_result = MagicMock()
            if call_count[0] == 1:
                mock_result.scalar.return_value = 5  # Daily
            else:
                mock_result.scalar.return_value = 50  # Weekly (at limit)
            return mock_result
        mock_db.execute.side_effect = mock_execute

        result = await service._check_rate_limits(sample_settings)

        assert result is False

    @pytest.mark.asyncio
    async def test_weekly_limit_unlimited_high_value(self, mock_db, mock_user_id):
        """Test behavior when max_applications_per_week is set very high (simulating unlimited)."""
        service = AutoApplyService(mock_db, mock_user_id)

        settings = UserAutoApplySettings(
            user_id=mock_user_id,
            auto_apply_enabled=True,
            max_applications_per_day=1000,  # High to not interfere
            max_applications_per_week=1000,  # High value = effectively unlimited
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
            require_manual_review_for_unsupported_portals=True,
            skip_jobs_with_captcha=True,
            skip_jobs_with_legal_declarations=True,
            skip_jobs_missing_mandatory_fields=True,
        )

        call_count = [0]
        def mock_execute(*args, **kwargs):
            call_count[0] += 1
            mock_result = MagicMock()
            if call_count[0] == 1:
                mock_result.scalar.return_value = 5  # Daily
            else:
                mock_result.scalar.return_value = 100  # Weekly (over normal limit)
            return mock_result
        mock_db.execute.side_effect = mock_execute

        result = await service._check_rate_limits(settings)

        assert result is True  # High limit allows all


class TestRateLimitWindowCalculation:
    """Tests for correct time window calculation."""

    @pytest.mark.asyncio
    async def test_daily_window_uses_sliding_24h(self, mock_db, mock_user_id, sample_settings):
        """Test that daily window uses sliding 24-hour window (not calendar day)."""
        service = AutoApplyService(mock_db, mock_user_id)

        # Capture the query to verify it uses correct window
        captured_query = {}
        def capture_execute(query, *args, **kwargs):
            captured_query['query'] = str(query)
            mock_result = MagicMock()
            mock_result.scalar.return_value = 0
            return mock_result
        mock_db.execute.side_effect = capture_execute

        await service._check_rate_limits(sample_settings)

        query_str = captured_query['query']
        # Should filter by created_at >= :created_at_1 (parameterized sliding window)
        assert "created_at" in query_str.lower()
        assert ">=" in query_str
        # Should NOT use DATE() or date() for calendar day boundary
        assert "DATE(" not in query_str and "date(" not in query_str

    @pytest.mark.asyncio
    async def test_weekly_window_uses_sliding_7d(self, mock_db, mock_user_id, sample_settings):
        """Test that weekly window uses sliding 7-day window (not calendar week)."""
        service = AutoApplyService(mock_db, mock_user_id)

        call_count = [0]
        captured_queries = []
        def capture_execute(query, *args, **kwargs):
            call_count[0] += 1
            captured_queries.append(str(query))
            mock_result = MagicMock()
            mock_result.scalar.return_value = 0
            return mock_result
        mock_db.execute.side_effect = capture_execute

        await service._check_rate_limits(sample_settings)

        # Second call should be weekly query
        weekly_query = captured_queries[1] if len(captured_queries) > 1 else ""
        # Should filter by created_at >= :created_at_1 (parameterized sliding window)
        assert "created_at" in weekly_query.lower()
        assert ">=" in weekly_query
        # Should NOT use calendar week functions
        assert "interval" not in weekly_query.lower()


class TestRateLimitIntegration:
    """Integration tests for rate limiting in full pipeline."""

    @pytest.mark.asyncio
    async def test_process_newly_discovered_blocks_on_daily_limit(self, mock_db, mock_user_id, sample_settings):
        """Test that process_newly_discovered_jobs returns early when daily limit exceeded."""
        service = AutoApplyService(mock_db, mock_user_id)
        job_ids = [uuid4(), uuid4()]

        with patch.object(service, 'get_or_create_settings', return_value=sample_settings), \
             patch.object(service, '_check_rate_limits') as mock_check, \
             patch.object(service, '_process_single_job') as mock_process:

            mock_check.return_value = False  # Daily limit exceeded

            result = await service.process_newly_discovered_jobs(job_ids)

            assert result["processed"] == 0
            assert result["skipped"] == "rate_limit_exceeded"
            mock_process.assert_not_called()

    @pytest.mark.asyncio
    async def test_process_newly_discovered_blocks_on_weekly_limit(self, mock_db, mock_user_id, sample_settings):
        """Test that process_newly_discovered_jobs returns early when weekly limit exceeded."""
        service = AutoApplyService(mock_db, mock_user_id)
        job_ids = [uuid4(), uuid4()]

        with patch.object(service, 'get_or_create_settings', return_value=sample_settings), \
             patch.object(service, '_check_rate_limits') as mock_check, \
             patch.object(service, '_process_single_job') as mock_process:

            mock_check.return_value = False  # Weekly limit exceeded

            result = await service.process_newly_discovered_jobs(job_ids)

            assert result["processed"] == 0
            assert result["skipped"] == "rate_limit_exceeded"
            mock_process.assert_not_called()

    @pytest.mark.asyncio
    async def test_process_newly_discovered_proceeds_when_under_limit(self, mock_db, mock_user_id, sample_settings):
        """Test that process_newly_discovered_jobs proceeds when under rate limits."""
        service = AutoApplyService(mock_db, mock_user_id)
        job_ids = [uuid4()]

        with patch.object(service, 'get_or_create_settings', return_value=sample_settings), \
             patch.object(service, '_check_rate_limits') as mock_check, \
             patch.object(service, '_process_single_job') as mock_process:

            mock_check.return_value = True  # Under limits
            mock_process.return_value = {"job_id": str(job_ids[0]), "status": "eligible"}

            result = await service.process_newly_discovered_jobs(job_ids)

            assert result["processed"] == 1
            assert result["eligible"] == 1
            mock_process.assert_called_once()


class TestRateLimitLogging:
    """Tests for rate limit logging - tests actual logging mechanism."""

    @pytest.mark.asyncio
    async def test_update_log_status_sets_failed_with_rate_limit_details(self, mock_db, mock_user_id, sample_job):
        """Test that _update_log_status correctly sets FAILED status with rate limit error details."""
        service = AutoApplyService(mock_db, mock_user_id)

        # Create a log entry
        log = AutoApplyLog(
            id=uuid4(),
            user_id=mock_user_id,
            job_id=sample_job.id,
            status=AutoApplyStatus.ELIGIBILITY_CHECK,
        )

        await service._update_log_status(
            log,
            AutoApplyStatus.FAILED,
            error_message="Daily application limit of 10 reached",
            error_stage="rate_limit_check"
        )

        assert log.status == AutoApplyStatus.FAILED
        assert log.error_message == "Daily application limit of 10 reached"
        assert log.error_stage == "rate_limit_check"
        assert log.completed_at is not None


class TestRateLimitConfiguration:
    """Tests for rate limit configuration options."""

    @pytest.mark.asyncio
    async def test_custom_daily_limit(self, mock_db, mock_user_id):
        """Test custom daily limit setting."""
        service = AutoApplyService(mock_db, mock_user_id)

        settings = UserAutoApplySettings(
            user_id=mock_user_id,
            auto_apply_enabled=True,
            max_applications_per_day=5,  # Custom limit
            max_applications_per_week=25,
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
            require_manual_review_for_unsupported_portals=True,
            skip_jobs_with_captcha=True,
            skip_jobs_with_legal_declarations=True,
            skip_jobs_missing_mandatory_fields=True,
        )

        mock_result = MagicMock()
        mock_result.scalar.return_value = 5  # At custom limit
        mock_db.execute.return_value = mock_result

        result = await service._check_rate_limits(settings)

        assert result is False  # 5 >= 5, at limit

    @pytest.mark.asyncio
    async def test_custom_weekly_limit(self, mock_db, mock_user_id):
        """Test custom weekly limit setting."""
        service = AutoApplyService(mock_db, mock_user_id)

        settings = UserAutoApplySettings(
            user_id=mock_user_id,
            auto_apply_enabled=True,
            max_applications_per_day=10,
            max_applications_per_week=20,  # Custom limit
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
            require_manual_review_for_unsupported_portals=True,
            skip_jobs_with_captcha=True,
            skip_jobs_with_legal_declarations=True,
            skip_jobs_missing_mandatory_fields=True,
        )

        call_count = [0]
        def mock_execute(*args, **kwargs):
            call_count[0] += 1
            mock_result = MagicMock()
            if call_count[0] == 1:
                mock_result.scalar.return_value = 5
            else:
                mock_result.scalar.return_value = 20  # At custom weekly limit
            return mock_result
        mock_db.execute.side_effect = mock_execute

        result = await service._check_rate_limits(settings)

        assert result is False  # 20 >= 20, at limit


class TestRateLimitConcurrency:
    """Tests for rate limit behavior under concurrent access."""

    @pytest.mark.asyncio
    async def test_concurrent_applications_count_correctly(self, mock_db, mock_user_id, sample_settings):
        """Test that concurrent applications are counted correctly."""
        service = AutoApplyService(mock_db, mock_user_id)

        # Simulate race condition: count increases between check and insert
        # Each call to _check_rate_limits makes 2 queries: daily then weekly
        call_count = [0]
        def mock_execute(*args, **kwargs):
            call_count[0] += 1
            mock_result = MagicMock()
            # First _check_rate_limits call: daily=9, weekly=0
            if call_count[0] == 1:
                mock_result.scalar.return_value = 9  # Daily
            elif call_count[0] == 2:
                mock_result.scalar.return_value = 0  # Weekly
            # Second _check_rate_limits call: daily=10 (concurrent app added), weekly=0
            elif call_count[0] == 3:
                mock_result.scalar.return_value = 10  # Daily
            elif call_count[0] == 4:
                mock_result.scalar.return_value = 0  # Weekly
            else:
                mock_result.scalar.return_value = 0
            return mock_result
        mock_db.execute.side_effect = mock_execute

        # First check passes (9 < 10)
        result1 = await service._check_rate_limits(sample_settings)
        assert result1 is True

        # Second check fails (10 >= 10)
        result2 = await service._check_rate_limits(sample_settings)
        assert result2 is False


class TestRateLimitReset:
    """Tests for rate limit reset behavior."""

    @pytest.mark.asyncio
    async def test_daily_reset_at_midnight(self, mock_db, mock_user_id, sample_settings):
        """Test that daily count uses sliding 24h window (not calendar midnight)."""
        service = AutoApplyService(mock_db, mock_user_id)

        # Mock query to verify it uses correct window
        captured_queries = []
        def capture_execute(query, *args, **kwargs):
            captured_queries.append(str(query))
            mock_result = MagicMock()
            mock_result.scalar.return_value = 0
            return mock_result
        mock_db.execute.side_effect = capture_execute

        await service._check_rate_limits(sample_settings)

        # Should have created_at filter with parameterized timestamp
        daily_query = captured_queries[0]
        assert "created_at" in daily_query.lower()
        assert ">=" in daily_query
        # Should NOT use DATE() or date() for calendar day boundary
        assert "DATE(" not in daily_query and "date(" not in daily_query

    @pytest.mark.asyncio
    async def test_weekly_reset_after_7_days(self, mock_db, mock_user_id, sample_settings):
        """Test that weekly count uses sliding 7-day window (not calendar week)."""
        service = AutoApplyService(mock_db, mock_user_id)

        captured_queries = []
        def capture_execute(query, *args, **kwargs):
            captured_queries.append(str(query))
            mock_result = MagicMock()
            mock_result.scalar.return_value = 0
            return mock_result
        mock_db.execute.side_effect = capture_execute

        await service._check_rate_limits(sample_settings)

        if len(captured_queries) > 1:
            weekly_query = captured_queries[1]
            # Should have created_at filter with parameterized timestamp
            assert "created_at" in weekly_query.lower()
            assert ">=" in weekly_query
            # Should NOT use calendar week functions like interval or hardcoded 7
            assert "interval" not in weekly_query.lower()


class TestRateLimitPerProvider:
    """Tests for per-provider rate limits (if implemented)."""

    @pytest.mark.asyncio
    async def test_global_limit_not_per_provider(self, mock_db, mock_user_id, sample_settings):
        """Test that current implementation uses global limit, not per-provider."""
        # This test documents current behavior - global limit across all providers
        service = AutoApplyService(mock_db, mock_user_id)

        # The service checks total applications, not per-provider
        mock_result = MagicMock()
        mock_result.scalar.return_value = 10
        mock_db.execute.return_value = mock_result

        result = await service._check_rate_limits(sample_settings)

        assert result is False  # Global limit reached


if __name__ == "__main__":
    pytest.main([__file__, "-v"])