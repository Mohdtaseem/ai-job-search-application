"""Tests for focused profile searches and user-visible provider outcomes."""
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import httpx
import pytest

from app.models.job import JobSource, JobSourceType
from app.services.job_discovery import JobDiscoveryService


def make_profile(**overrides):
    values = {
        "linkedin_headline": "Full-Stack Developer at Example Company",
        "experience": [
            {"title": "Backend Engineer", "company": "Previous Company"},
            {"title": "Platform Engineer", "company": "Earlier Company"},
        ],
        "technical_skills": ["Python", "React", "AWS", "Python"],
        "location": "Example City",
    }
    values.update(overrides)
    return MagicMock(**values)


def make_source(queries=None, max_results=20):
    user_id = uuid4()
    return JobSource(
        id=uuid4(), user_id=user_id, name="Google Jobs (profile)",
        source_type=JobSourceType.SEARCH, url="https://serpapi.com/search",
        params={"engine": "google_jobs", "location": "Example City", "queries": queries or ["Developer"]},
        search_query=(queries or ["Developer"])[0], max_results=max_results,
        is_active=True, created_at=datetime.now(), updated_at=datetime.now(),
    )


def response(data, status=200):
    result = MagicMock()
    result.status_code = status
    result.json.return_value = data
    result.text = "provider response"
    return result


def job_result(job_id, title, company, options, description="Description"):
    return {
        "job_id": job_id, "title": title, "company_name": company,
        "location": "Example City", "description": description,
        "apply_options": options,
    }


def test_profile_queries_clean_headline_deduplicate_skills_and_use_experience_alternative():
    profile = make_profile()
    queries = JobDiscoveryService._build_profile_search_queries(profile, max_queries=9)
    assert queries == [
        "Full-Stack Developer",
        "Full-Stack Developer Python React",
        "Backend Engineer",
    ]
    assert len(queries) <= 3


def test_profile_query_plan_skips_duplicate_alternative_and_caps_searches():
    profile = make_profile(
        linkedin_headline="Backend Engineer at Example Company",
        experience=[{"title": "Backend Engineer"}, {"title": "Data Analyst"}, {"title": "QA Engineer"}],
        technical_skills=["Go", "Kubernetes", "Docker", "Terraform"],
    )
    assert JobDiscoveryService._build_profile_search_queries(profile, max_queries=2) == [
        "Backend Engineer", "Backend Engineer Go Kubernetes",
    ]
    assert JobDiscoveryService._build_profile_search_queries(profile, max_queries=3) == [
        "Backend Engineer", "Backend Engineer Go Kubernetes", "Data Analyst",
    ]


@pytest.mark.asyncio
async def test_three_queries_merge_jobs_details_and_linkedin_indeed_options():
    source = make_source(["primary", "skills", "alternative", "must-not-run"])
    service = JobDiscoveryService(AsyncMock(), source.user_id)
    service._get_job_by_url = AsyncMock(return_value=None)
    service._create_provider_mapping = AsyncMock()
    linkedin = {"title": "LinkedIn", "link": "https://www.linkedin.com/jobs/view/123"}
    indeed = {"title": "Indeed", "link": "https://indeed.com/viewjob?jk=123"}
    responses = [
        response({"jobs_results": [job_result("stable-1", "Backend Engineer", "Example Co", [linkedin], "Short description")]}),
        response({"jobs_results": [job_result("stable-1", "", "", [indeed], "A longer and more complete description")]}),
        response({"jobs_results": [job_result("stable-2", "Platform Engineer", "Other Co", [indeed])]}),
    ]
    with patch("httpx.AsyncClient") as client_class, patch("app.services.job_discovery.settings") as config:
        config.SERPAPI_KEY = "test-key"
        config.JOB_DISCOVERY_MAX_SEARCHES_PER_OPERATION = 3
        client = AsyncMock()
        client_class.return_value.__aenter__.return_value = client
        client.get.side_effect = responses
        jobs = await service._discover_from_search(source)

    assert client.get.await_count == 3
    assert [call.kwargs["params"]["q"] for call in client.get.await_args_list] == ["primary", "skills", "alternative"]
    assert len(jobs) == 2
    merged = next(job for job in jobs if job.title == "Backend Engineer")
    assert merged.description == "A longer and more complete description"
    assert merged.raw_data["application_options"] == [
        {"provider": "LinkedIn", "url": linkedin["link"]},
        {"provider": "Indeed", "url": indeed["link"]},
    ]
    assert merged.raw_data["job_id"] == "stable-1"
    assert "apply_options" not in merged.raw_data
    assert service._last_search_outcome["searches_performed"] == 3


@pytest.mark.asyncio
async def test_profile_search_stops_after_sufficient_eligible_results():
    source = make_source(["primary", "skills", "alternative"], max_results=2)
    service = JobDiscoveryService(AsyncMock(), source.user_id)
    service._get_job_by_url = AsyncMock(return_value=None)
    service._create_provider_mapping = AsyncMock()
    payload = {"jobs_results": [
        job_result("one", "Developer One", "Co One", [{"link": "https://linkedin.com/jobs/view/1"}]),
        job_result("two", "Developer Two", "Co Two", [{"link": "https://indeed.com/viewjob?jk=2"}]),
    ]}
    with patch("httpx.AsyncClient") as client_class, patch("app.services.job_discovery.settings") as config:
        config.SERPAPI_KEY = "test-key"
        config.JOB_DISCOVERY_MAX_SEARCHES_PER_OPERATION = 3
        client = AsyncMock()
        client_class.return_value.__aenter__.return_value = client
        client.get.return_value = response(payload)
        jobs = await service._discover_from_search(source)
    assert len(jobs) == 2
    assert client.get.await_count == 1


@pytest.mark.asyncio
async def test_http_200_no_results_error_is_a_no_results_outcome():
    source = make_source(["no results"])
    service = JobDiscoveryService(AsyncMock(), source.user_id)
    payload = {
        "search_metadata": {"status": "Success"},
        "error": "Google hasn't returned any results for this query.",
    }
    with patch("httpx.AsyncClient") as client_class, patch("app.services.job_discovery.settings") as config:
        config.SERPAPI_KEY = "test-key"
        client = AsyncMock()
        client_class.return_value.__aenter__.return_value = client
        client.get.return_value = response(payload)
        assert await service._discover_from_search(source) == []
    assert service._last_search_outcome["status"] == "no_results"
    assert service._last_search_outcome["errors"] == []
    assert service._last_search_outcome["raw_results_count"] == 0


@pytest.mark.asyncio
async def test_raw_results_without_allowed_application_links_are_reported_separately():
    source = make_source(["provider-filter"])
    service = JobDiscoveryService(AsyncMock(), source.user_id)
    payload = {"jobs_results": [job_result(
        "unsupported", "Developer", "Example Co", [{"title": "Other", "link": "https://glassdoor.com/job/1"}],
    )]}
    with patch("httpx.AsyncClient") as client_class, patch("app.services.job_discovery.settings") as config:
        config.SERPAPI_KEY = "test-key"
        client = AsyncMock()
        client_class.return_value.__aenter__.return_value = client
        client.get.return_value = response(payload)
        assert await service._discover_from_search(source) == []
    assert service._last_search_outcome["status"] == "no_eligible_jobs"
    assert service._last_search_outcome["raw_results_count"] == 1
    assert service._last_search_outcome["eligible_results_count"] == 0


@pytest.mark.asyncio
async def test_http_200_provider_error_is_not_treated_as_empty_success():
    source = make_source(["invalid credentials"])
    service = JobDiscoveryService(AsyncMock(), source.user_id)
    with patch("httpx.AsyncClient") as client_class, patch("app.services.job_discovery.settings") as config:
        config.SERPAPI_KEY = "test-key"
        client = AsyncMock()
        client_class.return_value.__aenter__.return_value = client
        client.get.return_value = response({
            "search_metadata": {"status": "Error"}, "error": "Invalid API key",
        })
        assert await service._discover_from_search(source) == []
    assert service._last_search_outcome["status"] == "error"
    assert service._last_search_outcome["errors"] == [{"type": "authentication", "query_index": 1}]
    assert client.get.await_count == 1


@pytest.mark.asyncio
async def test_transient_timeout_retries_once_within_three_request_budget_and_keeps_partial_results():
    source = make_source(["primary", "skills", "alternative", "fourth"])
    service = JobDiscoveryService(AsyncMock(), source.user_id)
    service._get_job_by_url = AsyncMock(return_value=None)
    service._create_provider_mapping = AsyncMock()
    http_response = response({"jobs_results": [job_result(
        "one", "Developer", "Example Co", [{"link": "https://indeed.com/viewjob?jk=1"}],
    )]})
    with patch("httpx.AsyncClient") as client_class, patch("app.services.job_discovery.settings") as config:
        config.SERPAPI_KEY = "test-key"
        config.JOB_DISCOVERY_MAX_SEARCHES_PER_OPERATION = 3
        client = AsyncMock()
        client_class.return_value.__aenter__.return_value = client
        client.get.side_effect = [httpx.TimeoutException("timeout"), httpx.TimeoutException("timeout"), http_response]
        jobs = await service._discover_from_search(source)
    assert len(jobs) == 1
    assert client.get.await_count == 3
    assert [call.kwargs["params"]["q"] for call in client.get.await_args_list] == ["primary", "primary", "skills"]
    assert service._last_search_outcome["status"] == "partial"
    assert service._last_search_outcome["errors"] == [{"type": "timeout", "query_index": 1}]


def test_job_result_identity_uses_canonical_application_url_when_details_are_missing():
    first = {"application_options": [{"url": "https://www.linkedin.com/jobs/view/123/?utm_source=google"}]}
    second = {"application_options": [{"url": "https://linkedin.com/jobs/view/123"}]}
    assert JobDiscoveryService._job_result_identity(first) == JobDiscoveryService._job_result_identity(second)
