"""Mocked HTTP tests for ATS Providers (Greenhouse & Ashby).

Tests API submission with retry logic, idempotency keys, and error handling.
Uses respx to mock HTTP calls.
"""
import pytest
import asyncio
import sys
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import respx
import httpx

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from app.services.ats_providers import GreenhouseProvider, AshbyProvider
from app.models.ats_providers import (
    ATSProviderConfig,
    ATSProviderType,
    ProviderSubmitMethod,
)
from app.services.submission_providers import JobApplicationData, SubmissionResultType


class MockAsyncSession:
    """Mock AsyncSession for database operations."""

    def __init__(self, provider_config: ATSProviderConfig = None):
        self._provider_config = provider_config
        self.execute_called = False

    async def execute(self, query):
        self.execute_called = True
        result = MagicMock()
        result.scalar_one_or_none.return_value = self._provider_config
        return result


def create_mock_provider_config(provider_type: ATSProviderType, api_key: str = "test-api-key") -> ATSProviderConfig:
    """Create a mock provider configuration."""
    import json
    config = MagicMock(spec=ATSProviderConfig)
    config.provider_type = provider_type.value
    config.is_active = True
    config.our_credentials_encrypted = json.dumps({
        "api_key": api_key,
        "api_base_url": "https://api.ashbyhq.com" if provider_type == ATSProviderType.ASHBY else "https://boards-api.greenhouse.io",
        "additional_config": {"board_token": "test-board"} if provider_type == ATSProviderType.GREENHOUSE else {}
    })
    config.our_api_base_url = "https://api.ashbyhq.com" if provider_type == ATSProviderType.ASHBY else "https://boards-api.greenhouse.io"
    return config


def create_test_job_application(
    provider_type: str = "greenhouse",
    provider_job_id: str = "1234567",
    board_token: str = "test-board",
    company_slug: str = "test-company",
    candidate_email: str = "john.doe@example.com"
) -> JobApplicationData:
    """Create a test JobApplicationData instance."""
    return JobApplicationData(
        job_id=uuid4(),
        job_title="Senior Software Engineer",
        company="Test Company",
        location="San Francisco, CA",
        job_url=f"https://boards.greenhouse.io/{board_token}/jobs/{provider_job_id}",
        job_description="We are looking for a Senior Software Engineer...",
        portal=provider_type,
        provider_job_id=provider_job_id,
        board_token=board_token if provider_type == "greenhouse" else None,
        company_slug=company_slug if provider_type != "greenhouse" else None,
        candidate_name="John Doe",
        candidate_email=candidate_email,
        candidate_phone="+1-555-123-4567",
        candidate_location="San Francisco, CA",
        candidate_linkedin="https://linkedin.com/in/johndoe",
        candidate_website="https://johndoe.com",
        cv_content={"experience": ["5 years Python", "3 years React"]},
        cover_letter_content={"content": "I am excited to apply..."},
        cv_pdf_path="/tmp/cv.pdf",
        cover_letter_pdf_path="/tmp/cover_letter.pdf",
        custom_answers={"q1": "answer1", "q2": "answer2"},
    )


class TestGreenhouseProviderHTTP:
    """Tests for Greenhouse provider HTTP interactions."""

    @pytest.fixture
    def mock_db(self):
        return MockAsyncSession(create_mock_provider_config(ATSProviderType.GREENHOUSE))

    @pytest.fixture
    def job_data(self):
        return create_test_job_application("greenhouse", "1234567", "test-board")

    @respx.mock
    @pytest.mark.asyncio
    async def test_greenhouse_successful_submission(self, mock_db, job_data):
        """Test successful Greenhouse API submission."""
        # Mock successful API response
        mock_response = {
            "id": "app-12345",
            "status": "submitted",
            "candidate": {"email": "john.doe@example.com"}
        }
        respx.post("https://boards-api.greenhouse.io/v1/boards/test-board/jobs/1234567/applications").mock(
            return_value=httpx.Response(201, json=mock_response)
        )

        provider = GreenhouseProvider(mock_db)
        result = await provider.submit(job_data)

        assert result.result_type == SubmissionResultType.SUCCESS
        assert result.portal_application_id == "app-12345"
        assert result.error_details is not None
        assert result.error_details["api_response"]["id"] == "app-12345"

    @respx.mock
    @pytest.mark.asyncio
    async def test_greenhouse_retry_on_429(self, mock_db, job_data):
        """Test Greenhouse retry logic on 429 Too Many Requests."""
        # First two requests return 429, third succeeds
        mock_response = {"id": "app-12345", "status": "submitted"}
        route = respx.post("https://boards-api.greenhouse.io/v1/boards/test-board/jobs/1234567/applications")

        # First call: 429 with Retry-After: 1
        route.mock(side_effect=[
            httpx.Response(429, headers={"Retry-After": "1"}, json={"error": "Rate limited"}),
            httpx.Response(429, headers={"Retry-After": "1"}, json={"error": "Rate limited"}),
            httpx.Response(201, json=mock_response),
        ])

        provider = GreenhouseProvider(mock_db)
        result = await provider.submit(job_data)

        assert result.result_type == SubmissionResultType.SUCCESS
        assert result.portal_application_id == "app-12345"
        assert route.call_count == 3

    @respx.mock
    @pytest.mark.asyncio
    async def test_greenhouse_retry_on_500(self, mock_db, job_data):
        """Test Greenhouse retry logic on 500 Internal Server Error."""
        mock_response = {"id": "app-12345", "status": "submitted"}
        route = respx.post("https://boards-api.greenhouse.io/v1/boards/test-board/jobs/1234567/applications")

        # First call: 500, second succeeds
        route.mock(side_effect=[
            httpx.Response(500, json={"error": "Internal server error"}),
            httpx.Response(201, json=mock_response),
        ])

        provider = GreenhouseProvider(mock_db)
        result = await provider.submit(job_data)

        assert result.result_type == SubmissionResultType.SUCCESS
        assert route.call_count == 2

    @respx.mock
    @pytest.mark.asyncio
    async def test_greenhouse_retry_on_timeout(self, mock_db, job_data):
        """Test Greenhouse retry logic on timeout."""
        mock_response = {"id": "app-12345", "status": "submitted"}
        route = respx.post("https://boards-api.greenhouse.io/v1/boards/test-board/jobs/1234567/applications")

        # First call: timeout, second succeeds
        route.mock(side_effect=[
            httpx.TimeoutException("Request timed out"),
            httpx.Response(201, json=mock_response),
        ])

        provider = GreenhouseProvider(mock_db)
        result = await provider.submit(job_data)

        assert result.result_type == SubmissionResultType.SUCCESS
        assert route.call_count == 2

    @respx.mock
    @pytest.mark.asyncio
    async def test_greenhouse_duplicate_409(self, mock_db, job_data):
        """Test Greenhouse 409 Conflict handling (duplicate submission)."""
        # First response is 409 with existing application ID
        conflict_response = {
            "id": "existing-app-999",
            "error": "Duplicate application",
            "message": "Application already exists"
        }
        respx.post("https://boards-api.greenhouse.io/v1/boards/test-board/jobs/1234567/applications").mock(
            return_value=httpx.Response(409, json=conflict_response)
        )

        provider = GreenhouseProvider(mock_db)
        result = await provider.submit(job_data)

        # Should return success with existing application ID
        assert result.result_type == SubmissionResultType.SUCCESS
        assert result.portal_application_id == "existing-app-999"
        assert result.error_details["duplicate"] is True

    @respx.mock
    @pytest.mark.asyncio
    async def test_greenhouse_auth_failure_401(self, mock_db, job_data):
        """Test Greenhouse 401 Unauthorized handling."""
        respx.post("https://boards-api.greenhouse.io/v1/boards/test-board/jobs/1234567/applications").mock(
            return_value=httpx.Response(401, json={"error": "Invalid API key"})
        )

        provider = GreenhouseProvider(mock_db)
        result = await provider.submit(job_data)

        assert result.result_type == SubmissionResultType.AUTHENTICATION_REQUIRED
        assert "authentication failed" in result.error_message.lower()

    @respx.mock
    @pytest.mark.asyncio
    async def test_greenhouse_max_retries_exceeded(self, mock_db, job_data):
        """Test Greenhouse max retries exceeded returns failure."""
        route = respx.post("https://boards-api.greenhouse.io/v1/boards/test-board/jobs/1234567/applications")
        route.mock(return_value=httpx.Response(500, json={"error": "Persistent error"}))

        provider = GreenhouseProvider(mock_db)
        result = await provider.submit(job_data)

        # Should fail after max retries (3 retries + 1 initial = 4 attempts)
        assert result.result_type == SubmissionResultType.FAILED
        assert route.call_count == 4  # 1 initial + 3 retries

    @respx.mock
    @pytest.mark.asyncio
    async def test_greenhouse_idempotency_key_in_header(self, mock_db, job_data):
        """Test that idempotency key is included in request headers."""
        mock_response = {"id": "app-12345", "status": "submitted"}
        route = respx.post("https://boards-api.greenhouse.io/v1/boards/test-board/jobs/1234567/applications").mock(
            return_value=httpx.Response(201, json=mock_response)
        )

        provider = GreenhouseProvider(mock_db)
        await provider.submit(job_data)

        # Verify idempotency key header was sent
        request = route.calls[0].request
        assert "Idempotency-Key" in request.headers
        idempotency_key = request.headers["Idempotency-Key"]
        assert len(idempotency_key) == 32  # SHA256 truncated to 32 chars

    @respx.mock
    @pytest.mark.asyncio
    async def test_greenhouse_missing_board_token(self, mock_db):
        """Test Greenhouse submission fails without board token."""
        job_data = create_test_job_application("greenhouse", "1234567", board_token=None)
        # Create a mock config WITHOUT board_token in additional_config
        config = create_mock_provider_config(ATSProviderType.GREENHOUSE)
        import json
        creds = json.loads(config.our_credentials_encrypted)
        creds["additional_config"] = {}  # Remove board_token
        config.our_credentials_encrypted = json.dumps(creds)
        mock_db = MockAsyncSession(config)

        provider = GreenhouseProvider(mock_db)
        result = await provider.submit(job_data)

        assert result.result_type == SubmissionResultType.MISSING_MANDATORY_FIELDS
        assert "board token" in result.error_message.lower()

    @respx.mock
    @pytest.mark.asyncio
    async def test_greenhouse_missing_job_id(self, mock_db):
        """Test Greenhouse submission fails without provider_job_id."""
        job_data = create_test_job_application("greenhouse", provider_job_id=None)
        provider = GreenhouseProvider(mock_db)
        result = await provider.submit(job_data)

        assert result.result_type == SubmissionResultType.MISSING_MANDATORY_FIELDS
        assert "job id" in result.error_message.lower()


class TestAshbyProviderHTTP:
    """Tests for Ashby provider HTTP interactions."""

    @pytest.fixture
    def mock_db(self):
        return MockAsyncSession(create_mock_provider_config(ATSProviderType.ASHBY))

    @pytest.fixture
    def job_data(self):
        return create_test_job_application("ashby", "posting-123", company_slug="test-company")

    @respx.mock
    @pytest.mark.asyncio
    async def test_ashby_successful_submission(self, mock_db, job_data):
        """Test successful Ashby API submission."""
        mock_response = {
            "applicationId": "ashby-app-789",
            "status": "submitted"
        }
        respx.post("https://api.ashbyhq.com/applicationForm.submit").mock(
            return_value=httpx.Response(200, json=mock_response)
        )

        provider = AshbyProvider(mock_db)
        result = await provider.submit(job_data)

        assert result.result_type == SubmissionResultType.SUCCESS
        assert result.portal_application_id == "ashby-app-789"

    @respx.mock
    @pytest.mark.asyncio
    async def test_ashby_retry_on_429(self, mock_db, job_data):
        """Test Ashby retry logic on 429 Too Many Requests."""
        mock_response = {"applicationId": "ashby-app-789", "status": "submitted"}
        route = respx.post("https://api.ashbyhq.com/applicationForm.submit")

        route.mock(side_effect=[
            httpx.Response(429, headers={"Retry-After": "1"}, json={"error": "Rate limited"}),
            httpx.Response(200, json=mock_response),
        ])

        provider = AshbyProvider(mock_db)
        result = await provider.submit(job_data)

        assert result.result_type == SubmissionResultType.SUCCESS
        assert route.call_count == 2

    @respx.mock
    @pytest.mark.asyncio
    async def test_ashby_retry_on_503(self, mock_db, job_data):
        """Test Ashby retry logic on 503 Service Unavailable."""
        mock_response = {"applicationId": "ashby-app-789", "status": "submitted"}
        route = respx.post("https://api.ashbyhq.com/applicationForm.submit")

        route.mock(side_effect=[
            httpx.Response(503, json={"error": "Service unavailable"}),
            httpx.Response(200, json=mock_response),
        ])

        provider = AshbyProvider(mock_db)
        result = await provider.submit(job_data)

        assert result.result_type == SubmissionResultType.SUCCESS
        assert route.call_count == 2

    @respx.mock
    @pytest.mark.asyncio
    async def test_ashby_duplicate_409(self, mock_db, job_data):
        """Test Ashby 409 Conflict handling (duplicate submission)."""
        conflict_response = {
            "applicationId": "existing-ashby-app-999",
            "error": "Duplicate application"
        }
        respx.post("https://api.ashbyhq.com/applicationForm.submit").mock(
            return_value=httpx.Response(409, json=conflict_response)
        )

        provider = AshbyProvider(mock_db)
        result = await provider.submit(job_data)

        assert result.result_type == SubmissionResultType.SUCCESS
        assert result.portal_application_id == "existing-ashby-app-999"
        assert result.error_details["duplicate"] is True

    @respx.mock
    @pytest.mark.asyncio
    async def test_ashby_auth_failure_401(self, mock_db, job_data):
        """Test Ashby 401 Unauthorized handling."""
        respx.post("https://api.ashbyhq.com/applicationForm.submit").mock(
            return_value=httpx.Response(401, json={"error": "Invalid token"})
        )

        provider = AshbyProvider(mock_db)
        result = await provider.submit(job_data)

        assert result.result_type == SubmissionResultType.AUTHENTICATION_REQUIRED

    @respx.mock
    @pytest.mark.asyncio
    async def test_ashby_max_retries_exceeded(self, mock_db, job_data):
        """Test Ashby max retries exceeded returns failure."""
        route = respx.post("https://api.ashbyhq.com/applicationForm.submit")
        route.mock(return_value=httpx.Response(502, json={"error": "Bad gateway"}))

        provider = AshbyProvider(mock_db)
        result = await provider.submit(job_data)

        assert result.result_type == SubmissionResultType.FAILED
        assert route.call_count == 4  # 1 initial + 3 retries

    @respx.mock
    @pytest.mark.asyncio
    async def test_ashby_idempotency_key_in_header(self, mock_db, job_data):
        """Test that idempotency key is included in request headers."""
        mock_response = {"applicationId": "ashby-app-789", "status": "submitted"}
        route = respx.post("https://api.ashbyhq.com/applicationForm.submit").mock(
            return_value=httpx.Response(200, json=mock_response)
        )

        provider = AshbyProvider(mock_db)
        await provider.submit(job_data)

        request = route.calls[0].request
        assert "Idempotency-Key" in request.headers
        idempotency_key = request.headers["Idempotency-Key"]
        assert len(idempotency_key) == 32

    @respx.mock
    @pytest.mark.asyncio
    async def test_ashby_missing_posting_id(self, mock_db):
        """Test Ashby submission fails without provider_job_id (postingId)."""
        job_data = create_test_job_application("ashby", provider_job_id=None)
        provider = AshbyProvider(mock_db)
        result = await provider.submit(job_data)

        assert result.result_type == SubmissionResultType.MISSING_MANDATORY_FIELDS
        assert "job id" in result.error_message.lower() or "posting" in result.error_message.lower()


class TestIdempotencyKeyGeneration:
    """Tests for idempotency key generation."""

    def test_idempotency_key_deterministic(self):
        """Test that idempotency key is deterministic for same inputs."""
        mock_db = MockAsyncSession(create_mock_provider_config(ATSProviderType.GREENHOUSE))
        provider = GreenhouseProvider(mock_db)

        job_data = create_test_job_application("greenhouse", "1234567", "test-board")
        key1 = provider._generate_idempotency_key(job_data)
        key2 = provider._generate_idempotency_key(job_data)

        assert key1 == key2
        assert len(key1) == 32

    def test_idempotency_key_different_for_different_jobs(self):
        """Test that different jobs produce different idempotency keys."""
        mock_db = MockAsyncSession(create_mock_provider_config(ATSProviderType.GREENHOUSE))
        provider = GreenhouseProvider(mock_db)

        job1 = create_test_job_application("greenhouse", "1234567", "test-board", candidate_email="a@b.com")
        job2 = create_test_job_application("greenhouse", "1234567", "test-board", candidate_email="c@d.com")

        key1 = provider._generate_idempotency_key(job1)
        key2 = provider._generate_idempotency_key(job2)

        assert key1 != key2

    def test_idempotency_key_different_for_different_providers(self):
        """Test that different providers produce different keys for same job."""
        mock_db_greenhouse = MockAsyncSession(create_mock_provider_config(ATSProviderType.GREENHOUSE))
        mock_db_ashby = MockAsyncSession(create_mock_provider_config(ATSProviderType.ASHBY))

        provider_greenhouse = GreenhouseProvider(mock_db_greenhouse)
        provider_ashby = AshbyProvider(mock_db_ashby)

        job = create_test_job_application("greenhouse", "1234567", "test-board")

        key1 = provider_greenhouse._generate_idempotency_key(job)
        key2 = provider_ashby._generate_idempotency_key(job)

        assert key1 != key2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])