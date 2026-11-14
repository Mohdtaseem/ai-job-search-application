"""Tests for confirmed manual application submission."""
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from app.models.job import Application, ApplicationStatus, GeneratedDocument, Job
from app.models.profile import CandidateProfile
from app.services.application_service import ApplicationService
from app.services.document_service import DocumentService
from app.services.submission_providers import SubmissionResult


def db_result(value):
    result = MagicMock()
    result.scalar_one_or_none.return_value = value
    result.scalars.return_value.all.return_value = value
    return result


@pytest.fixture
def application_context():
    user_id = uuid4()
    job_id = uuid4()
    application = Application(
        id=uuid4(), user_id=user_id, job_id=job_id,
        status=ApplicationStatus.DRAFT, applied_at=datetime.now(timezone.utc),
    )
    job = Job(id=job_id, url="https://example.com/jobs/1", title="Developer", company="Example")
    profile = CandidateProfile(id=uuid4(), user_id=user_id, name="Candidate", technical_skills=["Python"])
    documents = [
        GeneratedDocument(id=uuid4(), user_id=user_id, document_type="cv", file_path="/tmp/cv.pdf"),
        GeneratedDocument(id=uuid4(), user_id=user_id, document_type="cover_letter", file_path="/tmp/cover.pdf"),
    ]
    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[
        db_result(application), db_result(profile), db_result(job), db_result(documents),
    ])
    return db, user_id, application, job


@pytest.mark.asyncio
async def test_unsupported_portal_stays_draft_and_returns_manual_url(application_context):
    db, user_id, application, job = application_context
    manual_result = SubmissionResult.manual_required(
        portal_url=job.url,
        reason="This job portal requires you to apply manually.",
    )
    with patch("app.services.auto_apply_service.AutoApplyService.get_or_create_settings", new_callable=AsyncMock), \
         patch("app.services.auto_apply_service.AutoApplyService._submit_application", new_callable=AsyncMock, return_value=manual_result), \
         patch("app.services.auto_apply_service.AutoApplyService.close", new_callable=AsyncMock):
        result = await ApplicationService(db, user_id).submit_application(application.id)

    assert result["status"] == "manual_required"
    assert result["job_url"] == job.url
    assert application.status == ApplicationStatus.DRAFT
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_application_is_marked_submitted_only_after_provider_success(application_context):
    db, user_id, application, job = application_context
    submitted = SubmissionResult.success_result(
        portal_application_id="provider-application-1",
        portal_url=job.url,
    )
    with patch("app.services.auto_apply_service.AutoApplyService.get_or_create_settings", new_callable=AsyncMock), \
         patch("app.services.auto_apply_service.AutoApplyService._submit_application", new_callable=AsyncMock, return_value=submitted), \
         patch("app.services.auto_apply_service.AutoApplyService.close", new_callable=AsyncMock):
        result = await ApplicationService(db, user_id).submit_application(application.id)

    assert result["status"] == "submitted"
    assert application.status == ApplicationStatus.SUBMITTED
    assert application.submitted_at is not None


@pytest.mark.asyncio
async def test_missing_documents_returns_without_blocking_or_submitting(application_context):
    db, user_id, application, _job = application_context
    db.execute = AsyncMock(side_effect=[
        db_result(application),
        db_result(CandidateProfile(id=uuid4(), user_id=user_id, name="Candidate")),
        db_result(_job),
        db_result([]),
    ])

    with patch.object(DocumentService, "generate_application_documents", new_callable=AsyncMock) as generate, \
         patch("app.services.auto_apply_service.AutoApplyService._submit_application", new_callable=AsyncMock) as submit:
        result = await ApplicationService(db, user_id).submit_application(application.id)

    assert result["status"] == "needs_documents"
    assert application.status == ApplicationStatus.DRAFT
    generate.assert_not_awaited()
    submit.assert_not_awaited()
