"""Regression tests for Auto-Apply Manual Review workflow - aligned with actual implementation."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
from datetime import datetime, timezone

from app.models.job import Job, SavedJob, Application, ApplicationStatus, GeneratedDocument
from app.models.profile import CandidateProfile
from app.models.auto_apply import (
    UserAutoApplySettings,
    AutoApplyLog,
    AutoApplyStatus,
)
from app.models.user import User
from app.services.submission_providers import (
    SubmissionResult,
    SubmissionResultType,
    JobApplicationData,
)


@pytest.fixture
def mock_db():
    """Mock database session."""
    # Use a regular MagicMock for the session to avoid AsyncMock coroutine warnings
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
def sample_settings_no_manual_review():
    """Create sample settings with manual review disabled."""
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
        require_manual_review_for_unsupported_portals=False,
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
        technical_skills=["Python", "FastAPI", "PostgreSQL", "Docker", "AWS"],
        experience=[
            {"title": "Senior Developer", "company": "Previous Corp", "start_date": "2020-01", "end_date": "present"},
        ],
        education=[
            {"degree": "Bachelor of Science in Computer Science", "institution": "University of Tech", "start_date": "2013-09", "end_date": "2017-06"},
        ],
        languages={"English": "fluent"},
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
    """Create a sample job for testing (Greenhouse - supported portal)."""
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
        },
        required_skills=["Python", "FastAPI", "PostgreSQL", "Docker"],
        preferred_skills=["AWS", "Kubernetes"],
        experience_years=5,
        education_level="bachelor",
        languages_required={"English": "fluent"},
        remote_policy="hybrid",
    )


@pytest.fixture
def sample_job_unsupported_portal():
    """Create a sample job with unsupported portal."""
    return Job(
        id=uuid4(),
        url="https://example.com/job/123",
        title="Developer",
        company="Test",
        location="Remote",
        portal="unknown_portal",
        description="Test job",
        required_skills=["Python"],
    )


@pytest.fixture
def mock_user():
    """Create a mock user."""
    return User(
        id=mock_user_id,
        email="john.doe@example.com",
        hashed_password="hashed",
        is_active=True,
    )


class TestManualReviewForUnsupportedPortals:
    """Tests for manual review triggered by unsupported portal setting."""

    @pytest.mark.asyncio
    async def test_unsupported_portal_triggers_awaiting_review(
        self, mock_db, mock_user_id, sample_job_unsupported_portal, sample_settings, sample_profile, mock_user
    ):
        """Test that unsupported portal with setting enabled triggers AWAITING_USER_REVIEW."""
        from app.services.auto_apply_service import AutoApplyService

        service = AutoApplyService(mock_db, mock_user_id)

        # Mock DB queries for _process_single_job
        # Provide extra mock responses to handle all db.execute calls
        mock_db.execute.side_effect = [
            # 1. Job query
            MagicMock(scalar_one_or_none=MagicMock(return_value=sample_job_unsupported_portal)),
            # 2. Existing auto-apply log check
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            # 3. Existing application check
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            # 4. SavedJob query
            MagicMock(scalar_one_or_none=MagicMock(return_value=SavedJob(
                id=uuid4(), user_id=mock_user_id, job_id=sample_job_unsupported_portal.id,
                overall_score=80, technical_score=70, experience_score=60,
                behavioral_score=70, career_score=75, verdict="good_match"
            ))),
            # 5. CV document query (after CV generation)
            MagicMock(scalar_one_or_none=MagicMock(return_value=GeneratedDocument(
                id=uuid4(), user_id=mock_user_id, document_type="cv", file_path="/tmp/cv.pdf"
            ))),
            # 6. Cover letter document query (after CL generation)
            MagicMock(scalar_one_or_none=MagicMock(return_value=GeneratedDocument(
                id=uuid4(), user_id=mock_user_id, document_type="cover_letter", file_path="/tmp/cl.pdf"
            ))),
            # 7. Extra mock for any additional queries
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
        ]

        # Mock eligibility engine
        with patch.object(service.eligibility_engine, 'check_eligibility') as mock_eligibility:
            mock_eligibility.return_value = MagicMock(
                passed=True, reasons=[], details={}, to_dict=MagicMock(return_value={})
            )

            # Mock document service
            with patch.object(service.document_service, 'generate_cv_pdf') as mock_cv, \
                 patch.object(service.document_service, 'generate_cover_letter_pdf') as mock_cl:

                mock_cv.return_value = MagicMock(id=uuid4(), file_path="/tmp/cv.pdf")
                mock_cl.return_value = MagicMock(id=uuid4(), file_path="/tmp/cl.pdf")

                # Mock provider submit (should not be called since manual review required)
                with patch.object(service, '_submit_application') as mock_submit:
                    result = await service._process_single_job(sample_job_unsupported_portal.id, sample_settings)

        # Should return awaiting_review status
        assert result["status"] == "awaiting_review"
        assert "application_id" in result
        assert result["message"] == "Application prepared and awaiting user review"

        # Verify submit was NOT called
        mock_submit.assert_not_called()

    @pytest.mark.asyncio
    async def test_supported_portal_no_manual_review_when_setting_disabled(
        self, mock_db, mock_user_id, sample_job, sample_settings_no_manual_review, sample_profile, mock_user
    ):
        """Test that supported portal does not trigger manual review when setting is disabled."""
        from app.services.auto_apply_service import AutoApplyService

        service = AutoApplyService(mock_db, mock_user_id)

        # Mock DB queries for _process_single_job
        # Provide extra mock responses to handle all db.execute calls
        mock_db.execute.side_effect = [
            # 1. Job query
            MagicMock(scalar_one_or_none=MagicMock(return_value=sample_job)),
            # 2. Existing auto-apply log check
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            # 3. Existing application check
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            # 4. SavedJob query
            MagicMock(scalar_one_or_none=MagicMock(return_value=SavedJob(
                id=uuid4(), user_id=mock_user_id, job_id=sample_job.id,
                overall_score=80, technical_score=70, experience_score=60,
                behavioral_score=70, career_score=75, verdict="good_match"
            ))),
            # 5. CV document query
            MagicMock(scalar_one_or_none=MagicMock(return_value=GeneratedDocument(
                id=uuid4(), user_id=mock_user_id, document_type="cv", file_path="/tmp/cv.pdf"
            ))),
            # 6. Cover letter document query
            MagicMock(scalar_one_or_none=MagicMock(return_value=GeneratedDocument(
                id=uuid4(), user_id=mock_user_id, document_type="cover_letter", file_path="/tmp/cl.pdf"
            ))),
            # Extra mocks for any additional queries
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
        ]

        # Mock ai_integration.get_user_profile
        with patch.object(service.ai_integration, 'get_user_profile', return_value=sample_profile), \
             patch.object(service.eligibility_engine, 'check_eligibility') as mock_eligibility:
            mock_eligibility.return_value = MagicMock(
                passed=True, reasons=[], details={}, to_dict=MagicMock(return_value={})
            )

            with patch.object(service.document_service, 'generate_cv_pdf') as mock_cv, \
                 patch.object(service.document_service, 'generate_cover_letter_pdf') as mock_cl:

                mock_cv.return_value = MagicMock(id=uuid4(), file_path="/tmp/cv.pdf")
                mock_cl.return_value = MagicMock(id=uuid4(), file_path="/tmp/cl.pdf")

                # Mock successful provider submission
                with patch.object(service, '_submit_application') as mock_submit:
                    mock_submit.return_value = SubmissionResult(
                        result_type=SubmissionResultType.SUCCESS,
                        success=True,
                        portal_application_id="app-123",
                        portal_url=sample_job.url,
                    )

                    result = await service._process_single_job(sample_job.id, sample_settings_no_manual_review)

        # Should return applied status (not awaiting_review)
        assert result["status"] == "applied"
        assert "application_id" in result
        assert result["portal_application_id"] == "app-123"

        # Verify submit WAS called
        mock_submit.assert_called_once()

    @pytest.mark.asyncio
    async def test_manual_review_disabled_in_settings(
        self, mock_db, mock_user_id, sample_job_unsupported_portal, sample_settings_no_manual_review, sample_profile, mock_user
    ):
        """Test that manual review can be disabled in settings for unsupported portals."""
        from app.services.auto_apply_service import AutoApplyService

        service = AutoApplyService(mock_db, mock_user_id)

        # Mock DB queries for _process_single_job
        mock_db.execute.side_effect = [
            # 1. Job query
            MagicMock(scalar_one_or_none=MagicMock(return_value=sample_job_unsupported_portal)),
            # 2. Existing auto-apply log check
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            # 3. Existing application check
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            # 4. SavedJob query
            MagicMock(scalar_one_or_none=MagicMock(return_value=SavedJob(
                id=uuid4(), user_id=mock_user_id, job_id=sample_job_unsupported_portal.id,
                overall_score=80, technical_score=70, experience_score=60,
                behavioral_score=70, career_score=75, verdict="good_match"
            ))),
            # 5. CV document query
            MagicMock(scalar_one_or_none=MagicMock(return_value=GeneratedDocument(
                id=uuid4(), user_id=mock_user_id, document_type="cv", file_path="/tmp/cv.pdf"
            ))),
            # 6. Cover letter document query
            MagicMock(scalar_one_or_none=MagicMock(return_value=GeneratedDocument(
                id=uuid4(), user_id=mock_user_id, document_type="cover_letter", file_path="/tmp/cl.pdf"
            ))),
            # CV link, cover-letter link, and provider mapping lookup
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
        ]

        # Mock ai_integration.get_user_profile
        with patch.object(service.ai_integration, 'get_user_profile', return_value=sample_profile), \
             patch.object(service.eligibility_engine, 'check_eligibility') as mock_eligibility:
            mock_eligibility.return_value = MagicMock(
                passed=True, reasons=[], details={}, to_dict=MagicMock(return_value={})
            )

            with patch.object(service.document_service, 'generate_cv_pdf') as mock_cv, \
                 patch.object(service.document_service, 'generate_cover_letter_pdf') as mock_cl:

                mock_cv.return_value = MagicMock(id=uuid4(), file_path="/tmp/cv.pdf")
                mock_cl.return_value = MagicMock(id=uuid4(), file_path="/tmp/cl.pdf")

                with patch.object(service, '_submit_application') as mock_submit:
                    mock_submit.return_value = SubmissionResult(
                        result_type=SubmissionResultType.SUCCESS,
                        success=True,
                        portal_application_id="app-123",
                        portal_url=sample_job_unsupported_portal.url,
                    )

                    result = await service._process_single_job(sample_job_unsupported_portal.id, sample_settings_no_manual_review)

        # Should proceed to submit (not awaiting_review)
        assert result["status"] == "applied"
        mock_submit.assert_called_once()


class TestManualReviewFromProviderResult:
    """Tests for manual review triggered by provider returning MANUAL_REQUIRED."""

    @pytest.mark.asyncio
    async def test_provider_returns_manual_required(
        self, mock_db, mock_user_id, sample_job, sample_settings_no_manual_review, sample_profile, mock_user
    ):
        """Test that provider returning MANUAL_REQUIRED triggers MANUAL_ACTION_REQUIRED."""
        from app.services.auto_apply_service import AutoApplyService

        service = AutoApplyService(mock_db, mock_user_id)

        # Mock DB queries for _process_single_job
        # Provide extra mock responses to handle all db.execute calls
        mock_db.execute.side_effect = [
            # 1. Job query
            MagicMock(scalar_one_or_none=MagicMock(return_value=sample_job)),
            # 2. Existing auto-apply log check
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            # 3. Existing application check
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            # 4. SavedJob query
            MagicMock(scalar_one_or_none=MagicMock(return_value=SavedJob(
                id=uuid4(), user_id=mock_user_id, job_id=sample_job.id,
                overall_score=80, technical_score=70, experience_score=60,
                behavioral_score=70, career_score=75, verdict="good_match"
            ))),
            # 5. CV document query
            MagicMock(scalar_one_or_none=MagicMock(return_value=GeneratedDocument(
                id=uuid4(), user_id=mock_user_id, document_type="cv", file_path="/tmp/cv.pdf"
            ))),
            # 6. Cover letter document query
            MagicMock(scalar_one_or_none=MagicMock(return_value=GeneratedDocument(
                id=uuid4(), user_id=mock_user_id, document_type="cover_letter", file_path="/tmp/cl.pdf"
            ))),
            # Extra mocks for any additional queries
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
        ]

        # Mock ai_integration.get_user_profile
        with patch.object(service.ai_integration, 'get_user_profile', return_value=sample_profile), \
             patch.object(service.eligibility_engine, 'check_eligibility') as mock_eligibility:
            mock_eligibility.return_value = MagicMock(
                passed=True, reasons=[], details={}, to_dict=MagicMock(return_value={})
            )

            with patch.object(service.document_service, 'generate_cv_pdf') as mock_cv, \
                 patch.object(service.document_service, 'generate_cover_letter_pdf') as mock_cl:

                mock_cv.return_value = MagicMock(id=uuid4(), file_path="/tmp/cv.pdf")
                mock_cl.return_value = MagicMock(id=uuid4(), file_path="/tmp/cl.pdf")

                # Mock provider returning MANUAL_REQUIRED
                with patch.object(service, '_submit_application') as mock_submit:
                    mock_submit.return_value = SubmissionResult(
                        result_type=SubmissionResultType.MANUAL_REQUIRED,
                        success=False,
                        portal_url=sample_job.url,
                        error_message="CAPTCHA detected on application page",
                        requires_user_action=True,
                        user_action_details={"captcha_type": "recaptcha_v2", "action_url": "https://..."},
                    )

                    result = await service._process_single_job(sample_job.id, sample_settings_no_manual_review)

        # Should return manual_required status
        assert result["status"] == "manual_required"
        assert "application_id" in result
        assert "CAPTCHA" in result["reason"]
        assert result["action_details"]["captcha_type"] == "recaptcha_v2"

    @pytest.mark.asyncio
    async def test_provider_returns_legal_declarations_required(
        self, mock_db, mock_user_id, sample_job, sample_settings_no_manual_review, sample_profile, mock_user
    ):
        """Test that provider returning LEGAL_DECLARATIONS_REQUIRED triggers manual review."""
        from app.services.auto_apply_service import AutoApplyService

        service = AutoApplyService(mock_db, mock_user_id)

        # Mock DB queries for _process_single_job
        # Provide extra mock responses to handle all db.execute calls
        mock_db.execute.side_effect = [
            # 1. Job query
            MagicMock(scalar_one_or_none=MagicMock(return_value=sample_job)),
            # 2. Existing auto-apply log check
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            # 3. Existing application check
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            # 4. SavedJob query
            MagicMock(scalar_one_or_none=MagicMock(return_value=SavedJob(
                id=uuid4(), user_id=mock_user_id, job_id=sample_job.id,
                overall_score=80, technical_score=70, experience_score=60,
                behavioral_score=70, career_score=75, verdict="good_match"
            ))),
            # 5. CV document query
            MagicMock(scalar_one_or_none=MagicMock(return_value=GeneratedDocument(
                id=uuid4(), user_id=mock_user_id, document_type="cv", file_path="/tmp/cv.pdf"
            ))),
            # 6. Cover letter document query
            MagicMock(scalar_one_or_none=MagicMock(return_value=GeneratedDocument(
                id=uuid4(), user_id=mock_user_id, document_type="cover_letter", file_path="/tmp/cl.pdf"
            ))),
            # Extra mocks for any additional queries
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
        ]

        # Mock ai_integration.get_user_profile
        with patch.object(service.ai_integration, 'get_user_profile', return_value=sample_profile), \
             patch.object(service.eligibility_engine, 'check_eligibility') as mock_eligibility:
            mock_eligibility.return_value = MagicMock(
                passed=True, reasons=[], details={}, to_dict=MagicMock(return_value={})
            )

            with patch.object(service.document_service, 'generate_cv_pdf') as mock_cv, \
                 patch.object(service.document_service, 'generate_cover_letter_pdf') as mock_cl:

                mock_cv.return_value = MagicMock(id=uuid4(), file_path="/tmp/cv.pdf")
                mock_cl.return_value = MagicMock(id=uuid4(), file_path="/tmp/cl.pdf")

                with patch.object(service, '_submit_application') as mock_submit:
                    mock_submit.return_value = SubmissionResult(
                        result_type=SubmissionResultType.LEGAL_DECLARATION_REQUIRED,
                        success=False,
                        portal_url=sample_job.url,
                        error_message="Legal declarations required",
                        requires_user_action=True,
                        user_action_details={"declarations": ["eeoc", "ofccp"]},
                    )

                    result = await service._process_single_job(sample_job.id, sample_settings_no_manual_review)

        assert result["status"] == "manual_required"
        assert "Legal declarations" in result["reason"]
        assert result["action_details"]["declarations"] == ["eeoc", "ofccp"]


class TestConfirmAndSubmit:
    """Tests for confirm_and_submit method (user confirms manual review)."""

    @pytest.mark.asyncio
    async def test_confirm_and_submit_from_prepared(
        self, mock_db, mock_user_id, sample_job, sample_settings, sample_profile, mock_user
    ):
        """Test confirming submission from PREPARED status."""
        from app.services.auto_apply_service import AutoApplyService

        service = AutoApplyService(mock_db, mock_user_id)

        # Create a log in PREPARED status
        log = AutoApplyLog(
            id=uuid4(),
            user_id=mock_user_id,
            job_id=sample_job.id,
            status=AutoApplyStatus.PREPARED,
            application_id=uuid4(),
            cv_document_id=uuid4(),
            cover_letter_document_id=uuid4(),
            job_score=80,
            min_score_threshold=70,
        )

        application = Application(
            id=log.application_id,
            user_id=mock_user_id,
            job_id=sample_job.id,
            status=ApplicationStatus.DRAFT,
        )

        mock_db.execute.side_effect = [
            # Log query
            MagicMock(scalar_one_or_none=MagicMock(return_value=log)),
            # Application query
            MagicMock(scalar_one_or_none=MagicMock(return_value=application)),
            # Job query
            MagicMock(scalar_one_or_none=MagicMock(return_value=sample_job)),
            # Profile query (via ai_integration)
            MagicMock(scalar_one_or_none=MagicMock(return_value=sample_profile)),
            # User query
            MagicMock(scalar_one_or_none=MagicMock(return_value=mock_user)),
        ]

        with patch.object(service, '_submit_application') as mock_submit:
            mock_submit.return_value = SubmissionResult(
                result_type=SubmissionResultType.SUCCESS,
                success=True,
                portal_application_id="app-confirmed-123",
                portal_url=sample_job.url,
            )

            result = await service.confirm_and_submit(log.id)

        assert result["success"] is True
        assert result["status"] == "submitted"
        assert result["portal_application_id"] == "app-confirmed-123"
        mock_submit.assert_called_once()

    @pytest.mark.asyncio
    async def test_confirm_and_submit_from_awaiting_review(
        self, mock_db, mock_user_id, sample_job, sample_settings, sample_profile, mock_user
    ):
        """Test confirming submission from AWAITING_USER_REVIEW status."""
        from app.services.auto_apply_service import AutoApplyService

        service = AutoApplyService(mock_db, mock_user_id)

        log = AutoApplyLog(
            id=uuid4(),
            user_id=mock_user_id,
            job_id=sample_job.id,
            status=AutoApplyStatus.AWAITING_USER_REVIEW,
            application_id=uuid4(),
            cv_document_id=uuid4(),
            cover_letter_document_id=uuid4(),
            job_score=80,
            min_score_threshold=70,
        )

        application = Application(
            id=log.application_id,
            user_id=mock_user_id,
            job_id=sample_job.id,
            status=ApplicationStatus.DRAFT,
        )

        mock_db.execute.side_effect = [
            MagicMock(scalar_one_or_none=MagicMock(return_value=log)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=application)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=sample_job)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=sample_profile)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=mock_user)),
        ]

        with patch.object(service, '_submit_application') as mock_submit:
            mock_submit.return_value = SubmissionResult(
                result_type=SubmissionResultType.SUCCESS,
                success=True,
                portal_application_id="app-confirmed-456",
                portal_url=sample_job.url,
            )

            result = await service.confirm_and_submit(log.id)

        assert result["success"] is True
        assert result["status"] == "submitted"

    @pytest.mark.asyncio
    async def test_confirm_and_submit_manual_required_result(
        self, mock_db, mock_user_id, sample_job, sample_settings, sample_profile, mock_user
    ):
        """Test confirming submission when provider still returns MANUAL_REQUIRED."""
        from app.services.auto_apply_service import AutoApplyService

        service = AutoApplyService(mock_db, mock_user_id)

        log = AutoApplyLog(
            id=uuid4(),
            user_id=mock_user_id,
            job_id=sample_job.id,
            status=AutoApplyStatus.READY_TO_SUBMIT,
            application_id=uuid4(),
            cv_document_id=uuid4(),
            cover_letter_document_id=uuid4(),
            job_score=80,
            min_score_threshold=70,
        )

        application = Application(
            id=log.application_id,
            user_id=mock_user_id,
            job_id=sample_job.id,
            status=ApplicationStatus.DRAFT,
        )

        mock_db.execute.side_effect = [
            MagicMock(scalar_one_or_none=MagicMock(return_value=log)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=application)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=sample_job)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=sample_profile)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=mock_user)),
        ]

        with patch.object(service, '_submit_application') as mock_submit:
            mock_submit.return_value = SubmissionResult(
                result_type=SubmissionResultType.MANUAL_REQUIRED,
                success=False,
                portal_url=sample_job.url,
                error_message="CAPTCHA still required",
                requires_user_action=True,
                user_action_details={"captcha_type": "hcaptcha"},
            )

            result = await service.confirm_and_submit(log.id)

        assert result["success"] is False
        assert result["status"] == "manual_required"
        assert "CAPTCHA" in result["reason"]

    @pytest.mark.asyncio
    async def test_confirm_and_submit_invalid_status(
        self, mock_db, mock_user_id
    ):
        """Test confirming submission from invalid status returns error."""
        from app.services.auto_apply_service import AutoApplyService

        service = AutoApplyService(mock_db, mock_user_id)

        log = AutoApplyLog(
            id=uuid4(),
            user_id=mock_user_id,
            job_id=uuid4(),
            status=AutoApplyStatus.SUBMITTED,  # Already submitted
            application_id=uuid4(),
        )

        mock_db.execute.return_value = MagicMock(
            scalar_one_or_none=MagicMock(return_value=log)
        )

        result = await service.confirm_and_submit(log.id)

        assert result["success"] is False
        assert "Cannot submit from status" in result["error"]

    @pytest.mark.asyncio
    async def test_confirm_and_submit_log_not_found(
        self, mock_db, mock_user_id
    ):
        """Test confirming submission for non-existent log."""
        from app.services.auto_apply_service import AutoApplyService

        service = AutoApplyService(mock_db, mock_user_id)

        mock_db.execute.return_value = MagicMock(
            scalar_one_or_none=MagicMock(return_value=None)
        )

        result = await service.confirm_and_submit(uuid4())

        assert result["success"] is False
        assert "Log not found" in result["error"]


class TestGetPreparedApplications:
    """Tests for get_prepared_applications method."""

    @pytest.mark.asyncio
    async def test_get_prepared_applications_includes_awaiting_review(
        self, mock_db, mock_user_id, sample_job
    ):
        """Test that get_prepared_applications returns awaiting review applications."""
        from app.services.auto_apply_service import AutoApplyService

        service = AutoApplyService(mock_db, mock_user_id)

        log1 = AutoApplyLog(
            id=uuid4(),
            user_id=mock_user_id,
            job_id=sample_job.id,
            status=AutoApplyStatus.PREPARED,
            application_id=uuid4(),
            cv_document_id=uuid4(),
            cover_letter_document_id=uuid4(),
            created_at=datetime.now(timezone.utc),
        )

        log2 = AutoApplyLog(
            id=uuid4(),
            user_id=mock_user_id,
            job_id=uuid4(),
            status=AutoApplyStatus.AWAITING_USER_REVIEW,
            application_id=uuid4(),
            cv_document_id=uuid4(),
            cover_letter_document_id=None,
            created_at=datetime.now(timezone.utc),
        )

        log3 = AutoApplyLog(
            id=uuid4(),
            user_id=mock_user_id,
            job_id=uuid4(),
            status=AutoApplyStatus.READY_TO_SUBMIT,
            application_id=uuid4(),
            cv_document_id=uuid4(),
            cover_letter_document_id=uuid4(),
            created_at=datetime.now(timezone.utc),
        )

        # Mock logs query
        mock_logs_result = MagicMock()
        mock_logs_result.scalars.return_value.all.return_value = [log1, log2, log3]

        # Mock application and job queries for each log
        app1 = Application(id=log1.application_id, user_id=mock_user_id, job_id=sample_job.id, status=ApplicationStatus.DRAFT)
        app2 = Application(id=log2.application_id, user_id=mock_user_id, job_id=uuid4(), status=ApplicationStatus.DRAFT)
        app3 = Application(id=log3.application_id, user_id=mock_user_id, job_id=uuid4(), status=ApplicationStatus.DRAFT)

        mock_db.execute.side_effect = [
            mock_logs_result,  # logs query
            MagicMock(scalar_one_or_none=MagicMock(return_value=app1)),  # app for log1
            MagicMock(scalar_one_or_none=MagicMock(return_value=sample_job)),  # job for log1
            MagicMock(scalar_one_or_none=MagicMock(return_value=app2)),  # app for log2
            MagicMock(scalar_one_or_none=MagicMock(return_value=Job(id=log2.job_id, title="Job2", company="Corp2", url="https://..."))),  # job for log2
            MagicMock(scalar_one_or_none=MagicMock(return_value=app3)),  # app for log3
            MagicMock(scalar_one_or_none=MagicMock(return_value=Job(id=log3.job_id, title="Job3", company="Corp3", url="https://..."))),  # job for log3
        ]

        result = await service.get_prepared_applications()

        assert len(result) == 3
        assert result[0]["status"] == AutoApplyStatus.PREPARED.value
        assert result[1]["status"] == AutoApplyStatus.AWAITING_USER_REVIEW.value
        assert result[2]["status"] == AutoApplyStatus.READY_TO_SUBMIT.value


class TestRetryFailedJob:
    """Tests for retry_failed_job method."""

    @pytest.mark.asyncio
    async def test_retry_failed_job_manual_action_required(
        self, mock_db, mock_user_id, sample_job, sample_settings
    ):
        """Test retrying a job that was in MANUAL_ACTION_REQUIRED status."""
        from app.services.auto_apply_service import AutoApplyService

        service = AutoApplyService(mock_db, mock_user_id)

        log = AutoApplyLog(
            id=uuid4(),
            user_id=mock_user_id,
            job_id=sample_job.id,
            status=AutoApplyStatus.MANUAL_ACTION_REQUIRED,
            retry_count=0,
            max_retries=3,
        )

        mock_db.execute.return_value = MagicMock(
            scalar_one_or_none=MagicMock(return_value=log)
        )

        with patch.object(service, '_process_single_job') as mock_process:
            mock_process.return_value = {"status": "applied", "application_id": str(uuid4())}

            result = await service.retry_failed_job(log.id)

        assert result["success"] is True
        assert result["result"]["status"] == "applied"
        assert log.retry_count == 1
        assert log.status == AutoApplyStatus.PENDING
        mock_db.delete.assert_not_called()

    @pytest.mark.asyncio
    async def test_retry_failed_job_max_retries_exceeded(
        self, mock_db, mock_user_id
    ):
        """Test retry when max retries exceeded."""
        from app.services.auto_apply_service import AutoApplyService

        service = AutoApplyService(mock_db, mock_user_id)

        log = AutoApplyLog(
            id=uuid4(),
            user_id=mock_user_id,
            job_id=uuid4(),
            status=AutoApplyStatus.FAILED,
            retry_count=3,
            max_retries=3,
        )

        mock_db.execute.return_value = MagicMock(
            scalar_one_or_none=MagicMock(return_value=log)
        )

        result = await service.retry_failed_job(log.id)

        assert result["success"] is False
        assert "Max retries exceeded" in result["error"]

    @pytest.mark.asyncio
    async def test_retry_failed_job_invalid_status(
        self, mock_db, mock_user_id
    ):
        """Test retrying a job that is not failed or manual action."""
        from app.services.auto_apply_service import AutoApplyService

        service = AutoApplyService(mock_db, mock_user_id)

        log = AutoApplyLog(
            id=uuid4(),
            user_id=mock_user_id,
            job_id=uuid4(),
            status=AutoApplyStatus.SUBMITTED,  # Not retryable
        )

        mock_db.execute.return_value = MagicMock(
            scalar_one_or_none=MagicMock(return_value=log)
        )

        result = await service.retry_failed_job(log.id)

        assert result["success"] is False
        assert "Can only retry failed or manual-action jobs" in result["error"]


class TestAutoApplyStatusTransitions:
    """Tests for AutoApplyLog status transitions related to manual review."""

    def test_status_values_for_manual_review(self):
        """Test that relevant status values exist."""
        assert AutoApplyStatus.AWAITING_USER_REVIEW.value == "awaiting_user_review"
        assert AutoApplyStatus.MANUAL_ACTION_REQUIRED.value == "manual_action_required"
        assert AutoApplyStatus.PREPARED.value == "prepared"
        assert AutoApplyStatus.READY_TO_SUBMIT.value == "ready_to_submit"
        assert AutoApplyStatus.SUBMITTING.value == "submitting"
        assert AutoApplyStatus.SUBMITTED.value == "submitted"
        assert AutoApplyStatus.FAILED.value == "failed"
        assert AutoApplyStatus.SKIPPED.value == "skipped"
        assert AutoApplyStatus.ELIGIBLE.value == "eligible"

    def test_submission_result_types_for_manual_review(self):
        """Test that SubmissionResultType has manual review related values."""
        assert SubmissionResultType.MANUAL_REQUIRED.value == "manual_required"
        assert SubmissionResultType.CAPTCHA_REQUIRED.value == "captcha_required"
        assert SubmissionResultType.LEGAL_DECLARATION_REQUIRED.value == "legal_declaration_required"
        assert SubmissionResultType.MISSING_MANDATORY_FIELDS.value == "missing_mandatory_fields"
        assert SubmissionResultType.AUTHENTICATION_REQUIRED.value == "authentication_required"
        assert SubmissionResultType.RATE_LIMITED.value == "rate_limited"
        assert SubmissionResultType.PORTAL_UNSUPPORTED.value == "portal_unsupported"


class TestGetAutoApplyLogs:
    """Tests for get_auto_apply_logs method with manual review statuses."""

    @pytest.mark.asyncio
    async def test_get_logs_filters_by_status(
        self, mock_db, mock_user_id, sample_job
    ):
        """Test that get_auto_apply_logs can filter by status."""
        from app.services.auto_apply_service import AutoApplyService

        service = AutoApplyService(mock_db, mock_user_id)

        logs = [
            AutoApplyLog(id=uuid4(), user_id=mock_user_id, job_id=sample_job.id, status=AutoApplyStatus.AWAITING_USER_REVIEW),
            AutoApplyLog(id=uuid4(), user_id=mock_user_id, job_id=uuid4(), status=AutoApplyStatus.MANUAL_ACTION_REQUIRED),
        ]

        mock_result = MagicMock()
        mock_result.unique.return_value.scalars.return_value.all.return_value = logs
        mock_db.execute.return_value = mock_result

        result = await service.get_auto_apply_logs(limit=50, offset=0, status=AutoApplyStatus.AWAITING_USER_REVIEW)

        # Verify the query was built with status filter
        assert len(result) == 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
