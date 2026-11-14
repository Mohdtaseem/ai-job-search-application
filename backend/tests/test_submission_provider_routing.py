from unittest.mock import patch
from uuid import uuid4

import pytest

from app.services import manual_provider  # noqa: F401 - registers the fallback
from app.services.submission_providers import JobApplicationData, get_provider_for_job


def make_job(url: str, portal: str = "SerpAPI Google Jobs Test") -> JobApplicationData:
    return JobApplicationData(
        job_id=uuid4(),
        job_title="Software Engineer",
        company="Example Co",
        location="Remote",
        job_url=url,
        job_description="",
        portal=portal,
        candidate_name="Candidate Name",
        candidate_email="candidate@example.com",
        cv_content={},
        cover_letter_content={},
    )


@pytest.mark.asyncio
async def test_search_source_uses_actual_greenhouse_url():
    job = make_job("https://boards.greenhouse.io/example/jobs/12345")
    greenhouse = object()
    db = object()

    with patch(
        "app.services.submission_providers.get_ats_provider",
        return_value=greenhouse,
    ) as get_ats_provider:
        selected = await get_provider_for_job(db, job)

    assert selected is greenhouse
    get_ats_provider.assert_called_once_with(db, "greenhouse")
    assert job.provider_job_id == "12345"
    assert job.board_token == "example"


@pytest.mark.asyncio
async def test_unknown_portal_uses_manual_fallback():
    job = make_job("https://careers.example.com/jobs/12345")
    db = object()

    with patch(
        "app.services.submission_providers.get_ats_provider",
        return_value=None,
    ):
        selected = await get_provider_for_job(db, job)

    assert selected is manual_provider.provider_registry.get_provider_by_type("manual")
