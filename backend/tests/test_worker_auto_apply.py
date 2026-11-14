"""Integration tests for worker process_auto_apply_task - aligned with actual implementation."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
from datetime import datetime, timezone

from app.worker import process_auto_apply_task


@pytest.fixture
def mock_db():
    """Mock database session."""
    db = MagicMock()
    db.add = MagicMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    db.execute = AsyncMock()
    db.close = AsyncMock()
    return db


@pytest.fixture
def mock_user_id():
    """Mock user ID."""
    return uuid4()


@pytest.fixture
def sample_job_ids():
    """Sample job IDs for testing."""
    return [uuid4(), uuid4(), uuid4()]


class TestProcessAutoApplyTask:
    """Tests for process_auto_apply_task worker function."""

    @pytest.mark.asyncio
    async def test_process_auto_apply_task_success(self, mock_db, mock_user_id, sample_job_ids):
        """Test successful processing of auto-apply task."""
        ctx = {}
        job_id_strs = [str(jid) for jid in sample_job_ids]

        # Mock the database session factory and service
        with patch('app.worker.get_worker_db_session', return_value=mock_db), \
             patch('app.services.auto_apply_service.AutoApplyService') as mock_service_class:

            mock_service = AsyncMock()
            mock_service_class.return_value = mock_service
            mock_service.process_newly_discovered_jobs.return_value = {
                "processed": 3,
                "eligible": 2,
                "applied": 1,
                "manual_required": 1,
                "failed": 0,
                "skipped": 0,
                "details": [
                    {"job_id": str(sample_job_ids[0]), "status": "applied"},
                    {"job_id": str(sample_job_ids[1]), "status": "manual_required"},
                    {"job_id": str(sample_job_ids[2]), "status": "eligible"},
                ]
            }

            result = await process_auto_apply_task(ctx, str(mock_user_id), job_id_strs)

            assert result["status"] == "success"
            assert result["processed"] == 3
            assert result["eligible"] == 2
            assert result["applied"] == 1
            assert result["manual_required"] == 1
            assert result["failed"] == 0
            assert result["skipped"] == 0

            # Verify service was called with correct job IDs
            mock_service.process_newly_discovered_jobs.assert_called_once()
            call_args = mock_service.process_newly_discovered_jobs.call_args[0][0]
            assert len(call_args) == 3
            assert all(isinstance(jid, type(sample_job_ids[0])) for jid in call_args)

            # Verify db.close was called
            mock_db.close.assert_called()

    @pytest.mark.asyncio
    async def test_process_auto_apply_task_service_error(self, mock_db, mock_user_id, sample_job_ids):
        """Test handling of service error in auto-apply task."""
        ctx = {}
        job_id_strs = [str(jid) for jid in sample_job_ids]

        with patch('app.worker.get_worker_db_session', return_value=mock_db), \
             patch('app.services.auto_apply_service.AutoApplyService') as mock_service_class:

            mock_service = AsyncMock()
            mock_service_class.return_value = mock_service
            mock_service.process_newly_discovered_jobs.side_effect = Exception("Database connection failed")

            result = await process_auto_apply_task(ctx, str(mock_user_id), job_id_strs)

            assert result["status"] == "error"
            assert "Database connection failed" in result["message"]

            # Verify db.close was called even on error
            mock_db.close.assert_called()

    @pytest.mark.asyncio
    async def test_process_auto_apply_task_empty_job_list(self, mock_db, mock_user_id):
        """Test handling of empty job list."""
        ctx = {}
        job_id_strs = []

        with patch('app.worker.get_worker_db_session', return_value=mock_db), \
             patch('app.services.auto_apply_service.AutoApplyService') as mock_service_class:

            mock_service = AsyncMock()
            mock_service_class.return_value = mock_service
            mock_service.process_newly_discovered_jobs.return_value = {
                "processed": 0,
                "eligible": 0,
                "applied": 0,
                "manual_required": 0,
                "failed": 0,
                "skipped": 0,
                "details": []
            }

            result = await process_auto_apply_task(ctx, str(mock_user_id), job_id_strs)

            assert result["status"] == "success"
            assert result["processed"] == 0

            mock_service.process_newly_discovered_jobs.assert_called_once_with([])

    @pytest.mark.asyncio
    async def test_process_auto_apply_task_rate_limited(self, mock_db, mock_user_id, sample_job_ids):
        """Test auto-apply task when rate limit is exceeded."""
        ctx = {}
        job_id_strs = [str(jid) for jid in sample_job_ids]

        with patch('app.worker.get_worker_db_session', return_value=mock_db), \
             patch('app.services.auto_apply_service.AutoApplyService') as mock_service_class:

            mock_service = AsyncMock()
            mock_service_class.return_value = mock_service
            mock_service.process_newly_discovered_jobs.return_value = {
                "processed": 0,
                "skipped": "rate_limit_exceeded",
                "eligible": 0,
                "applied": 0,
                "manual_required": 0,
                "failed": 0,
                "details": []
            }

            result = await process_auto_apply_task(ctx, str(mock_user_id), job_id_strs)

            assert result["status"] == "success"
            assert result["processed"] == 0
            assert result["skipped"] == "rate_limit_exceeded"

    @pytest.mark.asyncio
    async def test_process_auto_apply_task_disabled(self, mock_db, mock_user_id, sample_job_ids):
        """Test auto-apply task when auto-apply is disabled."""
        ctx = {}
        job_id_strs = [str(jid) for jid in sample_job_ids]

        with patch('app.worker.get_worker_db_session', return_value=mock_db), \
             patch('app.services.auto_apply_service.AutoApplyService') as mock_service_class:

            mock_service = AsyncMock()
            mock_service_class.return_value = mock_service
            mock_service.process_newly_discovered_jobs.return_value = {
                "processed": 0,
                "skipped": "auto_apply_disabled",
                "eligible": 0,
                "applied": 0,
                "manual_required": 0,
                "failed": 0,
                "details": []
            }

            result = await process_auto_apply_task(ctx, str(mock_user_id), job_id_strs)

            assert result["status"] == "success"
            assert result["processed"] == 0
            assert result["skipped"] == "auto_apply_disabled"

    @pytest.mark.asyncio
    async def test_process_auto_apply_task_invalid_uuid(self, mock_db, mock_user_id):
        """Test handling of invalid UUID in job list."""
        ctx = {}
        job_id_strs = ["not-a-uuid", str(uuid4())]

        with patch('app.worker.get_worker_db_session', return_value=mock_db), \
             patch('app.services.auto_apply_service.AutoApplyService') as mock_service_class:

            mock_service = AsyncMock()
            mock_service_class.return_value = mock_service
            mock_service.process_newly_discovered_jobs.return_value = {
                "processed": 1,
                "eligible": 1,
                "applied": 0,
                "manual_required": 0,
                "failed": 0,
                "skipped": 0,
                "details": []
            }

            # The worker function converts string IDs to UUIDs, so invalid ones will raise
            result = await process_auto_apply_task(ctx, str(mock_user_id), job_id_strs)

            # Should handle the error gracefully
            assert result["status"] == "error"
            assert "message" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])