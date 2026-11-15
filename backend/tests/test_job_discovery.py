"""Unit tests for job_discovery service - SerpAPI engine-specific parsing."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
from datetime import datetime

from app.services.job_discovery import JobDiscoveryService, SerpAPIError
from app.models.job import Job, JobSource, JobSourceType
from app.models.profile import CandidateProfile


class TestSerpAPIResponseParsing:
    """Tests for SerpAPI response parsing with different engines."""

    def setup_method(self):
        """Set up test fixtures."""
        self.mock_db = AsyncMock()
        self.user_id = uuid4()
        self.service = JobDiscoveryService(self.mock_db, self.user_id)

        # Sample source
        self.source = JobSource(
            id=uuid4(),
            user_id=self.user_id,
            name="Test Source",
            source_type=JobSourceType.SEARCH,
            url="https://serpapi.com/search",
            search_query="python developer remote",
            max_results=20,
            params={},
            is_active=True,
        )

    def test_extract_jobs_from_google_jobs_basic(self):
        """Test parsing Google Jobs engine response (jobs_results)."""
        serpapi_response = {
            "search_metadata": {"id": "123", "status": "Success"},
            "jobs_results": [
                {
                    "title": "Senior Python Developer",
                    "company_name": "TechCorp Inc",
                    "location": "San Francisco, CA",
                    "description": "We are looking for a Senior Python Developer...",
                    "apply_options": [
                        {"title": "Indeed", "link": "https://www.indeed.com/viewjob?jk=123"},
                        {"title": "LinkedIn", "link": "https://www.linkedin.com/jobs/view/123"},
                        {"title": "Glassdoor", "link": "https://www.glassdoor.com/job/123"},
                    ],
                    "link": "https://example.com/jobs/123",
                    "share_link": "https://www.google.com/goto?url=https://www.indeed.com/viewjob?jk=123",
                    "via": "Google Jobs",
                    "extensions": ["Full-time", "Remote"],
                    "job_id": "abc123",
                },
                {
                    "title": "Backend Engineer",
                    "company_name": "StartupXYZ",
                    "location": "Remote",
                    "description": "Backend Engineer needed...",
                    "apply_options": [{"title": "Indeed", "link": "https://indeed.com/viewjob?jk=456"}],
                    "via": "Google Jobs",
                    "extensions": ["Full-time"],
                    "job_id": "def456",
                },
            ],
        }

        jobs = self.service._extract_jobs_from_google_jobs(serpapi_response)

        assert len(jobs) == 2
        assert jobs[0]["title"] == "Senior Python Developer"
        assert jobs[0]["company_name"] == "TechCorp Inc"
        assert jobs[0]["location"] == "San Francisco, CA"
        assert jobs[0]["url"] == "https://www.linkedin.com/jobs/view/123"
        assert jobs[0]["application_options"] == [
            {"provider": "LinkedIn", "url": "https://www.linkedin.com/jobs/view/123"},
            {"provider": "Indeed", "url": "https://www.indeed.com/viewjob?jk=123"},
        ]
        assert jobs[0]["via"] == "Google Jobs"
        assert jobs[1]["title"] == "Backend Engineer"
        assert jobs[1]["company_name"] == "StartupXYZ"
        assert jobs[1]["url"] == "https://indeed.com/viewjob?jk=456"

    def test_extract_jobs_from_google_jobs_empty(self):
        """Test parsing empty Google Jobs response."""
        serpapi_response = {"jobs_results": []}
        jobs = self.service._extract_jobs_from_google_jobs(serpapi_response)
        assert jobs == []

    def test_extract_jobs_from_google_jobs_missing_key(self):
        """Test parsing Google Jobs response without jobs_results key."""
        serpapi_response = {"search_metadata": {"status": "Success"}}
        jobs = self.service._extract_jobs_from_google_jobs(serpapi_response)
        assert jobs == []

    def test_job_board_url_filter_matches_board_host_only(self):
        """Portal-scoped discovery must reject unrelated hosts and lookalikes."""
        assert self.service._url_matches_domain("https://www.linkedin.com/jobs/view/123", "linkedin.com")
        assert self.service._url_matches_domain("https://uk.indeed.com/viewjob?jk=abc", "indeed.com")
        assert not self.service._url_matches_domain("https://example.com/jobs/indeed.com", "indeed.com")
        assert not self.service._url_matches_domain("https://indeed.com.example.org/viewjob", "indeed.com")
        assert not self.service._url_matches_domain("not a URL", "indeed.com")

    @pytest.mark.parametrize(
        ("option", "provider"),
        [
            ({"title": "LinkedIn", "link": "https://uk.linkedin.com/jobs/view/12"}, "LinkedIn"),
            ({"title": "Indeed", "link": "https://indeed.com/viewjob?jk=12"}, "Indeed"),
        ],
    )
    def test_google_jobs_accepts_linkedin_only_and_indeed_only(self, option, provider):
        parsed = self.service._extract_jobs_from_google_jobs({"jobs_results": [{
            "title": "Developer", "company_name": "Example Co", "apply_options": [option],
        }]})
        assert len(parsed) == 1
        assert parsed[0]["application_options"] == [{"provider": provider, "url": option["link"]}]
        assert parsed[0]["url"] == option["link"]

    def test_google_jobs_rejects_unsupported_providers_and_redirects(self):
        rejected_urls = [
            "https://glassdoor.com/job/1", "https://naukri.com/job-listings/1",
            "https://wellfound.com/jobs/1", "https://monster.com/job/1",
            "https://jobrapido.com/job/1", "https://www.google.com/goto?url=https://indeed.com/viewjob",
            "https://indeed.com.evil.example/viewjob", "https://notlinkedin.com/jobs/view/1",
            "ftp://linkedin.com/jobs/view/1", "not a URL", "https://linkedin.com/jobs/search/?keywords=engineer",
            "https://indeed.com/", "https://indeed.com:99999/viewjob?jk=bad-port",
        ]
        parsed = self.service._extract_jobs_from_google_jobs({"jobs_results": [
            {"title": f"Rejected {index}", "apply_options": [{"title": "Apply", "link": url}]}
            for index, url in enumerate(rejected_urls)
        ]})
        assert parsed == []

    def test_google_jobs_skips_jobs_without_supported_options(self):
        parsed = self.service._extract_jobs_from_google_jobs({"jobs_results": [
            {"title": "No options", "share_link": "https://google.com/goto?job=1"},
            {"title": "Unsupported only", "apply_options": [{"link": "https://glassdoor.com/job/1"}]},
        ]})
        assert parsed == []

    def test_google_jobs_accepts_direct_supported_source_link_fallback(self):
        parsed = self.service._extract_jobs_from_google_jobs({"jobs_results": [{
            "title": "Direct Indeed job", "source_link": "https://ca.indeed.com/viewjob?jk=direct",
            "share_link": "https://google.com/goto?job=1",
        }]})
        assert parsed[0]["url"] == "https://ca.indeed.com/viewjob?jk=direct"
        assert parsed[0]["application_options"] == [{
            "provider": "Indeed", "url": "https://ca.indeed.com/viewjob?jk=direct",
        }]

    def test_duplicate_google_jobs_merge_supported_options(self):
        first = {"title": "Developer", "company_name": "Example Co", "job_id": "same-id",
                 "apply_options": [{"title": "Indeed", "link": "https://indeed.com/viewjob?jk=1"}]}
        second = {"title": "Developer", "company_name": "Example Co", "job_id": "same-id",
                  "apply_options": [{"title": "LinkedIn", "link": "https://linkedin.com/jobs/view/1"}]}
        parsed = self.service._extract_jobs_from_google_jobs({"jobs_results": [first, second]})
        merged = self.service._deduplicate_supported_job_results(parsed)
        assert len(merged) == 1
        assert merged[0]["url"] == "https://linkedin.com/jobs/view/1"
        assert merged[0]["application_options"] == [
            {"provider": "LinkedIn", "url": "https://linkedin.com/jobs/view/1"},
            {"provider": "Indeed", "url": "https://indeed.com/viewjob?jk=1"},
        ]

    @pytest.mark.asyncio
    async def test_existing_job_merges_new_supported_options_without_losing_old_ones(self):
        existing = Job(
            id=uuid4(), url="https://indeed.com/viewjob?jk=old", title="Backend Engineer",
            company="Example Co", raw_data={"application_options": [
                {"provider": "Indeed", "url": "https://indeed.com/viewjob?jk=old"},
            ]},
        )
        self.service._get_job_by_url = AsyncMock(side_effect=[None, existing])
        self.service._create_provider_mapping = AsyncMock()

        with patch("httpx.AsyncClient") as client_class, patch("app.services.job_discovery.settings") as mock_settings:
            mock_settings.SERPAPI_KEY = "test-key"
            client = AsyncMock()
            client_class.return_value.__aenter__.return_value = client
            client.get.return_value = MagicMock(status_code=200, json=lambda: {"jobs_results": [{
                "title": "Backend Engineer", "company_name": "Example Co", "job_id": "same-job",
                "apply_options": [
                    {"title": "LinkedIn", "link": "https://linkedin.com/jobs/view/123"},
                    {"title": "Indeed", "link": "https://indeed.com/viewjob?jk=old"},
                ],
            }]})
            jobs = await self.service._discover_from_search(JobSource(
                id=uuid4(), user_id=self.user_id, name="Google Jobs (profile)",
                source_type=JobSourceType.SEARCH, url="https://serpapi.com/search",
                params={"engine": "google_jobs"}, search_query="backend engineer jobs",
                max_results=20, is_active=True,
            ))

        assert jobs == [existing]
        assert existing.raw_data["application_options"] == [
            {"provider": "LinkedIn", "url": "https://linkedin.com/jobs/view/123"},
            {"provider": "Indeed", "url": "https://indeed.com/viewjob?jk=old"},
        ]

    @pytest.mark.asyncio
    async def test_existing_profile_sources_are_reused_and_legacy_sources_deactivated(self):
        profile = MagicMock(
            linkedin_headline="Software Engineer", experience=[],
            technical_skills=["Python", "React", "AWS"], location="Delhi",
        )
        unified = JobSource(
            id=uuid4(), user_id=self.user_id, name="Google Jobs (profile)",
            source_type=JobSourceType.SEARCH, url="https://serpapi.com/search",
            params={"engine": "google"}, search_query="old query", max_results=20, is_active=False,
        )
        duplicate_unified = JobSource(
            id=uuid4(), user_id=self.user_id, name="Google Jobs (profile)",
            source_type=JobSourceType.SEARCH, url="https://serpapi.com/search",
            params={"engine": "google"}, search_query="duplicate", max_results=20, is_active=True,
        )
        legacy_names = (
            "LinkedIn Jobs (profile)", "Indeed Jobs (profile)", "Naukri Jobs (profile)",
            "Glassdoor Jobs (profile)", "Wellfound Jobs (profile)", "Monster Jobs (profile)",
        )
        legacy = [JobSource(
            id=uuid4(), user_id=self.user_id, name=name, source_type=JobSourceType.SEARCH,
            url="https://serpapi.com/search", params={"engine": "google"}, is_active=True,
        ) for name in legacy_names]
        result = MagicMock()
        result.scalars.return_value.all.return_value = [unified, duplicate_unified, *legacy]
        self.mock_db.execute.return_value = result
        self.service.ai_integration = AsyncMock()
        self.service.ai_integration.get_user_profile = AsyncMock(return_value=profile)

        with patch("app.services.job_discovery.settings") as mock_settings:
            mock_settings.SERPAPI_KEY = "test-key"
            source, created = await self.service.ensure_profile_search_source()

        assert source is unified
        assert created is False
        assert source.params == {
            "engine": "google_jobs", "location": "Delhi",
            "queries": ["Software Engineer", "Software Engineer Python React"],
        }
        assert source.search_query == "Software Engineer"
        assert source.is_active is True
        assert duplicate_unified.is_active is False
        assert all(not old_source.is_active for old_source in legacy)
        self.mock_db.add.assert_not_called()

    @pytest.mark.asyncio
    async def test_profile_source_is_created_once_when_no_unified_source_exists(self):
        profile = MagicMock(
            linkedin_headline="Backend Engineer", experience=[],
            technical_skills=["Python", "PostgreSQL"], location=None,
        )
        result = MagicMock()
        result.scalars.return_value.all.return_value = []
        self.mock_db.execute.return_value = result
        self.service.ai_integration = AsyncMock()
        self.service.ai_integration.get_user_profile = AsyncMock(return_value=profile)

        with patch("app.services.job_discovery.settings") as mock_settings:
            mock_settings.SERPAPI_KEY = "test-key"
            source, created = await self.service.ensure_profile_search_source()

        assert created is True
        assert source.name == "Google Jobs (profile)"
        assert source.params == {
            "engine": "google_jobs",
            "queries": ["Backend Engineer", "Backend Engineer Python PostgreSQL"],
        }
        assert source.search_query == "Backend Engineer"
        self.mock_db.add.assert_called_once_with(source)

    def test_extract_jobs_from_google_organic_linkedin(self):
        """Test parsing Google Web Search organic results for LinkedIn jobs."""
        serpapi_response = {
            "search_metadata": {"id": "123", "status": "Success"},
            "organic_results": [
                {
                    "title": "Software Engineer at Google",
                    "link": "https://www.linkedin.com/jobs/view/123456789",
                    "snippet": "Google is looking for a Software Engineer...",
                    "displayed_link": "linkedin.com › jobs › view",
                },
                {
                    "title": "Senior Developer at Microsoft",
                    "link": "https://www.linkedin.com/jobs/view/987654321",
                    "snippet": "Microsoft seeks a Senior Developer...",
                    "rich_snippet": {
                        "type": "job_posting",
                        "hiring_organization": {"name": "Microsoft"},
                        "job_location": {
                            "address": {
                                "addressLocality": "Redmond",
                                "addressRegion": "WA",
                                "addressCountry": "US"
                            }
                        }
                    },
                },
            ],
        }

        jobs = self.service._extract_jobs_from_google_organic(serpapi_response)

        assert len(jobs) == 2
        assert jobs[0]["title"] == "Software Engineer at Google"
        assert jobs[0]["url"] == "https://www.linkedin.com/jobs/view/123456789"
        assert jobs[0]["company_name"] == "Google"  # Extracted from "at Google"
        assert "Google is looking" in jobs[0]["description"]

        assert jobs[1]["title"] == "Senior Developer at Microsoft"
        assert jobs[1]["company_name"] == "Microsoft"  # From rich_snippet
        assert jobs[1]["location"] == "Redmond, WA, US"  # From rich_snippet

    def test_extract_jobs_from_google_organic_keeps_only_supported_application_hosts(self):
        """Ignore unrelated career pages and retain the direct Indeed job URL."""
        serpapi_response = {
            "organic_results": [
                {
                    "title": "Python Developer at TechCorp",
                    "link": "https://techcorp.com/careers/python-dev",
                    "snippet": "TechCorp is hiring a Python Developer...",
                    "rich_snippet": {
                        "type": "job_posting",
                        "hiring_organization": {"name": "TechCorp"},
                        "job_location": {
                            "address": {
                                "addressLocality": "Austin",
                                "addressRegion": "TX",
                                "addressCountry": "US"
                            }
                        }
                    },
                },
                {
                    "title": "Backend Engineer",
                    "link": "https://indeed.com/viewjob?jk=12345",
                    "snippet": "Company confidential - Backend Engineer needed...",
                },
            ],
        }

        jobs = self.service._extract_jobs_from_google_organic(serpapi_response)

        assert len(jobs) == 1
        assert jobs[0]["title"] == "Backend Engineer"
        assert jobs[0]["url"] == "https://indeed.com/viewjob?jk=12345"
        assert jobs[0]["application_options"] == [{
            "provider": "Indeed", "url": "https://indeed.com/viewjob?jk=12345",
        }]
        assert jobs[0]["company_name"] == "Unknown"
        assert jobs[0]["location"] == ""
        assert jobs[0]["via"] == "Indeed"

    def test_extract_jobs_from_google_organic_filters_non_jobs(self):
        """Test that non-job results are filtered out."""
        serpapi_response = {
            "organic_results": [
                {
                    "title": "Python Developer at TechCorp",
                    "link": "https://www.linkedin.com/jobs/view/123",
                    "snippet": "TechCorp is hiring...",
                },
                {
                    "title": "How to become a Python Developer - YouTube",
                    "link": "https://youtube.com/watch?v=abc123",
                    "snippet": "In this video we explain...",
                },
                {
                    "title": "Python Developer jobs - Reddit discussion",
                    "link": "https://reddit.com/r/python/comments/123",
                    "snippet": "Discussion about Python jobs...",
                },
                {
                    "title": "GitHub - awesome-python list",
                    "link": "https://github.com/user/awesome-python",
                    "snippet": "A curated list of awesome Python frameworks...",
                },
            ],
        }

        jobs = self.service._extract_jobs_from_google_organic(serpapi_response)

        # Only supported provider hosts are eligible.
        assert len(jobs) == 1
        assert jobs[0]["title"] == "Python Developer at TechCorp"
        assert jobs[0]["url"] == "https://www.linkedin.com/jobs/view/123"

    def test_extract_jobs_from_google_organic_invalid_urls(self):
        """Test that invalid URLs are filtered out."""
        serpapi_response = {
            "organic_results": [
                {
                    "title": "Valid Job",
                    "link": "https://linkedin.com/jobs/view/123",
                    "snippet": "Valid job posting",
                },
                {
                    "title": "No URL",
                    "snippet": "Missing link field",
                },
                {
                    "title": "Invalid scheme",
                    "link": "ftp://example.com/job/123",
                    "snippet": "FTP URL",
                },
                {
                    "title": "Login page",
                    "link": "https://example.com/login",
                    "snippet": "Login page",
                },
            ],
        }

        jobs = self.service._extract_jobs_from_google_organic(serpapi_response)

        assert len(jobs) == 1
        assert jobs[0]["title"] == "Valid Job"

    def test_build_serpapi_params_google_jobs(self):
        """Test building params for google_jobs engine."""
        params = self.service._build_serpapi_params(
            query="python developer",
            engine="google_jobs",
            api_key="test_key",
            max_results=20,
            source_params={"location": "San Francisco"}
        )

        assert params["engine"] == "google_jobs"
        assert params["q"] == "python developer"
        assert params["api_key"] == "test_key"
        assert "num" not in params
        assert params["location"] == "San Francisco"

    def test_build_serpapi_params_google(self):
        """Test building params for google web search engine."""
        params = self.service._build_serpapi_params(
            query='site:linkedin.com/jobs/view "Software Engineer"',
            engine="google",
            api_key="test_key",
            max_results=20,
            source_params={"location": "India", "gl": "in", "hl": "en"}
        )

        assert params["engine"] == "google"
        assert params["q"] == 'site:linkedin.com/jobs/view "Software Engineer"'
        assert params["api_key"] == "test_key"
        assert params["num"] == 20
        assert params["safe"] == "active"
        assert params["gl"] == "in"
        assert params["hl"] == "en"

    def test_build_serpapi_params_defaults(self):
        """Test default engine when not specified."""
        # Default should be google_jobs for backward compatibility
        params = self.service._build_serpapi_params(
            query="python developer",
            engine="google_jobs",
            api_key="test_key",
            max_results=20,
            source_params=None
        )
        assert params["engine"] == "google_jobs"

    def test_is_valid_job_url(self):
        """Test URL validation."""
        assert self.service._is_valid_job_url("https://example.com/job/123") == True
        assert self.service._is_valid_job_url("http://example.com/job/123") == True
        assert self.service._is_valid_job_url("https://linkedin.com/jobs/view/123") == True
        assert self.service._is_valid_job_url("ftp://example.com/job/123") == False
        assert self.service._is_valid_job_url("not-a-url") == False
        assert self.service._is_valid_job_url("https://example.com/login") == False
        assert self.service._is_valid_job_url("https://example.com/search") == False
        assert self.service._is_valid_job_url("") == False

    def test_parse_serpapi_error(self):
        """Test parsing SerpAPI error responses."""
        # Mock response with JSON error
        mock_response = MagicMock()
        mock_response.json.return_value = {"error": "Invalid API key"}
        mock_response.text = '{"error": "Invalid API key"}'
        mock_response.status_code = 401

        error = self.service._parse_serpapi_error(mock_response)
        assert "Invalid API key" in error

    def test_classify_serpapi_error(self):
        """Test error classification."""
        assert self.service._classify_serpapi_error(401) == "authentication"
        assert self.service._classify_serpapi_error(429) == "rate_limit"
        assert self.service._classify_serpapi_error(500) == "server_error"
        assert self.service._classify_serpapi_error(503) == "server_error"
        assert self.service._classify_serpapi_error(400) == "invalid_parameters"
        assert self.service._classify_serpapi_error(404) == "not_found"
        assert self.service._classify_serpapi_error(403) == "authentication"

    def test_google_jobs_request_omits_undocumented_result_count_parameter(self):
        params = self.service._build_serpapi_params(
            query="Software Engineer", engine="google_jobs", api_key="test_key",
            max_results=20, source_params={"location": "Delhi"},
        )
        assert params == {
            "engine": "google_jobs", "q": "Software Engineer", "api_key": "test_key",
            "location": "Delhi",
        }


class TestCompanyExtractionFromOrganic:
    """Tests for company name extraction from organic results."""

    def setup_method(self):
        self.mock_db = AsyncMock()
        self.user_id = uuid4()
        self.service = JobDiscoveryService(self.mock_db, self.user_id)

    def test_extract_company_from_rich_snippet_job_posting(self):
        """Test company extraction from job_posting rich snippet."""
        result = {
            "rich_snippet": {
                "type": "job_posting",
                "hiring_organization": {"name": "Google"},
            }
        }
        company = self.service._extract_company_from_organic_result(result, "Software Engineer at Google")
        assert company == "Google"

    def test_extract_company_from_organization_rich_snippet(self):
        """Test company extraction from organization rich snippet."""
        result = {
            "rich_snippet": {
                "type": "job_posting",
                "organization": {"name": "Microsoft"},
            }
        }
        company = self.service._extract_company_from_organic_result(result, "Senior Developer")
        assert company == "Microsoft"

    def test_extract_company_from_sitelinks(self):
        """Test company extraction from sitelinks."""
        result = {
            "sitelinks": {
                "inline": [
                    {"title": "Amazon", "link": "https://amazon.com"},
                    {"title": "Careers", "link": "https://amazon.com/careers"},
                ]
            }
        }
        company = self.service._extract_company_from_organic_result(result, "Software Engineer")
        assert company == "Amazon"

    def test_extract_company_from_title_at_pattern(self):
        """Test company extraction from 'at Company' pattern in title."""
        result = {}
        company = self.service._extract_company_from_organic_result(result, "Software Engineer at Google")
        assert company == "Google"

    def test_extract_company_from_title_dash_pattern(self):
        """Test company extraction from 'Company - Title' pattern."""
        result = {}
        company = self.service._extract_company_from_organic_result(result, "Microsoft - Senior Developer")
        assert company == "Microsoft"

    def test_extract_company_from_title_pipe_pattern(self):
        """Test company extraction from 'Company | Title' pattern."""
        result = {}
        company = self.service._extract_company_from_organic_result(result, "Apple | iOS Developer")
        assert company == "Apple"

    def test_extract_company_is_hiring_pattern(self):
        """Test company extraction from 'Company is hiring' pattern."""
        result = {}
        company = self.service._extract_company_from_organic_result(result, "Tesla is hiring for multiple roles")
        assert company == "Tesla"

    def test_extract_company_fallback_unknown(self):
        """Test fallback to Unknown when no pattern matches."""
        result = {}
        company = self.service._extract_company_from_organic_result(result, "Software Engineer Remote Position")
        assert company == "Unknown"

    def test_extract_company_filters_generic_words(self):
        """Test that generic tech words are filtered out as company names."""
        result = {}
        # "Senior" is in GENERIC_TECH_WORDS
        company = self.service._extract_company_from_organic_result(result, "Software Engineer at Senior")
        assert company == "Unknown"


class TestLocationExtractionFromOrganic:
    """Tests for location extraction from organic results."""

    def setup_method(self):
        self.mock_db = AsyncMock()
        self.user_id = uuid4()
        self.service = JobDiscoveryService(self.mock_db, self.user_id)

    def test_extract_location_from_rich_snippet_full(self):
        """Test location extraction from full address in rich snippet."""
        result = {
            "rich_snippet": {
                "type": "job_posting",
                "job_location": {
                    "address": {
                        "addressLocality": "San Francisco",
                        "addressRegion": "CA",
                        "addressCountry": "US"
                    }
                }
            }
        }
        location = self.service._extract_location_from_organic_result(result)
        assert location == "San Francisco, CA, US"

    def test_extract_location_from_rich_snippet_partial(self):
        """Test location extraction from partial address."""
        result = {
            "rich_snippet": {
                "type": "job_posting",
                "job_location": {
                    "address": {
                        "addressLocality": "Austin",
                        "addressCountry": "US"
                    }
                }
            }
        }
        location = self.service._extract_location_from_organic_result(result)
        assert location == "Austin, US"

    def test_extract_location_from_displayed_location(self):
        """Test location extraction from displayed_location field."""
        result = {"displayed_location": "Remote, United States"}
        location = self.service._extract_location_from_organic_result(result)
        assert location == "Remote, United States"

    def test_extract_location_from_location_field(self):
        """Test location extraction from location field."""
        result = {"location": "New York, NY"}
        location = self.service._extract_location_from_organic_result(result)
        assert location == "New York, NY"

    def test_extract_location_empty(self):
        """Test empty location when no fields present."""
        result = {}
        location = self.service._extract_location_from_organic_result(result)
        assert location == ""


class TestSerpAPIErrorHandling:
    """Tests for SerpAPI error handling."""

    def test_serpapi_error_attributes(self):
        """Test SerpAPIError exception attributes."""
        error = SerpAPIError("Test error", status_code=401, error_type="authentication")
        assert str(error) == "Test error"
        assert error.status_code == 401
        assert error.error_type == "authentication"

    def test_serpapi_error_defaults(self):
        """Test SerpAPIError with defaults."""
        error = SerpAPIError("Test error")
        assert error.status_code is None
        assert error.error_type is None


class TestJobDiscoveryIntegration:
    """Integration-style tests for job discovery flow."""

    def setup_method(self):
        self.mock_db = AsyncMock()
        self.user_id = uuid4()
        self.service = JobDiscoveryService(self.mock_db, self.user_id)

    @pytest.mark.asyncio
    async def test_discover_from_search_google_jobs_engine(self):
        """Test discover flow with google_jobs engine."""
        source = JobSource(
            id=uuid4(),
            user_id=self.user_id,
            name="Google Jobs Test",
            source_type=JobSourceType.SEARCH,
            url="https://serpapi.com/search",
            search_query="python developer remote",
            max_results=10,
            params={},  # No engine specified - defaults to google_jobs
            is_active=True,
        )

        # Mock the HTTP response
        with patch("httpx.AsyncClient") as mock_client_class, \
             patch("app.services.job_discovery.settings") as mock_settings:
            mock_settings.SERPAPI_KEY = "test_api_key"
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client

            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "jobs_results": [
                    {
                        "title": "Python Developer",
                        "company_name": "TechCorp",
                        "location": "Remote",
                        "description": "Python Developer needed",
                        "apply_options": [{"title": "LinkedIn", "link": "https://linkedin.com/jobs/view/1"}],
                        "via": "Google Jobs",
                    }
                ]
            }
            mock_client.get.return_value = mock_response

            # Mock database checks
            self.mock_db.execute = AsyncMock(return_value=AsyncMock(scalar_one_or_none=MagicMock(return_value=None)))
            self.mock_db.commit = AsyncMock()
            self.mock_db.refresh = AsyncMock()

            jobs = await self.service._discover_from_search(source)

            assert len(jobs) == 1
            assert jobs[0].title == "Python Developer"
            assert jobs[0].company == "TechCorp"

    @pytest.mark.asyncio
    async def test_discover_from_search_google_engine(self):
        """Test discover flow with google web search engine."""
        source = JobSource(
            id=uuid4(),
            user_id=self.user_id,
            name="LinkedIn Search",
            source_type=JobSourceType.SEARCH,
            url="https://serpapi.com/search",
            search_query='site:linkedin.com/jobs/view "Software Engineer"',
            max_results=10,
            params={"engine": "google", "gl": "us", "hl": "en"},
            is_active=True,
        )

        with patch("httpx.AsyncClient") as mock_client_class, \
             patch("app.services.job_discovery.settings") as mock_settings:
            mock_settings.SERPAPI_KEY = "test_api_key"
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client

            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "organic_results": [
                    {
                        "title": "Software Engineer at Google",
                        "link": "https://linkedin.com/jobs/view/123",
                        "snippet": "Google is hiring...",
                        "rich_snippet": {
                            "type": "job_posting",
                            "hiring_organization": {"name": "Google"},
                        }
                    }
                ]
            }
            mock_client.get.return_value = mock_response

            self.mock_db.execute = AsyncMock(return_value=AsyncMock(scalar_one_or_none=MagicMock(return_value=None)))
            self.mock_db.commit = AsyncMock()
            self.mock_db.refresh = AsyncMock()

            jobs = await self.service._discover_from_search(source)

            assert len(jobs) == 1
            assert jobs[0].title == "Software Engineer at Google"
            assert jobs[0].company == "Google"
            assert jobs[0].url == "https://linkedin.com/jobs/view/123"

    @pytest.mark.asyncio
    async def test_discover_from_search_serpapi_auth_error(self):
        """Test handling of SerpAPI authentication error."""
        source = JobSource(
            id=uuid4(),
            user_id=self.user_id,
            name="Test Source",
            source_type=JobSourceType.SEARCH,
            url="https://serpapi.com/search",
            search_query="python developer",
            max_results=10,
            params={},
            is_active=True,
        )

        with patch("httpx.AsyncClient") as mock_client_class, \
             patch("app.services.job_discovery.settings") as mock_settings:
            mock_settings.SERPAPI_KEY = "test_api_key"
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client

            mock_response = MagicMock()
            mock_response.status_code = 401
            mock_response.json.return_value = {"error": "Invalid API key"}
            mock_response.text = '{"error": "Invalid API key"}'
            mock_client.get.return_value = mock_response

            assert await self.service._discover_from_search(source) == []
            assert self.service._last_search_outcome["status"] == "error"
            assert self.service._last_search_outcome["errors"] == [{"type": "authentication", "query_index": 1}]

    @pytest.mark.asyncio
    async def test_discover_from_search_serpapi_rate_limit(self):
        """Test handling of SerpAPI rate limit error."""
        source = JobSource(
            id=uuid4(),
            user_id=self.user_id,
            name="Test Source",
            source_type=JobSourceType.SEARCH,
            url="https://serpapi.com/search",
            search_query="python developer",
            max_results=10,
            params={},
            is_active=True,
        )

        with patch("httpx.AsyncClient") as mock_client_class, \
             patch("app.services.job_discovery.settings") as mock_settings:
            mock_settings.SERPAPI_KEY = "test_api_key"
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client

            mock_response = MagicMock()
            mock_response.status_code = 429
            mock_response.json.return_value = {"error": "Rate limit exceeded"}
            mock_response.text = '{"error": "Rate limit exceeded"}'
            mock_client.get.return_value = mock_response

            mock_client.get.side_effect = [mock_response, mock_response]
            assert await self.service._discover_from_search(source) == []
            assert self.service._last_search_outcome["errors"] == [{"type": "rate_limit", "query_index": 1}]
            assert mock_client.get.await_count == 2

    @pytest.mark.asyncio
    async def test_discover_from_search_timeout(self):
        """Test handling of SerpAPI timeout."""
        source = JobSource(
            id=uuid4(),
            user_id=self.user_id,
            name="Test Source",
            source_type=JobSourceType.SEARCH,
            url="https://serpapi.com/search",
            search_query="python developer",
            max_results=10,
            params={},
            is_active=True,
        )

        import httpx
        with patch("httpx.AsyncClient") as mock_client_class, \
             patch("app.services.job_discovery.settings") as mock_settings:
            mock_settings.SERPAPI_KEY = "test_api_key"
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client.get.side_effect = httpx.TimeoutException("Timeout")

            assert await self.service._discover_from_search(source) == []
            assert self.service._last_search_outcome["status"] == "error"
            assert self.service._last_search_outcome["errors"] == [{"type": "timeout", "query_index": 1}]
            assert mock_client.get.await_count == 2


class TestDuplicatePrevention:
    """Tests for duplicate job prevention."""

    def setup_method(self):
        self.mock_db = AsyncMock()
        self.user_id = uuid4()
        self.service = JobDiscoveryService(self.mock_db, self.user_id)

    @pytest.mark.asyncio
    async def test_existing_global_job_is_returned_for_user_saving(self):
        """A global URL duplicate remains discoverable for per-user saving."""
        source = JobSource(
            id=uuid4(),
            user_id=self.user_id,
            name="Test Source",
            source_type=JobSourceType.SEARCH,
            url="https://serpapi.com/search",
            search_query="python developer",
            max_results=10,
            params={},
            is_active=True,
        )

        existing_job = Job(
            id=uuid4(),
            url="https://indeed.com/viewjob?jk=123",
            title="Existing Job",
            company="Existing Corp",
            scraped_at=datetime.now(),
        )

        with patch("httpx.AsyncClient") as mock_client_class, \
             patch("app.services.job_discovery.settings") as mock_settings:
            mock_settings.SERPAPI_KEY = "test_api_key"
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client

            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "jobs_results": [
                    {
                        "title": "Existing Job",
                        "company_name": "Existing Corp",
                        "location": "Remote",
                        "description": "Existing job",
                        "apply_options": [{"title": "Indeed", "link": "https://indeed.com/viewjob?jk=123"}],
                    }
                ]
            }
            mock_client.get.return_value = mock_response

            # Mock database to return existing job
            self.mock_db.execute = AsyncMock(return_value=AsyncMock(scalar_one_or_none=MagicMock(return_value=existing_job)))

            jobs = await self.service._discover_from_search(source)

            assert jobs == [existing_job]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
