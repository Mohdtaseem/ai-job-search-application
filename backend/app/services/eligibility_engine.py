"""Eligibility Engine for Auto-Apply system.

Checks if a candidate meets the mandatory requirements for a job.
Never invents missing candidate information - only uses what's in the profile.
"""
import logging
import re
from dataclasses import dataclass, field
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job import Job
from app.models.profile import CandidateProfile
from app.models.auto_apply import UserAutoApplySettings

logger = logging.getLogger("services.eligibility_engine")


@dataclass
class EligibilityResult:
    """Result of eligibility check."""
    passed: bool
    reasons: list[str] = field(default_factory=list)
    details: dict = field(default_factory=dict)

    def add_reason(self, reason: str, detail_key: str = None, detail_value: any = None):
        """Add a failure reason with optional detail."""
        self.reasons.append(reason)
        self.passed = False
        if detail_key:
            self.details[detail_key] = detail_value

    def to_dict(self) -> dict:
        return {
            "passed": self.passed,
            "reasons": self.reasons,
            "details": self.details,
        }


class EligibilityEngine:
    """Engine for checking candidate eligibility against job requirements."""

    def __init__(self, db: AsyncSession, user_id: UUID):
        self.db = db
        self.user_id = user_id

    async def check_eligibility(
        self,
        job: Job,
        profile: CandidateProfile,
        settings: UserAutoApplySettings,
    ) -> EligibilityResult:
        """Run all eligibility checks for a job against user profile and settings.

        Returns EligibilityResult with passed=True only if ALL checks pass.
        """
        result = EligibilityResult(passed=True)

        # Get job analysis data (may need to analyze first)
        if not job.required_skills:
            from app.services.ai_integration import AIIntegrationService
            ai_integration = AIIntegrationService(self.db, self.user_id)
            try:
                await ai_integration.analyze_job(job)
            except Exception as e:
                logger.warning(f"Could not analyze job {job.id}: {e}")

        # Run all eligibility checks
        await self._check_skills(job, profile, result)
        await self._check_experience(job, profile, result)
        await self._check_education(job, profile, result)
        await self._check_location(job, profile, settings, result)
        await self._check_employment_type(job, profile, settings, result)
        await self._check_visa_sponsorship(job, settings, result)
        await self._check_excluded_keywords(job, settings, result)
        await self._check_excluded_companies(job, settings, result)
        await self._check_excluded_portals(job, settings, result)
        await self._check_languages(job, profile, result)
        await self._check_remote_policy(job, profile, result)

        logger.info(
            f"Eligibility check for job {job.id} (user {self.user_id}): "
            f"passed={result.passed}, reasons={result.reasons}"
        )

        return result

    async def _check_skills(self, job: Job, profile: CandidateProfile, result: EligibilityResult):
        """Check if candidate has required skills."""
        required_skills = job.required_skills or []
        if not required_skills:
            return  # No required skills specified

        candidate_skills = [s.lower() for s in (profile.technical_skills or [])]
        missing_skills = []

        for skill in required_skills:
            skill_lower = skill.lower()
            # Check for exact match or partial match
            matched = any(
                skill_lower in cs or cs in skill_lower
                for cs in candidate_skills
            )
            if not matched:
                missing_skills.append(skill)

        if missing_skills:
            result.add_reason(
                f"Missing required skills: {', '.join(missing_skills)}",
                "missing_skills",
                missing_skills
            )
        else:
            result.details["skills_match"] = "all_required_skills_met"

    async def _check_experience(self, job: Job, profile: CandidateProfile, result: EligibilityResult):
        """Check if candidate meets experience requirements."""
        required_years = job.experience_years
        if required_years is None:
            return  # No experience requirement specified

        # Calculate candidate's total years of experience
        candidate_years = self._calculate_total_experience_years(profile)

        if candidate_years is None:
            result.add_reason(
                "Cannot determine candidate's years of experience (no valid experience entries)",
                "experience_unknown",
                True
            )
            return

        if candidate_years < required_years:
            result.add_reason(
                f"Insufficient experience: {candidate_years} years (requires {required_years})",
                "experience_shortfall",
                {"candidate_years": candidate_years, "required_years": required_years}
            )
        else:
            result.details["experience_match"] = {
                "candidate_years": candidate_years,
                "required_years": required_years
            }

    def _calculate_total_experience_years(self, profile: CandidateProfile) -> Optional[int]:
        """Calculate total years of experience from profile."""
        from datetime import datetime
        import dateutil.parser

        if not profile.experience:
            return None

        total_months = 0
        current_year = datetime.now().year

        for exp in profile.experience:
            try:
                start_str = exp.get("start_date", "").strip()
                end_str = exp.get("end_date", "").strip().lower()

                if not start_str:
                    continue

                # Parse start date
                start_year = self._parse_year(start_str)
                if not start_year:
                    continue

                # Parse end date
                if end_str in ("present", "current", "now", ""):
                    end_year = current_year
                else:
                    end_year = self._parse_year(end_str)
                    if not end_year:
                        continue

                months = (end_year - start_year) * 12
                if months > 0:
                    total_months += months

            except Exception:
                continue

        if total_months == 0:
            return None

        return total_months // 12

    def _parse_year(self, date_str: str) -> Optional[int]:
        """Parse year from various date formats."""
        # Try YYYY-MM format
        match = re.match(r'^(\d{4})', date_str)
        if match:
            return int(match.group(1))
        return None

    async def _check_education(self, job: Job, profile: CandidateProfile, result: EligibilityResult):
        """Check if candidate meets education requirements."""
        required_level = job.education_level
        if not required_level:
            return  # No education requirement specified

        # Education level hierarchy
        level_hierarchy = {
            "high school": 1,
            "associate": 2,
            "bachelor": 3,
            "bachelor's": 3,
            "master": 4,
            "master's": 4,
            "phd": 5,
            "doctorate": 5,
        }

        required_level_lower = required_level.lower()
        required_score = level_hierarchy.get(required_level_lower, 3)  # Default to bachelor

        # Find highest education level in profile
        candidate_score = 0
        for edu in (profile.education or []):
            degree = (edu.get("degree", "") or "").lower()
            for level, score in level_hierarchy.items():
                if level in degree:
                    candidate_score = max(candidate_score, score)

        if candidate_score == 0:
            result.add_reason(
                f"Cannot determine education level (no recognized degree found, requires {required_level})",
                "education_unknown",
                {"required": required_level}
            )
        elif candidate_score < required_score:
            result.add_reason(
                f"Education level insufficient: highest degree corresponds to {candidate_score} (requires {required_level})",
                "education_insufficient",
                {"candidate_score": candidate_score, "required_score": required_score}
            )
        else:
            result.details["education_match"] = {
                "candidate_score": candidate_score,
                "required_score": required_score
            }

    async def _check_location(self, job: Job, profile: CandidateProfile, settings: UserAutoApplySettings, result: EligibilityResult):
        """Check location compatibility."""
        if not settings.require_location_match:
            return

        job_location = (job.location or "").lower()
        candidate_location = (profile.location or "").lower()

        if not job_location or not candidate_location:
            # If either location is unknown, we can't verify - allow but log
            result.details["location_check"] = "insufficient_data"
            return

        # Check for remote policy
        remote_policy = (job.remote_policy or "").lower()
        if remote_policy in ("remote", "fully remote", "work from home"):
            result.details["location_match"] = "remote_job"
            return

        if remote_policy == "hybrid":
            result.details["location_match"] = "hybrid"
            return

        # For onsite, check if locations are compatible
        # Simple check: same country or city mentioned
        if self._locations_compatible(candidate_location, job_location):
            result.details["location_match"] = "compatible"
        else:
            result.add_reason(
                f"Location mismatch: candidate in {profile.location}, job in {job.location}",
                "location_mismatch",
                {"candidate": profile.location, "job": job.location}
            )

    def _locations_compatible(self, loc1: str, loc2: str) -> bool:
        """Check if two locations are compatible."""
        # Normalize
        loc1_parts = set(loc1.replace(",", " ").split())
        loc2_parts = set(loc2.replace(",", " ").split())

        # Check for common parts (city, country)
        common = loc1_parts & loc2_parts
        if common:
            # Filter out common words
            filtered = {w for w in common if len(w) > 2 and w not in ("the", "and", "or", "in", "of", "at")}
            if filtered:
                return True

        return False

    async def _check_employment_type(self, job: Job, profile: CandidateProfile, settings: UserAutoApplySettings, result: EligibilityResult):
        """Check employment type compatibility."""
        if not settings.require_employment_type_match:
            return

        # Job employment type would be in raw_data or description
        # For now, we'll check the portal/raw_data for employment type hints
        job_employment = None
        if job.raw_data:
            job_employment = (
                job.raw_data.get("employment_type") or
                job.raw_data.get("job_type") or
                job.raw_data.get("type")
            )

        if not job_employment:
            # Try to extract from description
            desc = (job.description or "").lower()
            if "full-time" in desc or "full time" in desc:
                job_employment = "full-time"
            elif "part-time" in desc or "part time" in desc:
                job_employment = "part-time"
            elif "contract" in desc:
                job_employment = "contract"
            elif "freelance" in desc:
                job_employment = "freelance"
            elif "intern" in desc:
                job_employment = "internship"

        if not job_employment:
            result.details["employment_type_check"] = "unknown"
            return

        candidate_status = (profile.employment_status or "").lower()
        if not candidate_status:
            result.details["employment_type_check"] = "candidate_status_unknown"
            return

        # Map employment statuses
        status_map = {
            "full-time": ["full-time", "full time", "permanent"],
            "part-time": ["part-time", "part time"],
            "contract": ["contract", "contractor", "freelance"],
            "freelance": ["freelance", "contract"],
            "unemployed": ["full-time", "part-time", "contract", "freelance"],
        }

        acceptable = status_map.get(candidate_status, [])
        if job_employment.lower() not in [a.lower() for a in acceptable]:
            result.add_reason(
                f"Employment type mismatch: candidate seeks {candidate_status}, job is {job_employment}",
                "employment_type_mismatch",
                {"candidate": candidate_status, "job": job_employment}
            )
        else:
            result.details["employment_type_match"] = job_employment

    async def _check_visa_sponsorship(self, job: Job, settings: UserAutoApplySettings, result: EligibilityResult):
        """Check if job offers visa sponsorship when required."""
        if not settings.require_visa_sponsorship:
            return

        # Check job data for visa sponsorship info
        offers_sponsorship = False
        if job.raw_data:
            offers_sponsorship = (
                job.raw_data.get("visa_sponsorship") or
                job.raw_data.get("offers_sponsorship") or
                job.raw_data.get("sponsorship")
            )

        if not offers_sponsorship:
            # Check description
            desc = (job.description or "").lower()
            sponsorship_keywords = ["visa sponsorship", "sponsor visa", "work permit", "h1b", "tier 2"]
            offers_sponsorship = any(kw in desc for kw in sponsorship_keywords)

        if not offers_sponsorship:
            result.add_reason(
                "Job does not offer visa sponsorship (required by user settings)",
                "no_visa_sponsorship",
                True
            )
        else:
            result.details["visa_sponsorship"] = "offered"

    async def _check_excluded_keywords(self, job: Job, settings: UserAutoApplySettings, result: EligibilityResult):
        """Check for excluded keywords in job title/description."""
        excluded = [kw.lower() for kw in (settings.excluded_keywords or [])]
        if not excluded:
            return

        job_text = f"{job.title} {job.description or ''}".lower()
        found = [kw for kw in excluded if kw in job_text]

        if found:
            result.add_reason(
                f"Job contains excluded keywords: {', '.join(found)}",
                "excluded_keywords",
                found
            )

    async def _check_excluded_companies(self, job: Job, settings: UserAutoApplySettings, result: EligibilityResult):
        """Check if job is from an excluded company."""
        excluded = [c.lower() for c in (settings.excluded_companies or [])]
        if not excluded:
            return

        job_company = (job.company or "").lower()
        if job_company in excluded:
            result.add_reason(
                f"Company is in excluded list: {job.company}",
                "excluded_company",
                job.company
            )

    async def _check_excluded_portals(self, job: Job, settings: UserAutoApplySettings, result: EligibilityResult):
        """Check if job is from an excluded portal."""
        excluded = [p.lower() for p in (settings.excluded_portals or [])]
        if not excluded:
            return

        job_portal = (job.portal or "").lower()
        if job_portal in excluded:
            result.add_reason(
                f"Portal is in excluded list: {job.portal}",
                "excluded_portal",
                job.portal
            )

    async def _check_languages(self, job: Job, profile: CandidateProfile, result: EligibilityResult):
        """Check language requirements."""
        required = job.languages_required or {}
        if not required:
            return

        # profile.languages is a List[str], convert to dict with default level
        candidate_langs_list = profile.languages or []
        candidate_langs = {lang.lower(): "professional" for lang in candidate_langs_list}
        missing = []

        for lang, required_level in required.items():
            lang_lower = lang.lower()
            if lang_lower not in candidate_langs:
                missing.append(f"{lang} (not listed)")
            else:
                # Could add level comparison here
                pass

        if missing:
            result.add_reason(
                f"Missing required languages: {', '.join(missing)}",
                "missing_languages",
                missing
            )
        else:
            result.details["languages_match"] = "all_required_languages_met"

    async def _check_remote_policy(self, job: Job, profile: CandidateProfile, result: EligibilityResult):
        """Check remote work policy compatibility."""
        remote_policy = (job.remote_policy or "").lower()
        if not remote_policy or remote_policy == "unknown":
            return

        # Check candidate's ideal environment for remote preferences
        ideal_env = [e.lower() for e in (profile.ideal_environment or [])]
        remote_prefs = ["remote", "work from home", "distributed", "flexible location"]

        wants_remote = any(pref in " ".join(ideal_env) for pref in remote_prefs)

        if remote_policy == "onsite" and wants_remote:
            result.details["remote_policy_warning"] = "candidate_prefers_remote_but_job_onsite"
        elif remote_policy in ("remote", "hybrid") and not wants_remote:
            result.details["remote_policy_note"] = "candidate_open_to_onsite"

        result.details["remote_policy"] = remote_policy