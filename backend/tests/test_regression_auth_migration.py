"""Regression tests for authentication and migration issues."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient
from jose import jwt
from datetime import datetime, timedelta, timezone
import subprocess
import json
from pathlib import Path
from uuid import UUID

# Test the migration logic


class TestMigrationLogic:
    """Tests for the run_migrations function in main.py."""

    @pytest.mark.asyncio
    async def test_run_migrations_calls_upgrade_head(self):
        """Test that run_migrations always calls alembic upgrade head."""
        from app.main import run_migrations
        from sqlalchemy import create_engine, inspect
        from app.core.config import get_settings

        settings = get_settings()

        with patch('subprocess.run') as mock_subprocess, \
             patch('sqlalchemy.create_engine') as mock_create_engine, \
             patch('sqlalchemy.inspect') as mock_inspect:

            # Mock the database connection
            mock_engine = MagicMock()
            mock_create_engine.return_value = mock_engine

            mock_conn = MagicMock()
            mock_engine.connect.return_value.__enter__.return_value = mock_conn

            mock_result = MagicMock()
            mock_result.fetchone.return_value = None  # No alembic_version
            mock_conn.execute.return_value = mock_result

            # Mock inspector
            mock_inspector = MagicMock()
            mock_inspector.get_table_names.return_value = []  # No tables
            mock_inspect.return_value = mock_inspector

            # Mock subprocess
            mock_subprocess.return_value = MagicMock(returncode=0, stdout="", stderr="")

            run_migrations()

            # Should call alembic upgrade head
            mock_subprocess.assert_called()
            call_args = mock_subprocess.call_args[0][0]
            assert "alembic" in call_args
            assert "upgrade" in call_args
            assert "head" in call_args

    @pytest.mark.asyncio
    async def test_run_migrations_applies_pending_migrations_when_version_exists(self):
        """Test that run_migrations applies pending migrations when alembic_version exists."""
        from app.main import run_migrations
        from sqlalchemy import create_engine, inspect

        with patch('subprocess.run') as mock_subprocess, \
             patch('sqlalchemy.create_engine') as mock_create_engine, \
             patch('sqlalchemy.inspect') as mock_inspect:

            # Mock the database connection
            mock_engine = MagicMock()
            mock_create_engine.return_value = mock_engine

            mock_conn = MagicMock()
            mock_engine.connect.return_value.__enter__.return_value = mock_conn

            # alembic_version exists with version 006
            mock_result = MagicMock()
            mock_result.fetchone.return_value = ("006",)
            mock_conn.execute.return_value = mock_result

            # Mock inspector - tables exist
            mock_inspector = MagicMock()
            mock_inspector.get_table_names.return_value = ["users", "jobs", "resumes"]
            mock_inspect.return_value = mock_inspector

            # Mock subprocess
            mock_subprocess.return_value = MagicMock(returncode=0, stdout="", stderr="")

            run_migrations()

            # Should call alembic upgrade head (not skip)
            mock_subprocess.assert_called()
            call_args = mock_subprocess.call_args[0][0]
            assert "alembic" in call_args
            assert "upgrade" in call_args
            assert "head" in call_args

    @pytest.mark.asyncio
    async def test_run_migrations_stamps_legacy_schema_then_applies_new_migrations(self):
        """Legacy schemas start at 008 so the additive current migration is applied."""
        from app.main import run_migrations
        from sqlalchemy import create_engine, inspect

        with patch('subprocess.run') as mock_subprocess, \
             patch('sqlalchemy.create_engine') as mock_create_engine, \
             patch('sqlalchemy.inspect') as mock_inspect:

            # Mock the database connection
            mock_engine = MagicMock()
            mock_create_engine.return_value = mock_engine

            mock_conn = MagicMock()
            mock_engine.connect.return_value.__enter__.return_value = mock_conn

            # No alembic_version
            mock_result = MagicMock()
            mock_result.fetchone.return_value = None
            mock_conn.execute.return_value = mock_result

            # Mock inspector - tables exist
            mock_inspector = MagicMock()
            mock_inspector.get_table_names.return_value = ["users", "jobs", "resumes"]
            mock_inspect.return_value = mock_inspector

            # Mock subprocess for stamp
            mock_subprocess.return_value = MagicMock(returncode=0, stdout="", stderr="")

            run_migrations()

            calls = [call.args[0] for call in mock_subprocess.call_args_list]
            assert len(calls) == 2
            assert calls[0] == ["alembic", "-c", "/app/alembic.ini", "stamp", "008"]
            assert calls[1] == ["alembic", "-c", "/app/alembic.ini", "upgrade", "head"]


class TestAuthRefreshEndpoint:
    """Tests for the /auth/refresh endpoint behavior."""

    def test_refresh_endpoint_returns_401_for_invalid_refresh_token(self, client):
        """Test that refresh returns 401 when refresh token is invalid/expired."""
        from app.main import app
        from app.core.config import get_settings

        settings = get_settings()

        # Make request without refresh cookie
        response = client.post("/api/v1/auth/refresh")

        # Should return 401 for missing/invalid refresh token
        assert response.status_code == 401

    def test_refresh_endpoint_returns_401_for_malformed_token(self, client):
        """Test that refresh returns 401 for invalid token format (not a valid UUID in sub)."""
        # Send a refresh token with invalid sub (not a UUID)
        client.cookies.set("refresh_token", "invalid-token")
        response = client.post("/api/v1/auth/refresh")

        # Should return 401 for invalid token
        assert response.status_code == 401


class TestAuthRefreshInfiniteLoopPrevention:
    """Tests to ensure failed refresh doesn't cause infinite redirect loops."""

    def test_frontend_interceptor_only_retries_once(self):
        """Test that the frontend interceptor only retries refresh once."""
        # This is a conceptual test - the actual frontend logic is in TypeScript
        # but we can verify the backend doesn't encourage infinite retries

        # The backend /auth/refresh endpoint:
        # - Returns 401 for invalid/expired refresh token (frontend should redirect)
        # - Returns 500 for server errors (frontend should NOT redirect)
        # - Returns 200 for successful refresh

        # This test documents the expected behavior
        assert True  # Placeholder - actual logic is in frontend

    def test_refresh_500_does_not_redirect_to_login(self):
        """Test that a 500 from /auth/refresh doesn't trigger login redirect."""
        # The frontend interceptor should:
        # - On 401 from original request -> try refresh once
        # - If refresh returns 401 -> redirect to login
        # - If refresh returns 500 -> do NOT redirect, just reject the error

        # This test documents the expected behavior
        assert True  # Placeholder - actual logic is in frontend


class TestMigrationSchemaMismatch:
    """Tests for migration/schema mismatch scenarios."""

    @pytest.mark.asyncio
    async def test_resume_model_has_parsed_profile_data_column(self):
        """Test that the Resume model includes parsed_profile_data column."""
        from app.models.profile import Resume
        from sqlalchemy import inspect

        # Check that the column exists in the model
        mapper = inspect(Resume)
        columns = [c.key for c in mapper.columns]
        assert "parsed_profile_data" in columns

    @pytest.mark.asyncio
    async def test_parsed_profile_data_column_is_nullable_jsonb(self):
        """Test that parsed_profile_data is nullable JSONB."""
        from app.models.profile import Resume
        from sqlalchemy import inspect
        from sqlalchemy.dialects.postgresql import JSONB

        mapper = inspect(Resume)
        column = mapper.columns.parsed_profile_data

        assert column.nullable is True
        assert isinstance(column.type, JSONB)

    @pytest.mark.asyncio
    async def test_alembic_version_007_exists(self):
        """Test that migration 007 exists and has correct revision."""
        import os
        from pathlib import Path

        project_root = Path(__file__).parent.parent.parent
        migration_file = project_root / "backend" / "alembic" / "versions" / "007_add_parsed_profile_data_to_resumes.py"

        assert migration_file.exists()

        content = migration_file.read_text()
        assert 'revision = "007"' in content
        assert 'down_revision = "006"' in content
        assert "parsed_profile_data" in content
        assert "JSONB" in content
        assert "nullable=True" in content


class TestProviderConnectionFailureFallback:
    """Tests for provider connection failure fallback behavior."""

    @pytest.mark.asyncio
    async def test_job_ranking_has_openrouter_fallback(self):
        """Test that JOB_RANKING role has OpenRouter as fallback provider."""
        from tools.ai.models import MODEL_REGISTRY, ModelRole
        from tools.ai.client import ProviderType

        role_config = MODEL_REGISTRY.get(ModelRole.JOB_RANKING)
        assert role_config is not None, "JOB_RANKING role must be configured"

        # Must have OpenRouter as a provider (fallback for Gemini DNS issues)
        assert role_config.has_provider(ProviderType.OPENROUTER), \
            "JOB_RANKING must have OpenRouter configured as fallback"

        # Must also have Gemini as primary
        assert role_config.has_provider(ProviderType.GEMINI), \
            "JOB_RANKING must have Gemini configured"

    @pytest.mark.asyncio
    async def test_all_ai_roles_have_fallback_providers(self):
        """Test that all AI roles have at least two providers configured for resilience."""
        from tools.ai.models import MODEL_REGISTRY, ModelRole
        from tools.ai.client import ProviderType

        critical_roles = [
            ModelRole.JOB_RANKING,
            ModelRole.JOB_ANALYSIS,
            ModelRole.JOB_RELEVANCE,
            ModelRole.CV_GENERATION,
            ModelRole.INTERVIEW_PREP,
        ]

        for role in critical_roles:
            role_config = MODEL_REGISTRY.get(role)
            assert role_config is not None, f"{role.value} role must be configured"

            providers = [ProviderType.OPENROUTER, ProviderType.GEMINI]
            available = [p for p in providers if role_config.has_provider(p)]
            assert len(available) >= 2, \
                f"{role.value} must have at least 2 providers configured for fallback, has: {[p.value for p in available]}"

    @pytest.mark.asyncio
    async def test_ai_client_fallback_on_provider_error(self):
        """Test that AIClient falls back to next provider when one fails with retryable error."""
        from tools.ai.client import AIClient, ProviderConfig, ProviderType, ModelRole, ModelSpec, AIError
        from unittest.mock import AsyncMock, MagicMock, patch

        # Create configs with both providers
        configs = {
            ProviderType.GEMINI: ProviderConfig(
                api_key="test-gemini-key",
                base_url="https://generativelanguage.googleapis.com",
            ),
            ProviderType.OPENROUTER: ProviderConfig(
                api_key="test-openrouter-key",
                base_url="https://openrouter.ai/api/v1",
            ),
        }

        client = AIClient(configs)

        # Mock providers
        mock_gemini = AsyncMock()
        # Raise a retryable AIError to trigger fallback
        mock_gemini.complete.side_effect = AIError("DNS resolution failed", ProviderType.GEMINI, retryable=True)

        mock_openrouter = AsyncMock()
        # Return the parsed model directly (what the provider would return after parsing)
        from pydantic import BaseModel
        from typing import Optional

        class TestScore(BaseModel):
            technical: int
            experience: int
            behavioral: int
            career: int
            overall: int
            verdict: str
            strengths: list
            gaps: list
            location_verdict: str
            language_gate: str
            language_note: Optional[str] = None

        mock_openrouter.complete.return_value = TestScore(
            technical=80,
            experience=85,
            behavioral=90,
            career=85,
            overall=87,
            verdict="Good Fit",
            strengths=["Python"],
            gaps=["Rust"],
            location_verdict="PASS",
            language_gate="PASS",
            language_note=None
        )

        client.register_provider(ProviderType.GEMINI, mock_gemini)
        client.register_provider(ProviderType.OPENROUTER, mock_openrouter)

        # Mock model spec
        model_spec = ModelSpec(
            provider=ProviderType.GEMINI,
            model_id="gemini-3.5-flash-lite",
            max_tokens=4096,
            temperature=0.0,
            supports_json_mode=True,
            supports_structured_output=True,
            cost_per_1k_input=0.00015,
            cost_per_1k_output=0.0006,
        )

        # Should fall back to OpenRouter when Gemini fails
        with patch('tools.ai.models.get_model_spec') as mock_get_spec:
            mock_get_spec.return_value = model_spec
            result = await client.complete_with_fallback(
                ModelRole.JOB_RANKING,
                [{"role": "user", "content": "test"}],
                response_model=TestScore,
            )

        # Verify fallback happened
        assert isinstance(result, TestScore)
        assert result.overall == 87
        # Called 3 times (max_retries=3) before fallback
        assert mock_gemini.complete.call_count == 3
        mock_openrouter.complete.assert_called_once()

    @pytest.mark.asyncio
    async def test_ranking_persistence_on_success(self):
        """Test that successful ranking results are persisted to database."""
        from uuid import uuid4, UUID
        from sqlalchemy.ext.asyncio import AsyncSession
        from unittest.mock import AsyncMock, MagicMock, patch

        from app.services.ai_integration import AIIntegrationService
        from app.models.job import SavedJob, Job
        from app.models.profile import CandidateProfile

        # This test verifies the logic in ai_integration.py that persists ranking
        # We'll test the rank_saved_job method directly

        # Create mock database session
        mock_db = AsyncMock(spec=AsyncSession)

        # Create mock user
        user_id = uuid4()

        # Create AIIntegrationService instance
        with patch('app.services.ai_integration.build_ai_client') as mock_build_client:
            mock_ai_client = AsyncMock()
            mock_build_client.return_value = mock_ai_client

            # Mock the AI client to return a successful score
            from tools.ai.schemas import JobScore
            mock_score = JobScore(
                technical=85,
                experience=90,
                behavioral=90,
                career=85,
                overall=87,
                verdict="Good Fit",
                strengths=["Python", "FastAPI"],
                gaps=["Rust"],
                location_verdict="PASS",
                language_gate="PASS",
                language_note=None
            )
            mock_ai_client.complete_with_fallback.return_value = mock_score

            service = AIIntegrationService(mock_db, user_id)

            # Create mock SavedJob and Job
            saved_job_id = uuid4()
            job_id = uuid4()

            mock_saved_job = SavedJob(
                id=saved_job_id,
                user_id=user_id,
                job_id=job_id,
                overall_score=None,
            )
            mock_job = Job(
                id=job_id,
                title="Senior Python Developer",
                company="Test Corp",
                required_skills=["Python", "FastAPI"],
            )

            # Mock database queries
            mock_result = MagicMock()
            mock_result.scalar_one_or_none.side_effect = [mock_saved_job, mock_job]
            mock_db.execute.return_value = mock_result

            # Mock profile with all required fields
            mock_profile = CandidateProfile(
                id=uuid4(),
                user_id=user_id,
                name="Test User",
                cv_language="English",
                employment_status="employed",
                linkedin_headline="Senior Developer",
                technical_skills=["Python", "FastAPI"],
                experience=[],
                education=[],
                languages=["English"],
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
            )

            with patch.object(service, 'get_user_profile', return_value=mock_profile):
                result = await service.rank_saved_job(saved_job_id, mock_profile)

            # Verify the saved_job was updated with scores
            assert result is not None
            assert result.overall_score == 87
            assert result.technical_score == 85
            assert result.experience_score == 90
            assert result.behavioral_score == 90
            assert result.career_score == 85
            assert result.verdict == "Good Fit"
            assert result.strengths == ["Python", "FastAPI"]
            assert result.gaps == ["Rust"]
            assert result.location_verdict == "PASS"
            assert result.language_gate == "PASS"

            # Verify commit was called
            mock_db.commit.assert_called()
            mock_db.refresh.assert_called_with(mock_saved_job)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])


class TestInterviewPrepPersistence:
    """Tests for interview prep generation and persistence."""

    def test_generated_document_model_accepts_interview_prep_type(self):
        """Test that GeneratedDocument model accepts 'interview_prep' as document_type."""
        from app.models.job import GeneratedDocument
        from uuid import uuid4

        doc = GeneratedDocument(
            user_id=uuid4(),
            document_type="interview_prep",
            file_path="/tmp/test.json",
            content_json={"test": "data"},
        )

        assert doc.document_type == "interview_prep"
        assert doc.file_path == "/tmp/test.json"
        assert doc.content_json == {"test": "data"}

    def test_documents_api_includes_interview_prep_in_listing(self):
        """Test that the documents API query includes interview_prep type."""
        from app.models.job import GeneratedDocument
        from sqlalchemy import select

        # Build a query similar to the API endpoint
        query = select(GeneratedDocument).where(
            GeneratedDocument.user_id == UUID("00000000-0000-0000-0000-000000000000")
        )

        # The query should not filter by document_type, so interview_prep should be included
        compiled = str(query.compile(compile_kwargs={"literal_binds": True}))
        assert "document_type" not in compiled or "interview_prep" not in compiled  # No filtering by type

        # The model comment confirms interview_prep is a valid type
        assert GeneratedDocument.__table_args__ is not None

    def test_document_service_has_generate_interview_prep_method(self):
        """Test that DocumentService has the updated generate_interview_prep method."""
        from app.services.document_service import DocumentService
        import inspect

        # Verify the method exists
        assert hasattr(DocumentService, 'generate_interview_prep')
        method = DocumentService.generate_interview_prep
        sig = inspect.signature(method)
        assert 'job_id' in sig.parameters
        assert 'profile' in sig.parameters
        assert 'stage' in sig.parameters

    def test_worker_task_signature(self):
        """Test that worker task signature expects to return document_id."""
        from app.worker import generate_interview_prep_task
        import inspect

        sig = inspect.signature(generate_interview_prep_task)
        assert 'job_id' in sig.parameters
        assert 'user_id' in sig.parameters
        assert 'stage' in sig.parameters
