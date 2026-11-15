import pytest
from uuid import uuid4

from app.core.application_urls import normalize_application_url, sanitize_application_raw_data
from app.schemas.job import JobResponse
from app.services.job_discovery import JobDiscoveryService


@pytest.mark.parametrize("url", [
    "https://linkedin.com/jobs/view/123",
    "https://www.linkedin.com/jobs/view/123/?position=1&pageNum=0",
    "https://uk.linkedin.com/jobs/view/12",
    "https://in.linkedin.com/jobs/view/123",
    "https://in.linkedin.com/jobs/view/deloitte-senior-consultant-risk-advisory-4101234567",
    "https://linkedin.com:443/jobs/view/123",
])
def test_accepts_direct_linkedin_job_details(url):
    result = normalize_application_url(url)
    assert result is not None
    assert result[0] == "LinkedIn"


def test_accepts_deloitte_slug_linked_in_discovery_options():
    url = "https://in.linkedin.com/jobs/view/deloitte-senior-consultant-risk-advisory-4101234567"
    options = JobDiscoveryService._extract_supported_application_options([{"title": "Deloitte", "link": url}])
    assert options == [{"provider": "LinkedIn", "url": url}]


@pytest.mark.parametrize("url", [
    "https://indeed.com/viewjob?jk=abc123",
    "https://www.indeed.com/viewjob/?from=serp&jk=abc123",
    "https://uk.indeed.com/viewjob?jk=abc123",
    "https://ca.indeed.com/viewjob?jk=abc123",
    "https://indeed.com:443/viewjob?jk=abc123",
])
def test_accepts_direct_indeed_job_details(url):
    result = normalize_application_url(url)
    assert result is not None
    assert result[0] == "Indeed"


@pytest.mark.parametrize("url", [
    "http://linkedin.com/jobs/view/123",
    "http://indeed.com/viewjob?jk=123",
    "https://linkedin.com:444/jobs/view/123",
    "https://indeed.com:8443/viewjob?jk=123",
    "https://indeed.com/rc/clk?jk=123",
    "https://indeed.com/pagead/clk?jk=123",
    "https://google.com/url?q=https://linkedin.com/jobs/view/123",
    "https://linkedin.com.evil.example/jobs/view/123",
    "https://evil-linkedin.com/jobs/view/123",
    "https://staging.linkedin.com/jobs/view/123",
    "https://au.indeed.com/viewjob?jk=123",
    "https://indeed.com.evil.example/viewjob?jk=123",
    "https://bit.ly/abc123",
    "https://user:pass@linkedin.com/jobs/view/123",
    "https://linkedin.com/jobs/search/?keywords=engineer",
    "https://in.linkedin.com/jobs/view/deloitte-senior-consultant-risk-advisory",
    "https://indeed.com/viewjob",
    "https://indeed.com/viewjob?jk=123&redirect=https://evil.example",
    "https://linkedin.com/jobs/view/123#apply",
    "https://linkedin.com:bad/jobs/view/123",
    "https://linkedin.com:/jobs/view/123",
    "https://indeed.com/viewjob?jk=%ZZ",
    "https:///jobs/view/123",
    "https://linkedin.com\\@evil.example/jobs/view/123",
])
def test_rejects_non_direct_or_malformed_links(url):
    assert normalize_application_url(url) is None


def test_normalization_deduplicates_default_port_trailing_slash_and_tracking():
    variants = [
        "https://www.linkedin.com:443/jobs/view/123/?utm_source=serp&position=1",
        "https://www.linkedin.com/jobs/view/123?position=1",
    ]
    normalized = [normalize_application_url(url)[1] for url in variants]
    assert normalized == ["https://www.linkedin.com/jobs/view/123?position=1"] * 2
    jobs = [{"application_options": [{"url": url}]} for url in variants]
    merged = JobDiscoveryService._deduplicate_supported_job_results(jobs)
    assert len(merged) == 1
    assert merged[0]["application_options"] == [{
        "provider": "LinkedIn", "url": "https://www.linkedin.com/jobs/view/123?position=1",
    }]


def test_keeps_both_supported_providers_and_sanitizes_api_response():
    safe_linkedin = "https://www.linkedin.com/jobs/view/123"
    safe_indeed = "https://indeed.com/viewjob?jk=456"
    unsafe = "https://indeed.com/rc/clk?jk=bad"
    options = JobDiscoveryService._extract_supported_application_options([
        {"link": safe_indeed}, {"link": safe_linkedin}, {"link": unsafe},
    ])
    assert options == [
        {"provider": "LinkedIn", "url": safe_linkedin},
        {"provider": "Indeed", "url": safe_indeed},
    ]

    response = JobResponse.model_validate({
        "id": uuid4(), "url": safe_linkedin, "title": "Engineer", "raw_data": {
            "application_options": options + [{"provider": "Indeed", "url": unsafe}],
            "apply_options": [{"link": unsafe}],
            "share_link": "https://google.com/url?q=https://indeed.com/viewjob?jk=456",
            "source_link": safe_indeed,
        },
        "scraped_at": "2026-11-15T00:00:00Z",
        "created_at": "2026-11-15T00:00:00Z",
        "updated_at": "2026-11-15T00:00:00Z",
    })
    assert response.raw_data["application_options"] == options
    assert "apply_options" not in response.raw_data
    assert "share_link" not in response.raw_data
    assert response.raw_data["source_link"] == safe_indeed


def test_persisted_raw_payload_drops_unsafe_provider_url_fields():
    safe = sanitize_application_raw_data({
        "application_options": [{"link": "https://indeed.com/viewjob?jk=789"}],
        "apply_options": [{"link": "https://indeed.com/rc/clk?jk=bad"}],
        "apply_link": "https://bit.ly/job",
        "share_link": "https://google.com/url?q=https://linkedin.com/jobs/view/123",
    })
    assert safe["application_options"] == [{
        "provider": "Indeed", "url": "https://indeed.com/viewjob?jk=789",
    }]
    assert "apply_options" not in safe
    assert "apply_link" not in safe
    assert "share_link" not in safe
