"""Regression tests for Greenhouse ATS provider - aligned with actual implementation."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
from datetime import datetime, timezone

from app.services.ats_providers import GreenhouseProvider
from app.models.ats_providers import ATSProviderConfig, ProviderSubmitMethod
from app.services.submission_providers import (
    SubmissionResult,
    SubmissionResultType,
    JobApplicationData,
)


@pytest.fixture
def mock_db():
    """Mock database session."""
    return AsyncMock()


@pytest.fixture
def sample_job_application_data():
    """Create a sample JobApplicationData for Greenhouse submission."""
    return JobApplicationData(
        job_id=uuid4(),
        job_title="Senior Python Developer",
        company="Test Corp",
        location="San Francisco, CA",
        job_url="https://boards.greenhouse.io/testcorp/jobs/12345",
        job_description="We are looking for a Senior Python Developer with 5+ years experience.",
        portal="greenhouse",
        candidate_name="John Doe",
        candidate_email="john.doe@example.com",
        candidate_phone="+1-555-123-4567",
        candidate_location="San Francisco, CA",
        candidate_linkedin="https://linkedin.com/in/johndoe",
        candidate_website="https://johndoe.dev",
        cv_content={"experience": ["Python", "FastAPI"], "education": ["BS CS"]},
        cover_letter_content={"content": "Dear Hiring Manager..."},
        cv_pdf_path="/tmp/cv.pdf",
        cover_letter_pdf_path="/tmp/cover_letter.pdf",
        technical_skills=["Python", "FastAPI", "PostgreSQL", "Docker"],
        experience_years=5,
        education_level="bachelor",
        languages={"English": "fluent"},
        salary_expectation="150000-200000 USD",
        notice_period="4 weeks",
        availability="immediate",
        custom_answers={"q1": "7 years", "q2": "true"},
        provider_job_id="12345",
        board_token="testcorp",
        company_slug=None,
    )


@pytest.fixture
def mock_greenhouse_config():
    """Create a mock Greenhouse ATSProviderConfig."""
    return ATSProviderConfig(
        id=uuid4(),
        provider_type="greenhouse",
        display_name="Greenhouse",
        submit_method=ProviderSubmitMethod.API,
        requires_partnership=True,
        our_credentials_encrypted='{"api_key": "test-gh-api-key", "api_base_url": "https://boards-api.greenhouse.io", "additional_config": {"board_token": "testcorp"}}',
        our_api_base_url="https://boards-api.greenhouse.io",
        supported_features={"file_types": ["pdf", "doc"], "documentation_url": "https://developers.greenhouse.io"},
        rate_limits={"daily": 1000, "per_minute": 60},
        is_active=True,
        tos_reviewed_at=datetime.now(timezone.utc),
    )


class TestGreenhouseProviderSubmit:
    """Tests for Greenhouse provider submit method."""

    @pytest.mark.asyncio
    async def test_submit_success(self, mock_db, sample_job_application_data, mock_greenhouse_config):
        """Test successful application submission to Greenhouse."""
        provider = GreenhouseProvider(mock_db)

        # Mock _load_config to return True and set credentials
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_greenhouse_config
        mock_db.execute.return_value = mock_result

        with patch('app.services.ats_providers.httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client

            # Mock successful Greenhouse API response
            mock_response = MagicMock()
            mock_response.status_code = 201
            mock_response.json.return_value = {
                "id": "app-67890",
                "confirmation_number": "GH-12345",
                "status": "submitted",
                "applied_at": "2026-11-10T10:30:00Z",
            }
            mock_client.post.return_value = mock_response

            result = await provider.submit(sample_job_application_data)

            assert result.success is True
            assert result.result_type == SubmissionResultType.SUCCESS
            assert result.portal_application_id == "app-67890"
            assert result.portal_url == sample_job_application_data.job_url
            assert result.error_details is not None
            assert result.error_details.get("api_response", {}).get("id") == "app-67890"

            # Verify API call was made with correct URL and payload
            mock_client.post.assert_called_once()
            call_args = mock_client.post.call_args
            # client.post(url, json=..., headers=...) - first arg is URL
            assert "boards-api.greenhouse.io/v1/boards/testcorp/jobs/12345/applications" in call_args.args[0]
            assert call_args.kwargs.get("json") is not None

    @pytest.mark.asyncio
    async def test_submit_missing_job_id(self, mock_db, sample_job_application_data, mock_greenhouse_config):
        """Test submission fails when provider_job_id is missing."""
        provider = GreenhouseProvider(mock_db)

        # Remove provider_job_id
        sample_job_application_data.provider_job_id = None

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_greenhouse_config
        mock_db.execute.return_value = mock_result

        result = await provider.submit(sample_job_application_data)

        assert result.success is False
        assert result.result_type == SubmissionResultType.MISSING_MANDATORY_FIELDS
        assert "Missing Greenhouse job ID" in result.error_message

    @pytest.mark.asyncio
    async def test_submit_missing_board_token(self, mock_db, sample_job_application_data, mock_greenhouse_config):
        """Test submission fails when board_token is missing."""
        provider = GreenhouseProvider(mock_db)

        # Remove board_token from both job and config
        sample_job_application_data.board_token = None
        mock_greenhouse_config.our_credentials_encrypted = '{"api_key": "test-gh-api-key", "api_base_url": "https://boards-api.greenhouse.io", "additional_config": {}}'

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_greenhouse_config
        mock_db.execute.return_value = mock_result

        result = await provider.submit(sample_job_application_data)

        assert result.success is False
        assert result.result_type == SubmissionResultType.MISSING_MANDATORY_FIELDS
        assert "Missing Greenhouse board token" in result.error_message

    @pytest.mark.asyncio
    async def test_submit_rate_limited(self, mock_db, sample_job_application_data, mock_greenhouse_config):
        """Test submission when Greenhouse returns 429 rate limit."""
        provider = GreenhouseProvider(mock_db)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_greenhouse_config
        mock_db.execute.return_value = mock_result

        with patch('app.services.ats_providers.httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client

            mock_response = MagicMock()
            mock_response.status_code = 429
            mock_response.headers = {"Retry-After": "60"}
            mock_response.json.return_value = {"error": "Rate limited"}
            mock_client.post.return_value = mock_response

            result = await provider.submit(sample_job_application_data)

            assert result.success is False
            assert result.result_type == SubmissionResultType.FAILED  # Falls back to manual after retries
            assert "retries" in result.error_message.lower() or "rate" in result.error_message.lower()

    @pytest.mark.asyncio
    async def test_submit_authentication_failed(self, mock_db, sample_job_application_data, mock_greenhouse_config):
        """Test submission when Greenhouse returns 401 authentication error."""
        provider = GreenhouseProvider(mock_db)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_greenhouse_config
        mock_db.execute.return_value = mock_result

        with patch('app.services.ats_providers.httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client

            mock_response = MagicMock()
            mock_response.status_code = 401
            mock_response.json.return_value = {"error": "Invalid API token"}
            mock_client.post.return_value = mock_response

            result = await provider.submit(sample_job_application_data)

            assert result.success is False
            assert result.result_type == SubmissionResultType.AUTHENTICATION_REQUIRED
            assert "authentication failed" in result.error_message.lower()

    @pytest.mark.asyncio
    async def test_submit_server_error_retry(self, mock_db, sample_job_application_data, mock_greenhouse_config):
        """Test submission retries on 5xx server error."""
        provider = GreenhouseProvider(mock_db)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_greenhouse_config
        mock_db.execute.return_value = mock_result

        with patch('app.services.ats_providers.httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client

            # First call: 500 error
            error_response = MagicMock()
            error_response.status_code = 500
            error_response.json.return_value = {"error": "Internal server error"}

            # Second call: success
            success_response = MagicMock()
            success_response.status_code = 201
            success_response.json.return_value = {
                "id": "app-67890",
                "confirmation_number": "GH-12345",
                "status": "submitted",
            }

            mock_client.post.side_effect = [error_response, success_response]

            result = await provider.submit(sample_job_application_data)

            assert result.success is True
            assert result.portal_application_id == "app-67890"
            assert mock_client.post.call_count == 2

    @pytest.mark.asyncio
    async def test_submit_duplicate_detection(self, mock_db, sample_job_application_data, mock_greenhouse_config):
        """Test handling of duplicate submission (409 conflict)."""
        provider = GreenhouseProvider(mock_db)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_greenhouse_config
        mock_db.execute.return_value = mock_result

        with patch('app.services.ats_providers.httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client

            mock_response = MagicMock()
            mock_response.status_code = 409
            mock_response.json.return_value = {
                "id": "existing-app-123",
                "error": "Duplicate application"
            }
            mock_client.post.return_value = mock_response

            result = await provider.submit(sample_job_application_data)

            # Should succeed with existing application ID
            assert result.success is True
            assert result.portal_application_id == "existing-app-123"
            assert result.error_details.get("duplicate") is True

    @pytest.mark.asyncio
    async def test_submit_network_timeout(self, mock_db, sample_job_application_data, mock_greenhouse_config):
        """Test handling of network timeout."""
        provider = GreenhouseProvider(mock_db)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_greenhouse_config
        mock_db.execute.return_value = mock_result

        import httpx

        with patch('app.services.ats_providers.httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client

            mock_client.post.side_effect = httpx.TimeoutException("Request timed out")

            result = await provider.submit(sample_job_application_data)

            assert result.success is False
            assert result.result_type == SubmissionResultType.FAILED
            assert "timeout" in result.error_message.lower()

    @pytest.mark.asyncio
    async def test_submit_unexpected_error(self, mock_db, sample_job_application_data, mock_greenhouse_config):
        """Test handling of unexpected exception falls back to manual."""
        provider = GreenhouseProvider(mock_db)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_greenhouse_config
        mock_db.execute.return_value = mock_result

        with patch('app.services.ats_providers.httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client

            mock_client.post.side_effect = Exception("Unexpected error")

            result = await provider.submit(sample_job_application_data)

            assert result.success is False
            # Falls back to MANUAL_REQUIRED for unexpected errors
            assert result.result_type == SubmissionResultType.MANUAL_REQUIRED
            assert result.requires_user_action is True
            # Check that user_action_details contain the api_error with the unexpected error
            assert result.user_action_details is not None
            assert "api_error" in result.user_action_details
            assert "Unexpected error" in str(result.user_action_details["api_error"])
            assert result.requires_user_action is True


class TestGreenhouseProviderCanSubmit:
    """Tests for Greenhouse provider can_submit method."""

    @pytest.mark.asyncio
    async def test_can_submit_true(self, mock_db, sample_job_application_data, mock_greenhouse_config):
        """Test can_submit returns True for matching portal."""
        provider = GreenhouseProvider(mock_db)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_greenhouse_config
        mock_db.execute.return_value = mock_result

        can_submit = await provider.can_submit(sample_job_application_data)

        assert can_submit is True

    @pytest.mark.asyncio
    async def test_can_submit_false_wrong_portal(self, mock_db, sample_job_application_data, mock_greenhouse_config):
        """Test can_submit returns False for non-matching portal."""
        provider = GreenhouseProvider(mock_db)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_greenhouse_config
        mock_db.execute.return_value = mock_result

        sample_job_application_data.portal = "lever"

        can_submit = await provider.can_submit(sample_job_application_data)

        assert can_submit is False

    @pytest.mark.asyncio
    async def test_can_submit_false_not_configured(self, mock_db, sample_job_application_data):
        """Test can_submit returns False when provider not configured."""
        provider = GreenhouseProvider(mock_db)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None  # No config
        mock_db.execute.return_value = mock_result

        can_submit = await provider.can_submit(sample_job_application_data)

        assert can_submit is False


class TestGreenhouseProviderCheckStatus:
    """Tests for Greenhouse provider check_application_status method."""

    @pytest.mark.asyncio
    async def test_check_status_not_implemented(self, mock_db, mock_greenhouse_config):
        """Test check_application_status returns not implemented."""
        provider = GreenhouseProvider(mock_db)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_greenhouse_config
        mock_db.execute.return_value = mock_result

        result = await provider.check_application_status("app-123")

        assert result.success is False
        assert result.result_type == SubmissionResultType.PORTAL_UNSUPPORTED
        assert "not implemented" in result.error_message.lower()


class TestGreenhouseProviderConfiguration:
    """Tests for Greenhouse provider configuration."""

    def test_provider_type(self):
        """Test that provider type is correctly set."""
        provider = GreenhouseProvider(AsyncMock())
        assert provider.provider_type == "greenhouse"

    def test_supported_portals(self):
        """Test that supported portals is correct."""
        provider = GreenhouseProvider(AsyncMock())
        assert provider.supported_portals == ["greenhouse"]

    def test_requires_authentication(self):
        """Test that provider requires authentication."""
        provider = GreenhouseProvider(AsyncMock())
        assert provider.requires_authentication is True


class TestGreenhouseProviderIdempotency:
    """Tests for idempotency key generation."""

    @pytest.mark.asyncio
    async def test_idempotency_key_generation(self, mock_db, sample_job_application_data):
        """Test that idempotency key is generated correctly."""
        provider = GreenhouseProvider(mock_db)

        key = provider._generate_idempotency_key(sample_job_application_data)

        assert key is not None
        assert len(key) == 32  # SHA256 truncated to 32 chars
        # Same inputs should produce same key
        key2 = provider._generate_idempotency_key(sample_job_application_data)
        assert key == key2

    @pytest.mark.asyncio
    async def test_idempotency_header_name(self, mock_db):
        """Test idempotency header name."""
        provider = GreenhouseProvider(mock_db)

        header_name = provider._get_idempotency_header_name()

        assert header_name == "Idempotency-Key"


class TestGreenhouseProviderPayload:
    """Tests for Greenhouse payload building."""

    def test_build_payload_structure(self, mock_db, sample_job_application_data):
        """Test that Greenhouse payload has correct structure."""
        provider = GreenhouseProvider(mock_db)

        payload = provider._build_greenhouse_payload(sample_job_application_data, "testcorp")

        assert "board_token" in payload
        assert "job_id" in payload
        assert "application" in payload
        assert payload["board_token"] == "testcorp"
        assert payload["job_id"] == "12345"
        assert payload["application"]["first_name"] == "John"
        assert payload["application"]["last_name"] == "Doe"
        assert payload["application"]["email"] == "john.doe@example.com"
        assert payload["application"]["phone"] == "+1-555-123-4567"
        assert "resume_text" in payload["application"]
        assert "cover_letter_text" in payload["application"]
        assert "question_answers" in payload["application"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])