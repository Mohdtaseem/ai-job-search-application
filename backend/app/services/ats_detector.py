"""ATS Provider Detection Service.

Detects ATS provider from job URLs and extracts provider-specific identifiers.
Does NOT determine API submission capability - only identifies the ATS platform.
"""
import re
from urllib.parse import urlparse
from typing import Optional
from dataclasses import dataclass

from app.models.ats_providers import (
    ATSProviderType,
    ATSDetectionResult,
    ProviderSubmitMethod,
)


# Known ATS URL patterns
GREENHOUSE_PATTERNS = [
    # boards.greenhouse.io/{board_token}/jobs/{job_id} - HIGH CONFIDENCE (standard)
    (r"boards\.greenhouse\.io/([^/]+)/jobs/([^/?#]+)", 0.95),
    # app.greenhouse.io/{board_token}/jobs/{job_id} (older format) - HIGH CONFIDENCE
    (r"app\.greenhouse\.io/([^/]+)/jobs/([^/?#]+)", 0.95),
    # Custom career pages using Greenhouse - LOWER CONFIDENCE (requires verification)
    (r"careers\.([^/]+)\.com/jobs/([^/?#]+)", 0.5),
]

LEVER_PATTERNS = [
    # jobs.lever.co/{company}/{job_id} - HIGH CONFIDENCE (standard)
    (r"jobs\.lever\.co/([^/]+)/([^/?#]+)", 0.9),
    # {company}.lever.co/{job_id} - MEDIUM CONFIDENCE (subdomain format)
    (r"([^/]+)\.lever\.co/([^/?#]+)", 0.6),
    # Lever hosted application pages - MEDIUM CONFIDENCE
    (r"lever\.co/([^/]+)/([^/?#]+)", 0.6),
]

ASHBY_PATTERNS = [
    # jobs.ashbyhq.com/{company}/{job_id} - HIGH CONFIDENCE (standard)
    (r"jobs\.ashbyhq\.com/([^/]+)/([^/?#]+)", 0.9),
    # {company}.ashbyhq.com/{job_id} - MEDIUM CONFIDENCE (subdomain format)
    (r"([^/]+)\.ashbyhq\.com/([^/?#]+)", 0.6),
    # Custom career domains - LOWER CONFIDENCE (requires verification)
    (r"careers\.([^/]+)\.com/([^/?#]+)", 0.5),
]

WORKDAY_PATTERNS = [
    # {company}.workdayjobs.com/.../{job_id} - capture last path segment - HIGH CONFIDENCE
    (r"([^/]+)\.workdayjobs\.com/.*/([^/?#]+)$", 0.9),
    # {company}.myworkdayjobs.com/.../{job_id} - capture last path segment - HIGH CONFIDENCE
    (r"([^/]+)\.myworkdayjobs\.com/.*/([^/?#]+)$", 0.9),
]

ICIMS_PATTERNS = [
    # careers-{company}.icims.com/jobs/{job_id} - HIGH CONFIDENCE
    (r"careers-([^/]+)\.icims\.com/jobs/([^/?#]+)", 0.9),
    # {company}.icims.com/jobs/{job_id} - HIGH CONFIDENCE
    (r"([^/]+)\.icims\.com/jobs/([^/?#]+)", 0.9),
]

SMARTRECRUITERS_PATTERNS = [
    # careers.smartrecruiters.com/{company}/{job_id} - HIGH CONFIDENCE
    (r"careers\.smartrecruiters\.com/([^/]+)/([^/?#]+)", 0.9),
    # {company}.smartrecruiters.com/{job_id} - HIGH CONFIDENCE
    (r"([^/]+)\.smartrecruiters\.com/([^/?#]+)", 0.9),
]


@dataclass
class DetectionPattern:
    """Pattern for detecting an ATS provider."""
    provider_type: ATSProviderType
    patterns: list[tuple[str, float]]  # (pattern_string, confidence)
    submit_method: ProviderSubmitMethod
    requires_partnership: bool


# Ordered by specificity - more specific patterns first
# SmartRecruiters must come before Ashby because Ashby's generic "careers.*.com" pattern
# would match SmartRecruiters URLs (careers.smartrecruiters.com/...)
DETECTION_PATTERNS = [
    DetectionPattern(
        provider_type=ATSProviderType.GREENHOUSE,
        patterns=GREENHOUSE_PATTERNS,
        submit_method=ProviderSubmitMethod.API,  # Has Job Board API
        requires_partnership=True,
    ),
    DetectionPattern(
        provider_type=ATSProviderType.LEVER,
        patterns=LEVER_PATTERNS,
        submit_method=ProviderSubmitMethod.MANUAL,  # No public job board API
        requires_partnership=False,
    ),
    DetectionPattern(
        provider_type=ATSProviderType.SMARTRECRUITERS,
        patterns=SMARTRECRUITERS_PATTERNS,
        submit_method=ProviderSubmitMethod.MANUAL,  # No public job board API
        requires_partnership=False,
    ),
    DetectionPattern(
        provider_type=ATSProviderType.ASHBY,
        patterns=ASHBY_PATTERNS,
        submit_method=ProviderSubmitMethod.API,  # Has applicationForm.submit
        requires_partnership=True,
    ),
    DetectionPattern(
        provider_type=ATSProviderType.WORKDAY,
        patterns=WORKDAY_PATTERNS,
        submit_method=ProviderSubmitMethod.MANUAL,  # No public job board API
        requires_partnership=False,
    ),
    DetectionPattern(
        provider_type=ATSProviderType.ICIMS,
        patterns=ICIMS_PATTERNS,
        submit_method=ProviderSubmitMethod.MANUAL,  # No public job board API
        requires_partnership=False,
    ),
]


class ATSDetector:
    """Service for detecting ATS provider from job URLs."""

    def __init__(self):
        # Compile patterns for performance
        self._compiled_patterns = []
        for dp in DETECTION_PATTERNS:
            for pattern_str, confidence in dp.patterns:
                self._compiled_patterns.append((
                    re.compile(pattern_str, re.IGNORECASE),
                    dp.provider_type,
                    dp.submit_method,
                    dp.requires_partnership,
                    confidence,
                ))

    def detect(self, job_url: str) -> ATSDetectionResult:
        """Detect ATS provider from job URL.

        Returns ATSDetectionResult with provider type, identifiers, confidence, and reason.
        Does NOT claim API submission capability - only identifies the platform.
        """
        if not job_url:
            return ATSDetectionResult(
                provider_type=ATSProviderType.UNKNOWN,
                confidence=0.0,
                reason="Empty URL",
            )

        # Normalize URL
        parsed = urlparse(job_url)
        if not parsed.netloc:
            return ATSDetectionResult(
                provider_type=ATSProviderType.UNKNOWN,
                confidence=0.0,
                reason="Invalid URL format",
            )

        # Try each pattern
        for pattern, provider_type, submit_method, requires_partnership, confidence in self._compiled_patterns:
            match = pattern.search(job_url)
            if match:
                groups = match.groups()
                if len(groups) >= 2:
                    # Most patterns: (company/board_token, job_id)
                    identifier1 = groups[0]
                    job_id = groups[1]

                    # Determine which is board_token vs company_slug based on provider
                    if provider_type == ATSProviderType.GREENHOUSE:
                        # Greenhouse: (board_token, job_id)
                        return ATSDetectionResult(
                            provider_type=provider_type,
                            provider_job_id=job_id,
                            board_token=identifier1,
                            company_slug=None,
                            confidence=confidence,
                            reason=f"Matched Greenhouse URL pattern: {pattern.pattern}",
                            submit_method=submit_method,
                        )
                    elif provider_type in (ATSProviderType.LEVER, ATSProviderType.ASHBY,
                                           ATSProviderType.WORKDAY, ATSProviderType.ICIMS,
                                           ATSProviderType.SMARTRECRUITERS):
                        # These: (company_slug, job_id)
                        return ATSDetectionResult(
                            provider_type=provider_type,
                            provider_job_id=job_id,
                            board_token=None,
                            company_slug=identifier1,
                            confidence=confidence,
                            reason=f"Matched {provider_type.value} URL pattern: {pattern.pattern}",
                            submit_method=submit_method,
                        )

                # Single group fallback
                elif len(groups) == 1:
                    return ATSDetectionResult(
                        provider_type=provider_type,
                        provider_job_id=groups[0],
                        confidence=confidence,
                        reason=f"Matched {provider_type.value} URL pattern (single group): {pattern.pattern}",
                        submit_method=submit_method,
                    )

        # Check for known ATS domains without specific path match
        domain_result = self._detect_by_domain(parsed.netloc)
        if domain_result:
            return domain_result

        return ATSDetectionResult(
            provider_type=ATSProviderType.UNKNOWN,
            confidence=0.0,
            reason=f"No known ATS pattern matched for domain: {parsed.netloc}",
        )

    def _detect_by_domain(self, netloc: str) -> Optional[ATSDetectionResult]:
        """Fallback detection by domain name."""
        netloc_lower = netloc.lower()

        if "greenhouse.io" in netloc_lower:
            return ATSDetectionResult(
                provider_type=ATSProviderType.GREENHOUSE,
                confidence=0.5,
                reason=f"Greenhouse domain detected: {netloc}",
                submit_method=ProviderSubmitMethod.API,
            )
        elif "lever.co" in netloc_lower:
            return ATSDetectionResult(
                provider_type=ATSProviderType.LEVER,
                confidence=0.5,
                reason=f"Lever domain detected: {netloc}",
                submit_method=ProviderSubmitMethod.MANUAL,
            )
        elif "ashbyhq.com" in netloc_lower:
            return ATSDetectionResult(
                provider_type=ATSProviderType.ASHBY,
                confidence=0.5,
                reason=f"Ashby domain detected: {netloc}",
                submit_method=ProviderSubmitMethod.API,
            )
        elif "workdayjobs.com" in netloc_lower or "myworkdayjobs.com" in netloc_lower:
            return ATSDetectionResult(
                provider_type=ATSProviderType.WORKDAY,
                confidence=0.5,
                reason=f"Workday domain detected: {netloc}",
                submit_method=ProviderSubmitMethod.MANUAL,
            )
        elif "icims.com" in netloc_lower:
            return ATSDetectionResult(
                provider_type=ATSProviderType.ICIMS,
                confidence=0.5,
                reason=f"iCIMS domain detected: {netloc}",
                submit_method=ProviderSubmitMethod.MANUAL,
            )
        elif "smartrecruiters.com" in netloc_lower:
            return ATSDetectionResult(
                provider_type=ATSProviderType.SMARTRECRUITERS,
                confidence=0.5,
                reason=f"SmartRecruiters domain detected: {netloc}",
                submit_method=ProviderSubmitMethod.MANUAL,
            )

        return None


# Global detector instance
ats_detector = ATSDetector()


def detect_ats_provider(job_url: str) -> ATSDetectionResult:
    """Convenience function for ATS detection."""
    return ats_detector.detect(job_url)