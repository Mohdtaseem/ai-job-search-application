"""Provider Capability Registry.

Manages available ATS providers, their capabilities, and authorization status.
Separates job-board discovery capability from application submission capability.
"""
from enum import Enum
from typing import Optional, Dict, List, Set
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ats_providers import (
    ATSProviderConfig,
    JobProviderMapping,
    ATSProviderType,
    ProviderSubmitMethod,
    ProviderAvailability,
)
from app.models.job import Job
from app.services.ats_detector import detect_ats_provider, ATSDetectionResult


class ProviderCapability(str, Enum):
    """Capabilities a provider may support."""
    JOB_DISCOVERY = "job_discovery"              # Can discover/list jobs
    APPLICATION_SUBMISSION = "application_submission"  # Can submit applications via API
    STATUS_CHECK = "status_check"                # Can check application status
    FILE_UPLOAD = "file_upload"                  # Supports resume/cover letter upload
    CUSTOM_QUESTIONS = "custom_questions"        # Supports custom application questions


@dataclass
class ProviderCapabilityInfo:
    """Information about a provider's capabilities and status."""
    provider_type: ATSProviderType
    display_name: str
    submit_method: ProviderSubmitMethod
    capabilities: Set[ProviderCapability] = field(default_factory=set)
    requires_partnership: bool = True
    is_configured: bool = False
    is_authorized: bool = False
    is_tested: bool = False
    is_active: bool = False
    availability: ProviderAvailability = ProviderAvailability.UNAVAILABLE
    rate_limits: Dict = field(default_factory=dict)
    supported_file_types: List[str] = field(default_factory=list)
    documentation_url: str = ""
    last_validated: Optional[str] = None
    validation_error: Optional[str] = None


class ProviderRegistry:
    """Registry for ATS provider configurations and capabilities."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self._capability_cache: Dict[ATSProviderType, ProviderCapabilityInfo] = {}

    async def load_all_configs(self) -> List[ATSProviderConfig]:
        """Load all provider configurations from database."""
        result = await self.db.execute(select(ATSProviderConfig))
        return list(result.scalars().all())

    async def get_provider_capability(self, provider_type: ATSProviderType) -> ProviderCapabilityInfo:
        """Get capability info for a provider type."""
        # Check cache
        if provider_type in self._capability_cache:
            return self._capability_cache[provider_type]

        # Load from database
        config = await self._get_config(provider_type)
        capability = self._build_capability_info(config)
        self._capability_cache[provider_type] = capability
        return capability

    async def _get_config(self, provider_type: ATSProviderType) -> Optional[ATSProviderConfig]:
        """Get provider config from database."""
        result = await self.db.execute(
            select(ATSProviderConfig).where(ATSProviderConfig.provider_type == provider_type.value)
        )
        return result.scalar_one_or_none()

    def _build_capability_info(self, config: Optional[ATSProviderConfig]) -> ProviderCapabilityInfo:
        """Build capability info from config."""
        if config is None:
            return ProviderCapabilityInfo(
                provider_type=ATSProviderType.UNKNOWN,
                display_name="Unknown",
                submit_method=ProviderSubmitMethod.MANUAL,
                availability=ProviderAvailability.UNAVAILABLE,
            )

        # Determine availability based on config state
        availability = ProviderAvailability.UNAVAILABLE
        if config.is_active:
            if config.our_credentials_encrypted:
                availability = ProviderAvailability.AUTHORIZED
                if config.tos_reviewed_at:
                    availability = ProviderAvailability.TESTED
                else:
                    availability = ProviderAvailability.CONFIGURED
            else:
                availability = ProviderAvailability.CONFIGURED
        elif config.our_credentials_encrypted:
            availability = ProviderAvailability.DETECTED

        # Default capabilities based on provider type
        capabilities = set()
        if config.submit_method == ProviderSubmitMethod.API:
            capabilities.add(ProviderCapability.APPLICATION_SUBMISSION)
            capabilities.add(ProviderCapability.FILE_UPLOAD)
            capabilities.add(ProviderCapability.CUSTOM_QUESTIONS)
            capabilities.add(ProviderCapability.STATUS_CHECK)

        return ProviderCapabilityInfo(
            provider_type=ATSProviderType(config.provider_type),
            display_name=config.display_name,
            submit_method=config.submit_method,
            capabilities=capabilities,
            requires_partnership=config.requires_partnership,
            is_configured=config.our_credentials_encrypted is not None,
            is_authorized=config.is_active and config.our_credentials_encrypted is not None,
            is_tested=config.is_active and config.tos_reviewed_at is not None,
            is_active=config.is_active,
            availability=availability,
            rate_limits=config.rate_limits,
            supported_file_types=config.supported_features.get("file_types", []),
            documentation_url=config.supported_features.get("documentation_url", ""),
        )

    async def get_job_provider_mapping(self, job_id: UUID) -> Optional[JobProviderMapping]:
        """Get the ATS provider mapping for a job."""
        result = await self.db.execute(
            select(JobProviderMapping).where(
                JobProviderMapping.job_id == job_id,
                JobProviderMapping.is_verified == True,
            )
        )
        return result.scalar_one_or_none()

    async def detect_and_map_job(self, job: Job) -> Optional[JobProviderMapping]:
        """Detect ATS provider for a job and create mapping if confident."""
        detection = detect_ats_provider(job.url)

        # Only create mapping if detection is confident enough
        if detection.confidence < 0.8 or detection.provider_type == ATSProviderType.UNKNOWN:
            return None

        # Check if mapping already exists
        existing = await self.db.execute(
            select(JobProviderMapping).where(
                JobProviderMapping.job_id == job.id,
                JobProviderMapping.provider_type == detection.provider_type.value,
            )
        )
        if existing.scalar_one_or_none():
            return None

        # Create new mapping
        mapping = JobProviderMapping(
            job_id=job.id,
            **detection.to_mapping_dict(),
        )
        self.db.add(mapping)
        await self.db.commit()
        await self.db.refresh(mapping)
        return mapping

    async def select_submission_provider(
        self,
        job: Job,
        user_id: UUID
    ) -> tuple[str, str, Optional[str]]:
        """Select the best submission provider for a job.

        Returns:
            (provider_type, submit_method, portal_application_id_prefix)
            Always returns a valid provider_type - falls back to 'manual'
        """
        # 1. Check for verified job-provider mapping
        mapping = await self.get_job_provider_mapping(job.id)

        if mapping:
            capability = await self.get_provider_capability(ATSProviderType(mapping.provider_type))

            # Use API provider only if all conditions met:
            # - Provider supports API submission
            # - Provider is active and authorized
            # - Mapping is verified
            if (capability.submit_method == ProviderSubmitMethod.API
                and capability.availability == ProviderAvailability.ACTIVE
                and mapping.is_verified):
                return (mapping.provider_type, "api", f"{mapping.provider_type}:{mapping.provider_job_id}")

        # 2. Try detection as fallback (but don't create mapping for submission decision)
        detection = detect_ats_provider(job.url)
        if detection.provider_type != ATSProviderType.UNKNOWN:
            capability = await self.get_provider_capability(detection.provider_type)

            if (capability.submit_method == ProviderSubmitMethod.API
                and capability.availability == ProviderAvailability.ACTIVE):
                return (detection.provider_type.value, "api", f"{detection.provider_type.value}:{detection.provider_job_id}")

        # 3. Fallback to manual - ALWAYS available
        return ("manual", "manual", None)

    async def get_all_capabilities(self) -> Dict[ATSProviderType, ProviderCapabilityInfo]:
        """Get capabilities for all known providers."""
        configs = await self.load_all_configs()
        result = {}
        for config in configs:
            capability = self._build_capability_info(config)
            result[capability.provider_type] = capability
        return result

    def invalidate_cache(self, provider_type: Optional[ATSProviderType] = None):
        """Invalidate capability cache."""
        if provider_type:
            self._capability_cache.pop(provider_type, None)
        else:
            self._capability_cache.clear()


# Convenience function for getting registry
def get_provider_registry(db: AsyncSession) -> ProviderRegistry:
    return ProviderRegistry(db)