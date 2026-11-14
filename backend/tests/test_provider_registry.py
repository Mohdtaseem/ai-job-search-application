"""Regression tests for Provider Registry - aligned with actual implementation."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
from datetime import datetime, timezone

from app.services.provider_registry import ProviderRegistry, ProviderCapability, ProviderCapabilityInfo
from app.models.ats_providers import (
    ATSProviderType,
    ATSProviderConfig,
    JobProviderMapping,
    ProviderSubmitMethod,
    ProviderAvailability,
    ATSDetectionResult,
)
from app.models.job import Job


@pytest.fixture
def mock_db():
    """Mock database session."""
    # Use a regular MagicMock for the session to avoid AsyncMock coroutine warnings
    db = MagicMock()
    db.add = MagicMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    db.execute = AsyncMock()
    return db


@pytest.fixture
def mock_user_id():
    """Mock user ID."""
    return uuid4()


@pytest.fixture
def sample_config():
    """Create a sample ATSProviderConfig."""
    return ATSProviderConfig(
        id=uuid4(),
        provider_type=ATSProviderType.GREENHOUSE.value,
        display_name="Greenhouse",
        submit_method=ProviderSubmitMethod.API,
        requires_partnership=True,
        our_credentials_encrypted='{"api_key": "test-key", "api_base_url": "https://api.greenhouse.io"}',
        our_api_base_url="https://api.greenhouse.io",
        supported_features={"file_types": ["pdf", "doc"], "documentation_url": "https://developers.greenhouse.io"},
        rate_limits={"daily": 1000, "per_minute": 60},
        is_active=True,
        tos_reviewed_at=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )


class TestProviderRegistryInitialization:
    """Tests for provider registry initialization."""

    def test_registry_requires_db_session(self, mock_db):
        """Test that registry requires a database session."""
        registry = ProviderRegistry(mock_db)
        assert registry.db == mock_db
        assert registry._capability_cache == {}

    def test_registry_has_cache(self, mock_db):
        """Test that registry has a capability cache."""
        registry = ProviderRegistry(mock_db)
        assert hasattr(registry, '_capability_cache')
        assert isinstance(registry._capability_cache, dict)


class TestProviderCapabilityInfo:
    """Tests for ProviderCapabilityInfo dataclass."""

    def test_provider_capability_info_creation(self):
        """Test creating ProviderCapabilityInfo."""
        info = ProviderCapabilityInfo(
            provider_type=ATSProviderType.GREENHOUSE,
            display_name="Greenhouse",
            submit_method=ProviderSubmitMethod.API,
            capabilities={ProviderCapability.APPLICATION_SUBMISSION, ProviderCapability.FILE_UPLOAD},
            requires_partnership=True,
            is_configured=True,
            is_authorized=True,
            is_tested=True,
            is_active=True,
            availability=ProviderAvailability.ACTIVE,
            rate_limits={"daily": 1000},
            supported_file_types=["pdf"],
            documentation_url="https://docs.example.com",
        )

        assert info.provider_type == ATSProviderType.GREENHOUSE
        assert info.display_name == "Greenhouse"
        assert info.submit_method == ProviderSubmitMethod.API
        assert ProviderCapability.APPLICATION_SUBMISSION in info.capabilities
        assert info.availability == ProviderAvailability.ACTIVE


class TestProviderRegistryLoadConfigs:
    """Tests for loading provider configurations."""

    @pytest.mark.asyncio
    async def test_load_all_configs(self, mock_db, sample_config):
        """Test loading all provider configurations."""
        registry = ProviderRegistry(mock_db)

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [sample_config]
        mock_db.execute.return_value = mock_result

        configs = await registry.load_all_configs()

        assert len(configs) == 1
        assert configs[0] == sample_config
        mock_db.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_load_all_configs_empty(self, mock_db):
        """Test loading configs when none exist."""
        registry = ProviderRegistry(mock_db)

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_db.execute.return_value = mock_result

        configs = await registry.load_all_configs()

        assert configs == []


class TestProviderRegistryGetCapability:
    """Tests for getting provider capability."""

    @pytest.mark.asyncio
    async def test_get_provider_capability_cached(self, mock_db, sample_config):
        """Test that capability is cached after first load."""
        registry = ProviderRegistry(mock_db)

        # Manually populate cache
        cached_info = ProviderCapabilityInfo(
            provider_type=ATSProviderType.GREENHOUSE,
            display_name="Cached Greenhouse",
            submit_method=ProviderSubmitMethod.API,
        )
        registry._capability_cache[ATSProviderType.GREENHOUSE] = cached_info

        # Should return cached value without DB call
        capability = await registry.get_provider_capability(ATSProviderType.GREENHOUSE)

        assert capability == cached_info
        mock_db.execute.assert_not_called()

    @pytest.mark.asyncio
    async def test_get_provider_capability_loads_from_db(self, mock_db, sample_config):
        """Test loading capability from database."""
        registry = ProviderRegistry(mock_db)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_config
        mock_db.execute.return_value = mock_result

        capability = await registry.get_provider_capability(ATSProviderType.GREENHOUSE)

        assert capability.provider_type == ATSProviderType.GREENHOUSE
        assert capability.display_name == "Greenhouse"
        assert capability.submit_method == ProviderSubmitMethod.API
        assert capability.availability == ProviderAvailability.TESTED  # is_active=True + tos_reviewed_at
        assert capability.is_configured is True
        assert capability.is_authorized is True
        assert capability.is_tested is True
        assert capability.is_active is True
        mock_db.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_provider_capability_not_configured(self, mock_db):
        """Test capability when provider not configured."""
        registry = ProviderRegistry(mock_db)

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        capability = await registry.get_provider_capability(ATSProviderType.GREENHOUSE)

        assert capability.provider_type == ATSProviderType.UNKNOWN
        assert capability.display_name == "Unknown"
        assert capability.submit_method == ProviderSubmitMethod.MANUAL
        assert capability.availability == ProviderAvailability.UNAVAILABLE

    @pytest.mark.asyncio
    async def test_get_provider_capability_inactive(self, mock_db, sample_config):
        """Test capability when provider config is inactive but has credentials."""
        registry = ProviderRegistry(mock_db)
        sample_config.is_active = False
        sample_config.our_credentials_encrypted = '{"api_key": "test"}'  # Has credentials

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_config
        mock_db.execute.return_value = mock_result

        capability = await registry.get_provider_capability(ATSProviderType.GREENHOUSE)

        # When inactive but has credentials -> DETECTED
        assert capability.availability == ProviderAvailability.DETECTED

    @pytest.mark.asyncio
    async def test_get_provider_capability_configured_no_creds(self, mock_db, sample_config):
        """Test capability when provider configured but no credentials."""
        registry = ProviderRegistry(mock_db)
        sample_config.our_credentials_encrypted = None

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_config
        mock_db.execute.return_value = mock_result

        capability = await registry.get_provider_capability(ATSProviderType.GREENHOUSE)

        assert capability.availability == ProviderAvailability.CONFIGURED

    @pytest.mark.asyncio
    async def test_get_provider_capability_detected(self, mock_db, sample_config):
        """Test capability when credentials exist but not active."""
        registry = ProviderRegistry(mock_db)
        sample_config.is_active = False
        sample_config.our_credentials_encrypted = '{"api_key": "test"}'

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = sample_config
        mock_db.execute.return_value = mock_result

        capability = await registry.get_provider_capability(ATSProviderType.GREENHOUSE)

        assert capability.availability == ProviderAvailability.DETECTED


class TestProviderRegistryJobProviderMapping:
    """Tests for job provider mapping."""

    @pytest.mark.asyncio
    async def test_get_job_provider_mapping_found(self, mock_db):
        """Test getting existing job-provider mapping."""
        registry = ProviderRegistry(mock_db)
        job_id = uuid4()
        mapping = JobProviderMapping(
            id=uuid4(),
            job_id=job_id,
            provider_type=ATSProviderType.GREENHOUSE.value,
            provider_job_id="12345",
            board_token="testcorp",
            detection_confidence=0.95,
            detection_reason="Matched pattern",
            is_verified=True,
        )

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mapping
        mock_db.execute.return_value = mock_result

        result = await registry.get_job_provider_mapping(job_id)

        assert result == mapping
        assert result.is_verified is True
        mock_db.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_job_provider_mapping_not_found(self, mock_db):
        """Test getting mapping when none exists."""
        registry = ProviderRegistry(mock_db)
        job_id = uuid4()

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        result = await registry.get_job_provider_mapping(job_id)

        assert result is None

    @pytest.mark.asyncio
    async def test_detect_and_map_job_creates_mapping(self, mock_db):
        """Test detecting and mapping a job."""
        registry = ProviderRegistry(mock_db)
        job = Job(
            id=uuid4(),
            url="https://boards.greenhouse.io/testcorp/jobs/12345",
            title="Test Job",
            company="Test Corp",
            location="Remote",
            portal="greenhouse",
            description="Test description",
            required_skills=[],
        )

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None  # No existing mapping
        mock_db.execute.return_value = mock_result
        mock_db.commit = AsyncMock()
        mock_db.refresh = AsyncMock()

        result = await registry.detect_and_map_job(job)

        assert result is not None
        assert result.job_id == job.id
        assert result.provider_type == ATSProviderType.GREENHOUSE.value
        assert result.provider_job_id == "12345"
        assert result.board_token == "testcorp"
        assert result.detection_confidence == 0.95
        mock_db.add.assert_called_once()
        mock_db.commit.assert_awaited_once()
        mock_db.refresh.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_detect_and_map_job_low_confidence(self, mock_db):
        """Test that low confidence detection doesn't create mapping."""
        registry = ProviderRegistry(mock_db)
        job = Job(
            id=uuid4(),
            url="https://example.com/jobs/unknown",
            title="Test Job",
            company="Test Corp",
            location="Remote",
            portal="unknown",
            description="Test description",
            required_skills=[],
        )

        result = await registry.detect_and_map_job(job)

        assert result is None
        mock_db.add.assert_not_called()

    @pytest.mark.asyncio
    async def test_detect_and_map_job_already_exists(self, mock_db):
        """Test that existing mapping is not duplicated."""
        registry = ProviderRegistry(mock_db)
        job = Job(
            id=uuid4(),
            url="https://boards.greenhouse.io/testcorp/jobs/12345",
            title="Test Job",
            company="Test Corp",
            location="Remote",
            portal="greenhouse",
            description="Test description",
            required_skills=[],
        )

        existing_mapping = JobProviderMapping(
            id=uuid4(),
            job_id=job.id,
            provider_type=ATSProviderType.GREENHOUSE.value,
            provider_job_id="12345",
            board_token="testcorp",
            detection_confidence=0.95,
        )

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = existing_mapping
        mock_db.execute.return_value = mock_result

        result = await registry.detect_and_map_job(job)

        assert result is None
        mock_db.add.assert_not_called()


class TestProviderRegistrySelectSubmissionProvider:
    """Tests for selecting submission provider for a job."""

    @pytest.mark.asyncio
    async def test_select_submission_provider_verified_mapping_active(self, mock_db, sample_config):
        """Test selecting provider from verified mapping with active provider."""
        registry = ProviderRegistry(mock_db)
        job = Job(
            id=uuid4(),
            url="https://boards.greenhouse.io/testcorp/jobs/12345",
            title="Test Job",
            company="Test Corp",
            location="Remote",
            portal="greenhouse",
            description="Test",
            required_skills=[],
        )

        mapping = JobProviderMapping(
            id=uuid4(),
            job_id=job.id,
            provider_type=ATSProviderType.GREENHOUSE.value,
            provider_job_id="12345",
            board_token="testcorp",
            detection_confidence=0.95,
            is_verified=True,
        )

        # Mock get_job_provider_mapping
        mock_mapping_result = MagicMock()
        mock_mapping_result.scalar_one_or_none.return_value = mapping

        # Mock get_provider_capability
        capability = ProviderCapabilityInfo(
            provider_type=ATSProviderType.GREENHOUSE,
            display_name="Greenhouse",
            submit_method=ProviderSubmitMethod.API,
            capabilities={ProviderCapability.APPLICATION_SUBMISSION},
            availability=ProviderAvailability.ACTIVE,
            is_configured=True,
            is_authorized=True,
            is_tested=True,
            is_active=True,
        )

        call_count = [0]
        async def mock_get_capability(provider_type):
            call_count[0] += 1
            return capability

        with patch.object(registry, 'get_job_provider_mapping') as mock_get_mapping:
            mock_get_mapping.return_value = mapping
            with patch.object(registry, 'get_provider_capability', side_effect=mock_get_capability):
                provider_type, submit_method, prefix = await registry.select_submission_provider(job, uuid4())

        assert provider_type == ATSProviderType.GREENHOUSE.value
        assert submit_method == "api"
        assert prefix == "greenhouse:12345"

    @pytest.mark.asyncio
    async def test_select_submission_provider_fallback_detection(self, mock_db, sample_config):
        """Test selecting provider from detection fallback."""
        registry = ProviderRegistry(mock_db)
        job = Job(
            id=uuid4(),
            url="https://boards.greenhouse.io/testcorp/jobs/12345",
            title="Test Job",
            company="Test Corp",
            location="Remote",
            portal="greenhouse",
            description="Test",
            required_skills=[],
        )

        # No verified mapping
        with patch.object(registry, 'get_job_provider_mapping') as mock_get_mapping:
            mock_get_mapping.return_value = None

            capability = ProviderCapabilityInfo(
                provider_type=ATSProviderType.GREENHOUSE,
                display_name="Greenhouse",
                submit_method=ProviderSubmitMethod.API,
                capabilities={ProviderCapability.APPLICATION_SUBMISSION},
                availability=ProviderAvailability.ACTIVE,
            )

            with patch.object(registry, 'get_provider_capability', return_value=capability):
                provider_type, submit_method, prefix = await registry.select_submission_provider(job, uuid4())

        assert provider_type == ATSProviderType.GREENHOUSE.value
        assert submit_method == "api"
        assert prefix == "greenhouse:12345"

    @pytest.mark.asyncio
    async def test_select_submission_provider_fallback_manual(self, mock_db):
        """Test fallback to manual when no API provider available."""
        registry = ProviderRegistry(mock_db)
        job = Job(
            id=uuid4(),
            url="https://example.com/jobs/unknown",
            title="Test Job",
            company="Test Corp",
            location="Remote",
            portal="unknown",
            description="Test",
            required_skills=[],
        )

        with patch.object(registry, 'get_job_provider_mapping') as mock_get_mapping:
            mock_get_mapping.return_value = None

            capability = ProviderCapabilityInfo(
                provider_type=ATSProviderType.UNKNOWN,
                display_name="Unknown",
                submit_method=ProviderSubmitMethod.MANUAL,
                availability=ProviderAvailability.UNAVAILABLE,
            )

            with patch.object(registry, 'get_provider_capability', return_value=capability):
                provider_type, submit_method, prefix = await registry.select_submission_provider(job, uuid4())

        assert provider_type == "manual"
        assert submit_method == "manual"
        assert prefix is None


class TestProviderRegistryGetAllCapabilities:
    """Tests for getting all provider capabilities."""

    @pytest.mark.asyncio
    async def test_get_all_capabilities(self, mock_db, sample_config):
        """Test getting capabilities for all providers."""
        registry = ProviderRegistry(mock_db)

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [sample_config]
        mock_db.execute.return_value = mock_result

        capabilities = await registry.get_all_capabilities()

        assert ATSProviderType.GREENHOUSE in capabilities
        assert capabilities[ATSProviderType.GREENHOUSE].provider_type == ATSProviderType.GREENHOUSE
        assert capabilities[ATSProviderType.GREENHOUSE].availability == ProviderAvailability.TESTED


class TestProviderRegistryInvalidateCache:
    """Tests for cache invalidation."""

    def test_invalidate_cache_specific(self, mock_db):
        """Test invalidating cache for specific provider."""
        registry = ProviderRegistry(mock_db)
        registry._capability_cache[ATSProviderType.GREENHOUSE] = "cached"
        registry._capability_cache[ATSProviderType.ASHBY] = "cached"

        registry.invalidate_cache(ATSProviderType.GREENHOUSE)

        assert ATSProviderType.GREENHOUSE not in registry._capability_cache
        assert ATSProviderType.ASHBY in registry._capability_cache

    def test_invalidate_cache_all(self, mock_db):
        """Test invalidating all cache."""
        registry = ProviderRegistry(mock_db)
        registry._capability_cache[ATSProviderType.GREENHOUSE] = "cached"
        registry._capability_cache[ATSProviderType.ASHBY] = "cached"

        registry.invalidate_cache()

        assert registry._capability_cache == {}


class TestProviderRegistryConvenienceFunction:
    """Tests for get_provider_registry convenience function."""

    def test_get_provider_registry_returns_instance(self, mock_db):
        """Test that convenience function returns ProviderRegistry instance."""
        from app.services.provider_registry import get_provider_registry

        registry = get_provider_registry(mock_db)

        assert isinstance(registry, ProviderRegistry)
        assert registry.db == mock_db


class TestProviderCapabilityEnum:
    """Tests for ProviderCapability enum."""

    def test_provider_capability_values(self):
        """Test that all expected capability values exist."""
        assert ProviderCapability.JOB_DISCOVERY.value == "job_discovery"
        assert ProviderCapability.APPLICATION_SUBMISSION.value == "application_submission"
        assert ProviderCapability.STATUS_CHECK.value == "status_check"
        assert ProviderCapability.FILE_UPLOAD.value == "file_upload"
        assert ProviderCapability.CUSTOM_QUESTIONS.value == "custom_questions"


class TestATSDetectionResult:
    """Tests for ATSDetectionResult."""

    def test_to_mapping_dict(self):
        """Test converting detection result to mapping dict."""
        detection = ATSDetectionResult(
            provider_type=ATSProviderType.GREENHOUSE,
            provider_job_id="12345",
            board_token="testcorp",
            company_slug=None,
            confidence=0.95,
            reason="Matched pattern",
            submit_method=ProviderSubmitMethod.API,
        )

        mapping_dict = detection.to_mapping_dict()

        assert mapping_dict["provider_type"] == "greenhouse"
        assert mapping_dict["provider_job_id"] == "12345"
        assert mapping_dict["board_token"] == "testcorp"
        assert mapping_dict["company_slug"] is None
        assert mapping_dict["detection_confidence"] == 0.95
        assert mapping_dict["detection_reason"] == "Matched pattern"
        assert mapping_dict["is_verified"] is False

    def test_is_submittable_via_api_true(self):
        """Test is_submittable_via_api returns True for valid API submission."""
        detection = ATSDetectionResult(
            provider_type=ATSProviderType.GREENHOUSE,
            provider_job_id="12345",
            confidence=0.95,
            submit_method=ProviderSubmitMethod.API,
        )

        assert detection.is_submittable_via_api() is True

    def test_is_submittable_via_api_false_low_confidence(self):
        """Test is_submittable_via_api returns False for low confidence."""
        detection = ATSDetectionResult(
            provider_type=ATSProviderType.GREENHOUSE,
            provider_job_id="12345",
            confidence=0.7,  # Below 0.8 threshold
            submit_method=ProviderSubmitMethod.API,
        )

        assert detection.is_submittable_via_api() is False

    def test_is_submittable_via_api_false_no_job_id(self):
        """Test is_submittable_via_api returns False when no job ID."""
        detection = ATSDetectionResult(
            provider_type=ATSProviderType.GREENHOUSE,
            provider_job_id=None,
            confidence=0.95,
            submit_method=ProviderSubmitMethod.API,
        )

        assert detection.is_submittable_via_api() is False

    def test_is_submittable_via_api_false_manual_method(self):
        """Test is_submittable_via_api returns False for manual method."""
        detection = ATSDetectionResult(
            provider_type=ATSProviderType.LEVER,
            provider_job_id="12345",
            confidence=0.95,
            submit_method=ProviderSubmitMethod.MANUAL,
        )

        assert detection.is_submittable_via_api() is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])