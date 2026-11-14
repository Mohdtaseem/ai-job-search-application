"""Regression coverage for bulk auto-apply queue submission."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest


@pytest.mark.asyncio
async def test_process_selected_jobs_enqueues_ranked_jobs(monkeypatch):
    from app.api.routes import auto_apply
    user = SimpleNamespace(id=uuid4())
    job_id = uuid4()
    saved_job = SimpleNamespace(job_id=job_id, overall_score=85)
    db = AsyncMock()
    query_result = MagicMock()
    query_result.scalars.return_value.all.return_value = [saved_job]
    db.execute.return_value = query_result

    monkeypatch.setattr(
        auto_apply.AutoApplyService,
        "get_or_create_settings",
        AsyncMock(return_value=SimpleNamespace(auto_apply_enabled=True)),
    )
    redis = SimpleNamespace(enqueue_job=AsyncMock())
    from app import worker
    monkeypatch.setattr(worker, "get_redis_pool", AsyncMock(return_value=redis))

    result = await auto_apply.process_selected_jobs(
        auto_apply.ProcessJobsRequest(job_ids=[job_id]), db, user
    )

    assert result == {
        "status": "queued",
        "selected": 1,
        "ranking_queued": 0,
        "auto_apply_queued": 1,
    }
    redis.enqueue_job.assert_awaited_once_with(
        "process_auto_apply_task", str(user.id), [str(job_id)]
    )
