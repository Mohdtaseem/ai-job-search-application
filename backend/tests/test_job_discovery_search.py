"""Tests for Job Discovery Service - Search functionality."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
from datetime import datetime

from app.services.job_discovery import JobDiscoveryService
from app.models.job import Job, JobSource
from app.models.profile import CandidateProfile


@pytest.fixture
def mock_db():
    return AsyncMock()


@pytest.fixture
def mock_ai_integration():
    return AsyncMock()


@pytest.fixture
def job_source_search():
    return JobSource(
        id=uuid4(),
        user_id=uuid4(),
        name="Test Search",
        source_type="search",
        url="https://serpapi.com/search",
        headers={},
        params={"location": "Remote"},
        search_query="software engineer python remote",
        max_results=10,
        is_active=True,
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )


@pytest.fixture
def sample_profile():
    return CandidateProfile(
        id=uuid4(),
        user_id=uuid4(),
        name="Test User",
        location="San Francisco",
        languages=["English"],
        cv_language="English",
        employment_status="Full-time",
        linkedin_headline="Software Engineer",
        education=[],
        experience=[],
        technical_skills=["Python", "React", "AWS", "Django", "PostgreSQL"],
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


@pytest.fixture(autouse=True)
def mock_settings():
    """Mock settings to have SERPAPI_KEY for tests by patching the module's settings object."""
    import app.services.job_discovery as job_discovery_module

    # Save original values
    original_serpapi_key = job_discovery_module.settings.SERPAPI_KEY
    original_stage1 = job_discovery_module.settings.JOB_DISCOVERY_STAGE1_MIN_KEYWORD_HITS
    original_use_ai = job_discovery_module.settings.JOB_DISCOVERY_USE_AI_RELEVANCE
    original_threshold = job_discovery_module.settings.JOB_DISCOVERY_AI_CONFIDENCE_THRESHOLD

    # Set test values
    job_discovery_module.settings.SERPAPI_KEY = "test_serpapi_key"
    job_discovery_module.settings.JOB_DISCOVERY_STAGE1_MIN_KEYWORD_HITS = 2
    job_discovery_module.settings.JOB_DISCOVERY_USE_AI_RELEVANCE = True
    job_discovery_module.settings.JOB_DISCOVERY_AI_CONFIDENCE_THRESHOLD = 0.6

    yield

    # Restore original values
    job_discovery_module.settings.SERPAPI_KEY = original_serpapi_key
    job_discovery_module.settings.JOB_DISCOVERY_STAGE1_MIN_KEYWORD_HITS = original_stage1
    job_discovery_module.settings.JOB_DISCOVERY_USE_AI_RELEVANCE = original_use_ai
    job_discovery_module.settings.JOB_DISCOVERY_AI_CONFIDENCE_THRESHOLD = original_threshold


def create_mock_response(response_data, status_code=200):
    """Create a properly mocked httpx response.

    Note: httpx.Response.json() and raise_for_status() are synchronous methods,
    so we use a regular Mock for the response, not AsyncMock.
    """
    mock_response = MagicMock()
    mock_response.json.return_value = response_data
    mock_response.raise_for_status = MagicMock()
    mock_response.status_code = status_code
    return mock_response


class TestDiscoverFromSearch:
    """Tests for _discover_from_search method."""

    @pytest.mark.asyncio
    async def test_successful_serpapi_response_parsing(self, mock_db, job_source_search, sample_profile):
        """Test successful parsing of SerpAPI Google Jobs response."""
        service = JobDiscoveryService(mock_db, job_source_search.user_id)

        # Mock AI integration
        service.ai_integration = AsyncMock()
        service.ai_integration.get_user_profile = AsyncMock(return_value=sample_profile)
        service.ai_integration.check_job_relevance = AsyncMock(
            return_value=MagicMock(relevant=True, confidence=0.8, reason="Good match")
        )

        # Mock SerpAPI response
        serpapi_response = {
            "jobs_results": [
                {
                    "title": "Senior Python Developer",
                    "company_name": "TechCorp",
                    "location": "Remote",
                    "description": "We are looking for a Senior Python Developer...",
                    "apply_options": [{"title": "LinkedIn", "link": "https://linkedin.com/jobs/view/123"}],
                    "via": "LinkedIn",
                    "extensions": ["Full-time", "Remote"],
                    "job_id": "job_123",
                },
                {
                    "title": "React Frontend Engineer",
                    "company_name": "StartupInc",
                    "location": "San Francisco, CA",
                    "description": "Join our team as a React Engineer...",
                    "apply_options": [{"title": "Indeed", "link": "https://indeed.com/viewjob?jk=456"}],
                    "via": "Indeed",
                    "extensions": ["Full-time"],
                    "job_id": "job_456",
                },
            ]
        }

        with patch('httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client.get.return_value = create_mock_response(serpapi_response)

            # Mock _get_job_by_url to return None (no duplicates)
            service._get_job_by_url = AsyncMock(return_value=None)

            # Mock _create_provider_mapping
            service._create_provider_mapping = AsyncMock(return_value=True)

            # Mock _should_auto_save to return True
            service._should_auto_save = AsyncMock(return_value=(True, {"stage": 2, "confidence": 0.8}))
            service._save_job_if_new = AsyncMock(return_value=True)

            jobs = await service._discover_from_search(job_source_search)

            assert len(jobs) == 2
            assert jobs[0].title == "Senior Python Developer"
            assert jobs[0].company == "TechCorp"
            assert jobs[0].location == "Remote"
            assert jobs[0].url == "https://linkedin.com/jobs/view/123"
            assert jobs[0].portal == "linkedin"
            assert jobs[1].title == "React Frontend Engineer"
            assert jobs[1].company == "StartupInc"

    @pytest.mark.asyncio
    async def test_linkedin_search_excludes_non_linkedin_and_search_pages(self, mock_db, job_source_search):
        job_source_search.params = {"engine": "google"}
        job_source_search.search_query = 'site:linkedin.com/jobs/view "Software Engineer"'
        service = JobDiscoveryService(mock_db, job_source_search.user_id)
        service._get_job_by_url = AsyncMock(return_value=None)
        service._create_provider_mapping = AsyncMock(return_value=False)

        response_data = {
            "organic_results": [
                {"title": "Software Engineer", "link": "https://www.linkedin.com/jobs/view/12345"},
                {"title": "Search Results", "link": "https://www.linkedin.com/jobs/search/?keywords=engineer"},
                {"title": "Software Engineer Jobs", "link": "https://jobspri.com/software-engineer-jobs"},
            ]
        }
        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client.get.return_value = create_mock_response(response_data)
            jobs = await service._discover_from_search(job_source_search)

        assert len(jobs) == 1
        assert jobs[0].url == "https://www.linkedin.com/jobs/view/12345"

    @pytest.mark.asyncio
    async def test_missing_api_key_returns_empty(self, mock_db, job_source_search, sample_profile):
        """Test that missing SERPAPI_KEY returns empty list with error logged."""
        service = JobDiscoveryService(mock_db, job_source_search.user_id)

        # Temporarily set SERPAPI_KEY to empty for this test
        import app.services.job_discovery as job_discovery_module
        original_key = job_discovery_module.settings.SERPAPI_KEY
        job_discovery_module.settings.SERPAPI_KEY = ""

        try:
            jobs = await service._discover_from_search(job_source_search)
            assert len(jobs) == 0
        finally:
            job_discovery_module.settings.SERPAPI_KEY = original_key

    @pytest.mark.asyncio
    async def test_invalid_api_response_handled(self, mock_db, job_source_search, sample_profile):
        """Test handling of invalid/malformed SerpAPI response."""
        service = JobDiscoveryService(mock_db, job_source_search.user_id)

        service.ai_integration = AsyncMock()
        service.ai_integration.get_user_profile = AsyncMock(return_value=sample_profile)

        # SerpAPI returns error response
        serpapi_response = {
            "error": "Invalid API key",
            "search_metadata": {}
        }

        with patch('httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client.get.return_value = create_mock_response(serpapi_response)

            jobs = await service._discover_from_search(job_source_search)

            assert len(jobs) == 0

    @pytest.mark.asyncio
    async def test_provider_timeout_handled(self, mock_db, job_source_search, sample_profile):
        """Test handling of SerpAPI timeout."""
        service = JobDiscoveryService(mock_db, job_source_search.user_id)

        service.ai_integration = AsyncMock()
        service.ai_integration.get_user_profile = AsyncMock(return_value=sample_profile)

        import httpx
        from app.services.job_discovery import SerpAPIError

        with patch('httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client.get.side_effect = httpx.TimeoutException("Request timeout")

            assert await service._discover_from_search(job_source_search) == []
            assert service._last_search_outcome["status"] == "error"
            assert service._last_search_outcome["errors"][0]["type"] == "timeout"
            assert mock_client.get.await_count == 2

    @pytest.mark.asyncio
    async def test_empty_search_results(self, mock_db, job_source_search, sample_profile):
        """Test handling of empty search results from SerpAPI."""
        service = JobDiscoveryService(mock_db, job_source_search.user_id)

        service.ai_integration = AsyncMock()
        service.ai_integration.get_user_profile = AsyncMock(return_value=sample_profile)

        serpapi_response = {
            "jobs_results": []
        }

        with patch('httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client.get.return_value = create_mock_response(serpapi_response)

            jobs = await service._discover_from_search(job_source_search)

            assert len(jobs) == 0

    @pytest.mark.asyncio
    async def test_invalid_job_urls_skipped(self, mock_db, job_source_search, sample_profile):
        """Test that invalid/malformed job URLs are skipped."""
        service = JobDiscoveryService(mock_db, job_source_search.user_id)

        service.ai_integration = AsyncMock()
        service.ai_integration.get_user_profile = AsyncMock(return_value=sample_profile)

        serpapi_response = {
            "jobs_results": [
                {
                    "title": "Valid Job",
                    "company_name": "ValidCorp",
                    "location": "Remote",
                    "description": "Valid job",
                    "apply_options": [{"title": "LinkedIn", "link": "https://linkedin.com/jobs/view/1"}],
                },
                {
                    "title": "Invalid URL Job",
                    "company_name": "InvalidCorp",
                    "location": "Remote",
                    "description": "Job with bad URL",
                    "apply_options": [{"title": "LinkedIn", "link": "not-a-valid-url"}],
                },
                {
                    "title": "Missing URL Job",
                    "company_name": "MissingCorp",
                    "location": "Remote",
                    "description": "Job without URL",
                },
            ]
        }

        with patch('httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client.get.return_value = create_mock_response(serpapi_response)

            service._get_job_by_url = AsyncMock(return_value=None)
            service._create_provider_mapping = AsyncMock(return_value=True)
            service._should_auto_save = AsyncMock(return_value=(True, {}))
            service._save_job_if_new = AsyncMock(return_value=True)

            jobs = await service._discover_from_search(job_source_search)

            # Only the job with a supported provider URL should be returned.
            assert len(jobs) == 1
            assert jobs[0].title == "Valid Job"

    @pytest.mark.asyncio
    async def test_duplicate_global_job_is_returned_for_user_save(self, mock_db, job_source_search, sample_profile):
        """Existing global jobs still flow through per-user relevance saving."""
        service = JobDiscoveryService(mock_db, job_source_search.user_id)

        service.ai_integration = AsyncMock()
        service.ai_integration.get_user_profile = AsyncMock(return_value=sample_profile)

        existing_job = Job(
            id=uuid4(),
            url="https://linkedin.com/jobs/view/123",
            title="Existing Job",
            company="TechCorp",
        )

        serpapi_response = {
            "jobs_results": [
                {
                    "title": "Senior Python Developer",
                    "company_name": "TechCorp",
                    "location": "Remote",
                    "description": "We are looking for a Senior Python Developer...",
                    "apply_options": [{"title": "LinkedIn", "link": "https://linkedin.com/jobs/view/123"}],
                },
            ]
        }

        with patch('httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client.get.return_value = create_mock_response(serpapi_response)

            # Return existing job for duplicate URL
            service._get_job_by_url = AsyncMock(return_value=existing_job)

            jobs = await service._discover_from_search(job_source_search)

            assert jobs == [existing_job]

    @pytest.mark.asyncio
    async def test_existing_relevance_pipeline_integration(self, mock_db, job_source_search, sample_profile):
        """Test that discovered jobs pass through the existing relevance pipeline when run_discovery is called."""
        service = JobDiscoveryService(mock_db, job_source_search.user_id)

        service.ai_integration = AsyncMock()
        service.ai_integration.get_user_profile = AsyncMock(return_value=sample_profile)
        service.ai_integration.check_job_relevance = AsyncMock(
            return_value=MagicMock(relevant=True, confidence=0.8, reason="Good match")
        )

        serpapi_response = {
            "jobs_results": [
                {
                    "title": "Senior Python Developer",
                    "company_name": "TechCorp",
                    "location": "Remote",
                    "description": "We are looking for a Senior Python Developer with React and AWS experience...",
                    "apply_options": [{"title": "Indeed", "link": "https://indeed.com/viewjob?jk=123"}],
                },
            ]
        }

        with patch('httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client.get.return_value = create_mock_response(serpapi_response)

            service._get_job_by_url = AsyncMock(return_value=None)
            service._create_provider_mapping = AsyncMock(return_value=True)
            service._save_job_if_new = AsyncMock(return_value=True)

            # Mock get_active_sources to return our test source
            service.get_active_sources = AsyncMock(return_value=[job_source_search])

            # Run the full discovery which includes the relevance pipeline
            result = await service.run_discovery()

            assert result["status"] == "completed"
            assert result["jobs_discovered"] == 1
            assert result["jobs_saved"] == 1

    @pytest.mark.asyncio
    async def test_max_results_limit_respected(self, mock_db, job_source_search, sample_profile):
        """Test that max_results limit is respected."""
        job_source_search.max_results = 2

        service = JobDiscoveryService(mock_db, job_source_search.user_id)

        service.ai_integration = AsyncMock()
        service.ai_integration.get_user_profile = AsyncMock(return_value=sample_profile)
        service.ai_integration.check_job_relevance = AsyncMock(
            return_value=MagicMock(relevant=True, confidence=0.8, reason="Good match")
        )

        # Return 5 jobs from API
        serpapi_response = {
            "jobs_results": [
                {"title": f"Job {i}", "company_name": f"Company {i}", "location": "Remote",
                 "description": "Desc", "apply_options": [{"title": "Indeed", "link": f"https://indeed.com/viewjob?jk={i}"}]}
                for i in range(5)
            ]
        }

        with patch('httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client.get.return_value = create_mock_response(serpapi_response)

            service._get_job_by_url = AsyncMock(return_value=None)
            service._create_provider_mapping = AsyncMock(return_value=True)
            service._should_auto_save = AsyncMock(return_value=(True, {}))
            service._save_job_if_new = AsyncMock(return_value=True)

            jobs = await service._discover_from_search(job_source_search)

            # Should only return max_results (2) jobs
            assert len(jobs) == 2


class TestExtractJobsFromSerpapiResponse:
    """Tests for _extract_jobs_from_serpapi_response method."""

    def test_normal_response_parsing(self, mock_db, job_source_search):
        """Test parsing of normal SerpAPI response."""
        service = JobDiscoveryService(mock_db, job_source_search.user_id)

        data = {
            "jobs_results": [
                {
                    "title": "Python Developer",
                    "company_name": "TechCorp",
                    "location": "Remote",
                    "description": "Python job",
                    "apply_options": [{"title": "LinkedIn", "link": "https://linkedin.com/jobs/view/1"}],
                    "via": "LinkedIn",
                    "extensions": ["Full-time"],
                    "job_id": "123",
                }
            ]
        }

        jobs = service._extract_jobs_from_serpapi_response(data, "google_jobs")

        assert len(jobs) == 1
        assert jobs[0]["title"] == "Python Developer"
        assert jobs[0]["company_name"] == "TechCorp"
        assert jobs[0]["url"] == "https://linkedin.com/jobs/view/1"

    def test_missing_jobs_results_key(self, mock_db, job_source_search):
        """Test handling of response without jobs_results key."""
        service = JobDiscoveryService(mock_db, job_source_search.user_id)

        data = {"search_metadata": {}}

        jobs = service._extract_jobs_from_serpapi_response(data, "google_jobs")

        assert len(jobs) == 0

    def test_empty_jobs_results(self, mock_db, job_source_search):
        """Test handling of empty jobs_results array."""
        service = JobDiscoveryService(mock_db, job_source_search.user_id)

        data = {"jobs_results": []}

        jobs = service._extract_jobs_from_serpapi_response(data, "google_jobs")

        assert len(jobs) == 0

    def test_malformed_job_entries_skipped(self, mock_db, job_source_search):
        """Test that non-dict entries in jobs_results are skipped."""
        service = JobDiscoveryService(mock_db, job_source_search.user_id)

        data = {
            "jobs_results": [
                {"title": "Valid Job", "company_name": "Corp", "location": "Remote", "description": "", "apply_options": [{"title": "LinkedIn", "link": "https://linkedin.com/jobs/view/1"}]},
                "not a dict",
                {"title": "Another Valid", "company_name": "Corp2", "location": "Remote", "description": "", "apply_options": [{"title": "Indeed", "link": "https://indeed.com/viewjob?jk=2"}]},
            ]
        }

        jobs = service._extract_jobs_from_serpapi_response(data, "google_jobs")

        assert len(jobs) == 2
        assert jobs[0]["title"] == "Valid Job"
        assert jobs[1]["title"] == "Another Valid"


class TestIsValidJobUrl:
    """Tests for _is_valid_job_url method."""

    def test_valid_https_url(self, mock_db, job_source_search):
        service = JobDiscoveryService(mock_db, job_source_search.user_id)
        assert service._is_valid_job_url("https://example.com/job/123") is True

    def test_valid_http_url(self, mock_db, job_source_search):
        service = JobDiscoveryService(mock_db, job_source_search.user_id)
        assert service._is_valid_job_url("http://example.com/job/123") is True

    def test_invalid_url_no_scheme(self, mock_db, job_source_search):
        service = JobDiscoveryService(mock_db, job_source_search.user_id)
        assert service._is_valid_job_url("example.com/job/123") is False

    def test_invalid_url_no_netloc(self, mock_db, job_source_search):
        service = JobDiscoveryService(mock_db, job_source_search.user_id)
        assert service._is_valid_job_url("https://") is False

    def test_invalid_empty_string(self, mock_db, job_source_search):
        service = JobDiscoveryService(mock_db, job_source_search.user_id)
        assert service._is_valid_job_url("") is False

    def test_invalid_garbage(self, mock_db, job_source_search):
        service = JobDiscoveryService(mock_db, job_source_search.user_id)
        assert service._is_valid_job_url("not-a-url-at-all") is False


class TestMissingProfileWarning:
    """Tests for missing candidate profile warning in discovery."""

    @pytest.mark.asyncio
    async def test_run_discovery_missing_profile_returns_warning(self, mock_db, job_source_search):
        """Test that run_discovery returns warning when no active profile exists."""
        service = JobDiscoveryService(mock_db, job_source_search.user_id)

        # Mock AI integration to return None for profile (no profile exists)
        service.ai_integration = AsyncMock()
        service.ai_integration.get_user_profile = AsyncMock(return_value=None)

        # Mock get_active_sources to return our test source
        service.get_active_sources = AsyncMock(return_value=[job_source_search])

        # Mock discover_jobs_from_source to return some jobs
        mock_jobs = [
            Job(id=uuid4(), url="https://example.com/job/1", title="Job 1", company="Corp 1", portal="Test"),
            Job(id=uuid4(), url="https://example.com/job/2", title="Job 2", company="Corp 2", portal="Test"),
        ]
        service.discover_jobs_from_source = AsyncMock(return_value=mock_jobs)

        result = await service.run_discovery()

        assert result["status"] == "completed"
        assert result["jobs_discovered"] == 2
        assert result["jobs_saved"] == 0
        assert result["warning"] is not None
        assert "No active candidate profile found" in result["warning"]
        assert "Create a profile at POST /api/v1/profiles" in result["warning"]

    @pytest.mark.asyncio
    async def test_run_discovery_with_profile_saves_jobs(self, mock_db, job_source_search, sample_profile):
        """Test that run_discovery saves jobs when active profile exists."""
        service = JobDiscoveryService(mock_db, job_source_search.user_id)

        # Mock AI integration to return profile
        service.ai_integration = AsyncMock()
        service.ai_integration.get_user_profile = AsyncMock(return_value=sample_profile)
        service.ai_integration.check_job_relevance = AsyncMock(
            return_value=MagicMock(relevant=True, confidence=0.8, reason="Good match")
        )

        # Mock get_active_sources to return our test source
        service.get_active_sources = AsyncMock(return_value=[job_source_search])

        # Mock discover_jobs_from_source to return some jobs
        mock_jobs = [
            Job(id=uuid4(), url="https://example.com/job/1", title="Job 1", company="Corp 1", portal="Test"),
            Job(id=uuid4(), url="https://example.com/job/2", title="Job 2", company="Corp 2", portal="Test"),
        ]
        service.discover_jobs_from_source = AsyncMock(return_value=mock_jobs)

        # Mock _should_auto_save to return True for both jobs
        service._should_auto_save = AsyncMock(return_value=(True, {"stage": 2, "confidence": 0.8}))
        service._save_job_if_new = AsyncMock(return_value=True)

        result = await service.run_discovery()

        assert result["status"] == "completed"
        assert result["jobs_discovered"] == 2
        assert result["jobs_saved"] == 2
        assert result["warning"] is None

    @pytest.mark.asyncio
    async def test_discover_jobs_task_missing_profile_warning(self, mock_db, job_source_search):
        """Test that background discover_jobs_task returns warning when no profile exists."""
        # Test the service method directly since worker task just wraps it
        service = JobDiscoveryService(mock_db, job_source_search.user_id)

        # Mock AI integration to return None for profile (no profile exists)
        service.ai_integration = AsyncMock()
        service.ai_integration.get_user_profile = AsyncMock(return_value=None)

        # Mock get_active_sources to return our test source
        service.get_active_sources = AsyncMock(return_value=[job_source_search])

        # Mock discover_jobs_from_source to return some jobs
        mock_jobs = [
            Job(id=uuid4(), url="https://example.com/job/1", title="Job 1", company="Corp 1", portal="Test"),
            Job(id=uuid4(), url="https://example.com/job/2", title="Job 2", company="Corp 2", portal="Test"),
        ]
        service.discover_jobs_from_source = AsyncMock(return_value=mock_jobs)

        result = await service.run_discovery()

        # Verify the result structure matches what the worker task returns
        assert result["status"] == "completed"
        assert result["jobs_discovered"] == 2
        assert result["jobs_saved"] == 0
        assert "warning" in result
        assert "No active candidate profile found" in result["warning"]
