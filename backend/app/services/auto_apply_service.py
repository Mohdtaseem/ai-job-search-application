"""Auto-Apply Service - Main orchestration service for automatic job applications."""
import asyncio
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
from uuid import UUID

from sqlalchemy import select, and_, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job import Job, SavedJob, Application, ApplicationStatus, GeneratedDocument
from app.models.profile import CandidateProfile
from app.models.auto_apply import (
    AutoApplyLog,
    UserAutoApplySettings,
    AutoApplyStatus,
    SubmissionProviderType
)
from app.models.user import User
from app.services.ai_integration import AIIntegrationService
from app.services.document_service import DocumentService
from app.services.eligibility_engine import EligibilityEngine
from app.services.submission_providers import (
    provider_registry,
    SubmissionProvider,
    SubmissionResult,
    SubmissionResultType,
    JobApplicationData,
    get_provider_for_job,
)
from app.services.provider_registry import get_provider_registry, ProviderSubmitMethod

logger = logging.getLogger("services.auto_apply")


class AutoApplyService:
    """Main service for orchestrating automatic job applications."""

    def __init__(self, db: AsyncSession, user_id: UUID):
        self.db = db
        self.user_id = user_id
        self.ai_integration = AIIntegrationService(db, user_id)
        self.document_service = DocumentService(db, user_id)
        self.eligibility_engine = EligibilityEngine(db, user_id)

    async def get_or_create_settings(self) -> UserAutoApplySettings:
        """Get user's auto-apply settings, creating defaults if needed."""
        result = await self.db.execute(
            select(UserAutoApplySettings).where(UserAutoApplySettings.user_id == self.user_id)
        )
        settings = result.scalar_one_or_none()

        if not settings:
            settings = UserAutoApplySettings(user_id=self.user_id)
            self.db.add(settings)
            await self.db.commit()
            await self.db.refresh(settings)

        return settings

    async def update_settings(self, updates: Dict[str, Any]) -> UserAutoApplySettings:
        """Update user's auto-apply settings."""
        settings = await self.get_or_create_settings()

        for key, value in updates.items():
            if hasattr(settings, key):
                setattr(settings, key, value)

        await self.db.commit()
        await self.db.refresh(settings)
        return settings

    async def process_newly_discovered_jobs(self, job_ids: List[UUID]) -> Dict[str, Any]:
        """Process newly discovered jobs for auto-apply.

        This is called after job discovery and ranking are complete.
        """
        settings = await self.get_or_create_settings()

        if not settings.auto_apply_enabled:
            return {"processed": 0, "skipped": "auto_apply_disabled"}

        # Check daily/weekly limits
        if not await self._check_rate_limits(settings):
            return {"processed": 0, "skipped": "rate_limit_exceeded"}

        results = {
            "processed": 0,
            "eligible": 0,
            "applied": 0,
            "manual_required": 0,
            "failed": 0,
            "skipped": 0,
            "details": []
        }

        for job_id in job_ids:
            try:
                result = await self._process_single_job(job_id, settings)
                results["processed"] += 1

                if result.get("status") == "eligible":
                    results["eligible"] += 1
                elif result.get("status") == "applied":
                    results["applied"] += 1
                elif result.get("status") == "manual_required":
                    results["manual_required"] += 1
                elif result.get("status") == "failed":
                    results["failed"] += 1
                else:
                    results["skipped"] += 1

                results["details"].append(result)

            except Exception as e:
                logger.error(f"Error processing job {job_id} for auto-apply: {e}")
                results["failed"] += 1
                results["details"].append({
                    "job_id": str(job_id),
                    "status": "failed",
                    "error": str(e)
                })

        return results

    async def _process_single_job(
        self,
        job_id: UUID,
        settings: UserAutoApplySettings,
        retry_log_id: Optional[UUID] = None,
    ) -> Dict[str, Any]:
        """Process a single job through the auto-apply pipeline."""
        # Get job and check if already processed
        job_result = await self.db.execute(select(Job).where(Job.id == job_id))
        job = job_result.scalar_one_or_none()
        if not job:
            return {"job_id": str(job_id), "status": "skipped", "reason": "job_not_found"}

        # Check if already has auto-apply log (idempotency)
        existing_log_result = await self.db.execute(
            select(AutoApplyLog).where(
                and_(
                    AutoApplyLog.user_id == self.user_id,
                    AutoApplyLog.job_id == job_id
                )
            )
        )
        existing_log = existing_log_result.scalar_one_or_none()
        if existing_log and existing_log.id != retry_log_id:
            return {"job_id": str(job_id), "status": "skipped", "reason": "already_processed"}

        # Check if already applied
        existing_app = await self.db.execute(
            select(Application).where(
                and_(
                    Application.user_id == self.user_id,
                    Application.job_id == job_id
                )
            )
        )
        existing_application = existing_app.scalar_one_or_none()
        if existing_application and (not existing_log or existing_application.id != existing_log.application_id):
            return {"job_id": str(job_id), "status": "skipped", "reason": "already_applied"}
        if existing_application and existing_application.status == ApplicationStatus.SUBMITTED:
            if existing_log and existing_log.id == retry_log_id:
                await self._update_log_status(existing_log, AutoApplyStatus.SUBMITTED)
            return {"job_id": str(job_id), "status": "skipped", "reason": "already_applied"}

        # Get saved job with ranking
        saved_job_result = await self.db.execute(
            select(SavedJob).where(
                and_(
                    SavedJob.user_id == self.user_id,
                    SavedJob.job_id == job_id
                )
            )
        )
        saved_job = saved_job_result.scalar_one_or_none()

        if not saved_job or saved_job.overall_score is None:
            if existing_log and existing_log.id == retry_log_id:
                await self._update_log_status(existing_log, AutoApplyStatus.SKIPPED, error_message="Job is not ranked")
            return {"job_id": str(job_id), "status": "skipped", "reason": "not_ranked"}

        # Check minimum score threshold
        if saved_job.overall_score < settings.min_overall_score:
            if existing_log and existing_log.id == retry_log_id:
                await self._update_log_status(existing_log, AutoApplyStatus.SKIPPED, error_message="Below minimum score")
            return {
                "job_id": str(job_id),
                "status": "skipped",
                "reason": "below_min_score",
                "score": saved_job.overall_score,
                "threshold": settings.min_overall_score
            }

        # Get profile
        profile = await self.ai_integration.get_user_profile()
        if not profile:
            if existing_log and existing_log.id == retry_log_id:
                await self._update_log_status(existing_log, AutoApplyStatus.FAILED, error_message="No candidate profile is available", error_stage="profile")
            return {"job_id": str(job_id), "status": "failed", "reason": "no_profile"}

        # Reuse a retry's audit row so retry counters and prior attempts remain available.
        log = existing_log or AutoApplyLog(
            user_id=self.user_id,
            job_id=job_id,
            status=AutoApplyStatus.ELIGIBILITY_CHECK,
            job_score=saved_job.overall_score,
            min_score_threshold=settings.min_overall_score,
        )
        log.status = AutoApplyStatus.ELIGIBILITY_CHECK
        log.error_message = None
        log.error_stage = None
        log.job_score = saved_job.overall_score
        log.min_score_threshold = settings.min_overall_score
        self.db.add(log)
        await self.db.commit()
        await self.db.refresh(log)

        try:
            # Step 1: Eligibility Check
            await self._update_log_status(log, AutoApplyStatus.ELIGIBILITY_CHECK)

            eligibility = await self.eligibility_engine.check_eligibility(job, profile, settings)

            log.eligibility_passed = eligibility.passed
            log.eligibility_reasons = eligibility.reasons
            log.eligibility_details = eligibility.details
            await self.db.commit()

            if not eligibility.passed:
                await self._update_log_status(log, AutoApplyStatus.SKIPPED, error_message="; ".join(eligibility.reasons))
                return {
                    "job_id": str(job_id),
                    "status": "skipped",
                    "reason": "eligibility_failed",
                    "details": eligibility.to_dict()
                }

            await self._update_log_status(log, AutoApplyStatus.ELIGIBLE)

            # Step 2: Generate Documents
            await self._update_log_status(log, AutoApplyStatus.DOCUMENTS_GENERATING)

            cv_doc_id = None
            cl_doc_id = None

            if settings.auto_generate_cv:
                try:
                    cv_doc = await self.document_service.generate_cv_pdf(job_id, profile)
                    cv_doc_id = cv_doc.id
                    log.cv_document_id = cv_doc_id
                except Exception as e:
                    logger.error(f"CV generation failed for job {job_id}: {e}")
                    await self._update_log_status(
                        log, AutoApplyStatus.FAILED,
                        error_message=f"CV generation failed: {e}",
                        error_stage="cv_generation"
                    )
                    return {"job_id": str(job_id), "status": "failed", "reason": "cv_generation_failed"}

            if settings.auto_generate_cover_letter:
                try:
                    cl_doc = await self.document_service.generate_cover_letter_pdf(job_id, profile)
                    cl_doc_id = cl_doc.id
                    log.cover_letter_document_id = cl_doc_id
                except Exception as e:
                    logger.error(f"Cover letter generation failed for job {job_id}: {e}")
                    await self._update_log_status(
                        log, AutoApplyStatus.FAILED,
                        error_message=f"Cover letter generation failed: {e}",
                        error_stage="cover_letter_generation"
                    )
                    return {"job_id": str(job_id), "status": "failed", "reason": "cover_letter_generation_failed"}

            # Step 2b: Generate Interview Prep (if enabled)
            interview_prep_doc_id = None
            if settings.auto_generate_interview_prep:
                try:
                    await self._update_log_status(log, AutoApplyStatus.DOCUMENTS_GENERATING)
                    prep_doc = await self.document_service.generate_interview_prep(job_id, profile)
                    interview_prep_doc_id = prep_doc.id
                    log.interview_prep_document_id = interview_prep_doc_id
                except Exception as e:
                    logger.error(f"Interview prep generation failed for job {job_id}: {e}")
                    await self._update_log_status(
                        log, AutoApplyStatus.FAILED,
                        error_message=f"Interview prep generation failed: {e}",
                        error_stage="interview_prep_generation"
                    )
                    return {"job_id": str(job_id), "status": "failed", "reason": "interview_prep_generation_failed"}

            await self._update_log_status(log, AutoApplyStatus.DOCUMENTS_READY)

            # Step 3: Create Application Record (in PREPARED state)
            await self._update_log_status(log, AutoApplyStatus.PREPARED)

            application = existing_application or Application(
                user_id=self.user_id,
                job_id=job_id,
                status=ApplicationStatus.DRAFT,
                notes="Auto-generated application - awaiting user review",
            )
            application.status = ApplicationStatus.DRAFT
            if not application.notes:
                application.notes = "Auto-generated application - awaiting user review"
            self.db.add(application)
            await self.db.commit()
            await self.db.refresh(application)

            log.application_id = application.id
            await self.db.commit()

            # Step 4: Link documents to application
            if cv_doc_id:
                cv_doc_result = await self.db.execute(
                    select(GeneratedDocument).where(GeneratedDocument.id == cv_doc_id)
                )
                cv_doc = cv_doc_result.scalar_one_or_none()
                if cv_doc:
                    cv_doc.application_id = application.id

            if cl_doc_id:
                cl_doc_result = await self.db.execute(
                    select(GeneratedDocument).where(GeneratedDocument.id == cl_doc_id)
                )
                cl_doc = cl_doc_result.scalar_one_or_none()
                if cl_doc:
                    cl_doc.application_id = application.id

            if interview_prep_doc_id:
                prep_doc_result = await self.db.execute(
                    select(GeneratedDocument).where(GeneratedDocument.id == interview_prep_doc_id)
                )
                prep_doc = prep_doc_result.scalar_one_or_none()
                if prep_doc:
                    prep_doc.application_id = application.id

            await self.db.commit()

            # Only pause for review when the detected portal lacks an active,
            # authorized automated submission path. The setting name and UI
            # promise review for unsupported portals, not every portal.
            provider_registry = get_provider_registry(self.db)
            detected_provider, submit_method, _ = await provider_registry.select_submission_provider(
                job, self.user_id
            )
            provider_supported = (
                detected_provider not in {"manual", "unknown"}
                and submit_method != ProviderSubmitMethod.MANUAL
            )
            if settings.require_manual_review_for_unsupported_portals and not provider_supported:
                await self._update_log_status(log, AutoApplyStatus.AWAITING_USER_REVIEW)
                application.notes = (application.notes or "") + "\n[AUTO-APPLY] Awaiting user review before submission"
                await self.db.commit()

                return {
                    "job_id": str(job_id),
                    "status": "awaiting_review",
                    "application_id": str(application.id),
                    "message": "Application prepared and awaiting user review",
                    "cv_document_id": str(cv_doc_id) if cv_doc_id else None,
                    "cover_letter_document_id": str(cl_doc_id) if cl_doc_id else None,
                    "interview_prep_document_id": str(interview_prep_doc_id) if interview_prep_doc_id else None,
                }

            # Step 6: Ready to submit (user has confirmed or auto-submit enabled)
            await self._update_log_status(log, AutoApplyStatus.READY_TO_SUBMIT)

            # Step 7: Find submission provider and submit
            await self._update_log_status(log, AutoApplyStatus.SUBMITTING)

            submission_result = await self._submit_application(
                job, profile, application, cv_doc_id, cl_doc_id, settings, interview_prep_doc_id
            )

            log.portal_provider = submission_result.provider_type if hasattr(submission_result, 'provider_type') else None
            log.portal_url = submission_result.portal_url
            log.portal_application_id = submission_result.portal_application_id
            log.submission_response = submission_result.error_details if not submission_result.success else {"success": True}

            if submission_result.success:
                # Successfully submitted to portal
                application.status = ApplicationStatus.SUBMITTED
                application.submitted_at = datetime.now(timezone.utc)
                await self._update_log_status(log, AutoApplyStatus.SUBMITTED)
                await self.db.commit()

                return {
                    "job_id": str(job_id),
                    "status": "applied",
                    "application_id": str(application.id),
                    "portal_application_id": submission_result.portal_application_id,
                    "cv_document_id": str(cv_doc_id) if cv_doc_id else None,
                    "cover_letter_document_id": str(cl_doc_id) if cl_doc_id else None,
                    "interview_prep_document_id": str(interview_prep_doc_id) if interview_prep_doc_id else None,
                }

            elif submission_result.requires_user_action:
                # Manual action required
                application.status = ApplicationStatus.DRAFT
                application.notes = (application.notes or "") + f"\n[AUTO-APPLY] Manual action required: {submission_result.error_message}"
                await self._update_log_status(log, AutoApplyStatus.MANUAL_ACTION_REQUIRED, error_message=submission_result.error_message)
                await self.db.commit()

                return {
                    "job_id": str(job_id),
                    "status": "manual_required",
                    "application_id": str(application.id),
                    "reason": submission_result.error_message,
                    "action_details": submission_result.user_action_details,
                    "cv_document_id": str(cv_doc_id) if cv_doc_id else None,
                    "cover_letter_document_id": str(cl_doc_id) if cl_doc_id else None,
                    "interview_prep_document_id": str(interview_prep_doc_id) if interview_prep_doc_id else None,
                }

            else:
                # Submission failed
                application.status = ApplicationStatus.DRAFT
                application.notes = (application.notes or "") + f"\n[AUTO-APPLY] Submission failed: {submission_result.error_message}"
                await self._update_log_status(log, AutoApplyStatus.FAILED, error_message=submission_result.error_message, error_stage="submission")
                await self.db.commit()

                return {
                    "job_id": str(job_id),
                    "status": "failed",
                    "reason": submission_result.error_message,
                    "cv_document_id": str(cv_doc_id) if cv_doc_id else None,
                    "cover_letter_document_id": str(cl_doc_id) if cl_doc_id else None,
                    "interview_prep_document_id": str(interview_prep_doc_id) if interview_prep_doc_id else None,
                }

        except Exception as e:
            logger.exception(f"Auto-apply failed for job {job_id}: {e}")
            await self._update_log_status(log, AutoApplyStatus.FAILED, error_message=str(e), error_stage="pipeline")
            await self.db.commit()
            raise

    async def _submit_application(
        self,
        job: Job,
        profile: CandidateProfile,
        application: Application,
        cv_doc_id: Optional[UUID],
        cl_doc_id: Optional[UUID],
        settings: UserAutoApplySettings,
        interview_prep_doc_id: Optional[UUID] = None,
    ) -> SubmissionResult:
        """Find provider and submit application using new provider registry."""

        # Get document paths
        cv_path = None
        cl_path = None

        if cv_doc_id:
            cv_doc_result = await self.db.execute(
                select(GeneratedDocument).where(GeneratedDocument.id == cv_doc_id)
            )
            cv_doc = cv_doc_result.scalar_one_or_none()
            if cv_doc:
                cv_path = cv_doc.file_path

        if cl_doc_id:
            cl_doc_result = await self.db.execute(
                select(GeneratedDocument).where(GeneratedDocument.id == cl_doc_id)
            )
            cl_doc = cl_doc_result.scalar_one_or_none()
            if cl_doc:
                cl_path = cl_doc.file_path

        # Select submission provider using capability-based registry
        provider_registry = get_provider_registry(self.db)
        provider_type, submit_method, portal_app_id_prefix = await provider_registry.select_submission_provider(
            job, self.user_id
        )

        # Get candidate email from user model
        from app.models.user import User
        user_result = await self.db.execute(select(User).where(User.id == self.user_id))
        user = user_result.scalar_one_or_none()

        # Prepare application data
        app_data = JobApplicationData(
            job_id=job.id,
            job_title=job.title,
            company=job.company or "Unknown",
            location=job.location or "",
            job_url=job.url,
            job_description=job.description or "",
            portal=job.portal or "unknown",
            candidate_name=profile.name,
            candidate_email=user.email if user else "",
            candidate_phone=None,  # Not in current profile model
            candidate_location=profile.location,
            candidate_linkedin=profile.linkedin_headline,
            candidate_website=None,  # Not in current profile model
            cv_content={},
            cover_letter_content={},
            cv_pdf_path=cv_path,
            cover_letter_pdf_path=cl_path,
            technical_skills=profile.technical_skills or [],
            experience_years=None,  # Not in current profile model
            education_level=None,  # Not in current profile model
            languages=profile.languages or {},
        )

        # Get provider that can handle this job (includes ATS-specific providers)
        provider = await get_provider_for_job(self.db, app_data)
        if provider:
            logger.info(f"Using provider '{provider.provider_type}' for job {job.id} (portal: {job.portal})")
            result = await provider.submit(app_data)

            # Add provider info to result for tracking
            if hasattr(result, 'user_action_details') and result.user_action_details:
                result.user_action_details["detected_provider"] = provider_type
                result.user_action_details["submit_method"] = submit_method
                result.user_action_details["provider_used"] = provider.provider_type
                if portal_app_id_prefix:
                    result.user_action_details["portal_app_id_prefix"] = portal_app_id_prefix

            return result

        # Ultimate fallback - should never reach here since manual provider handles everything
        from app.services.manual_provider import ManualSubmissionProvider
        manual_provider = ManualSubmissionProvider()
        result = await manual_provider.submit(app_data)

        if hasattr(result, 'user_action_details') and result.user_action_details:
            result.user_action_details["detected_provider"] = provider_type
            result.user_action_details["submit_method"] = submit_method
            if portal_app_id_prefix:
                result.user_action_details["portal_app_id_prefix"] = portal_app_id_prefix

        return result

    async def _check_rate_limits(self, settings: UserAutoApplySettings) -> bool:
        """Check if user has exceeded daily/weekly application limits."""
        now = datetime.now(timezone.utc)
        day_ago = now - timedelta(days=1)
        week_ago = now - timedelta(weeks=1)

        # Count applications in last day
        day_count = await self.db.execute(
            select(func.count(AutoApplyLog.id)).where(
                and_(
                    AutoApplyLog.user_id == self.user_id,
                    AutoApplyLog.status.in_([AutoApplyStatus.SUBMITTED, AutoApplyStatus.MANUAL_ACTION_REQUIRED]),
                    AutoApplyLog.created_at >= day_ago
                )
            )
        )
        daily = day_count.scalar() or 0

        if daily >= settings.max_applications_per_day:
            logger.warning(f"User {self.user_id} exceeded daily auto-apply limit ({daily}/{settings.max_applications_per_day})")
            return False

        # Count applications in last week
        week_count = await self.db.execute(
            select(func.count(AutoApplyLog.id)).where(
                and_(
                    AutoApplyLog.user_id == self.user_id,
                    AutoApplyLog.status.in_([AutoApplyStatus.SUBMITTED, AutoApplyStatus.MANUAL_ACTION_REQUIRED]),
                    AutoApplyLog.created_at >= week_ago
                )
            )
        )
        weekly = week_count.scalar() or 0

        if weekly >= settings.max_applications_per_week:
            logger.warning(f"User {self.user_id} exceeded weekly auto-apply limit ({weekly}/{settings.max_applications_per_week})")
            return False

        return True

    async def _update_log_status(
        self,
        log: AutoApplyLog,
        status: AutoApplyStatus,
        error_message: Optional[str] = None,
        error_stage: Optional[str] = None
    ):
        """Update auto-apply log status."""
        log.previous_status = log.status
        log.status = status
        if error_message:
            log.error_message = error_message
        if error_stage:
            log.error_stage = error_stage
        if status in (AutoApplyStatus.SUBMITTED, AutoApplyStatus.FAILED, AutoApplyStatus.MANUAL_ACTION_REQUIRED, AutoApplyStatus.SKIPPED):
            log.completed_at = datetime.now(timezone.utc)
        await self.db.commit()

    async def confirm_and_submit(self, log_id: UUID) -> Dict[str, Any]:
        """User confirms submission for a prepared application."""
        log_result = await self.db.execute(
            select(AutoApplyLog).where(
                and_(
                    AutoApplyLog.id == log_id,
                    AutoApplyLog.user_id == self.user_id
                )
            )
        )
        log = log_result.scalar_one_or_none()

        if not log:
            return {"success": False, "error": "Log not found"}

        if log.status not in (AutoApplyStatus.PREPARED, AutoApplyStatus.AWAITING_USER_REVIEW, AutoApplyStatus.READY_TO_SUBMIT):
            return {"success": False, "error": f"Cannot submit from status {log.status}"}

        if not log.application_id:
            return {"success": False, "error": "No application linked to this log"}

        # Get application and job
        app_result = await self.db.execute(
            select(Application).where(Application.id == log.application_id)
        )
        application = app_result.scalar_one_or_none()
        if not application:
            return {"success": False, "error": "Application not found"}

        job_result = await self.db.execute(select(Job).where(Job.id == log.job_id))
        job = job_result.scalar_one_or_none()
        if not job:
            return {"success": False, "error": "Job not found"}

        # Get profile and settings
        profile = await self.ai_integration.get_user_profile()
        if not profile:
            return {"success": False, "error": "No profile found"}

        settings = await self.get_or_create_settings()

        try:
            # Update status to ready to submit
            await self._update_log_status(log, AutoApplyStatus.READY_TO_SUBMIT)
            await self._update_log_status(log, AutoApplyStatus.SUBMITTING)

            # Submit
            submission_result = await self._submit_application(
                job, profile, application, log.cv_document_id, log.cover_letter_document_id, settings,
                log.interview_prep_document_id
            )

            log.portal_provider = submission_result.provider_type if hasattr(submission_result, 'provider_type') else None
            log.portal_url = submission_result.portal_url
            log.portal_application_id = submission_result.portal_application_id
            log.submission_response = submission_result.error_details if not submission_result.success else {"success": True}

            if submission_result.success:
                application.status = ApplicationStatus.SUBMITTED
                application.submitted_at = datetime.now(timezone.utc)
                application.notes = (application.notes or "") + f"\n[AUTO-APPLY] Submitted via {submission_result.portal_application_id}"
                await self._update_log_status(log, AutoApplyStatus.SUBMITTED)
                await self.db.commit()

                return {
                    "success": True,
                    "status": "submitted",
                    "application_id": str(application.id),
                    "portal_application_id": submission_result.portal_application_id
                }

            elif submission_result.requires_user_action:
                application.status = ApplicationStatus.DRAFT
                application.notes = (application.notes or "") + f"\n[AUTO-APPLY] Manual action required: {submission_result.error_message}"
                await self._update_log_status(log, AutoApplyStatus.MANUAL_ACTION_REQUIRED, error_message=submission_result.error_message)
                await self.db.commit()

                return {
                    "success": False,
                    "status": "manual_required",
                    "application_id": str(application.id),
                    "reason": submission_result.error_message,
                    "action_details": submission_result.user_action_details
                }

            else:
                application.status = ApplicationStatus.DRAFT
                application.notes = (application.notes or "") + f"\n[AUTO-APPLY] Submission failed: {submission_result.error_message}"
                await self._update_log_status(log, AutoApplyStatus.FAILED, error_message=submission_result.error_message, error_stage="submission")
                await self.db.commit()

                return {
                    "success": False,
                    "status": "failed",
                    "reason": submission_result.error_message
                }

        except Exception as e:
            logger.exception(f"Confirm and submit failed for log {log_id}: {e}")
            await self._update_log_status(log, AutoApplyStatus.FAILED, error_message=str(e), error_stage="confirm_submit")
            await self.db.commit()
            raise

    async def get_prepared_applications(self) -> List[Dict[str, Any]]:
        """Get applications that are prepared and awaiting user review."""
        logs_result = await self.db.execute(
            select(AutoApplyLog).where(
                and_(
                    AutoApplyLog.user_id == self.user_id,
                    AutoApplyLog.status.in_([
                        AutoApplyStatus.PREPARED,
                        AutoApplyStatus.AWAITING_USER_REVIEW,
                        AutoApplyStatus.READY_TO_SUBMIT,
                    ])
                )
            ).order_by(AutoApplyLog.created_at.desc())
        )
        logs = list(logs_result.scalars().all())

        result = []
        for log in logs:
            app_result = await self.db.execute(
                select(Application).where(Application.id == log.application_id)
            )
            application = app_result.scalar_one_or_none()

            job_result = await self.db.execute(select(Job).where(Job.id == log.job_id))
            job = job_result.scalar_one_or_none()

            result.append({
                "log_id": str(log.id),
                "application_id": str(log.application_id) if log.application_id else None,
                "job_title": job.title if job else "Unknown",
                "company": job.company if job else "Unknown",
                "job_url": job.url if job else None,
                "status": log.status.value,
                "created_at": log.created_at.isoformat() if log.created_at else None,
                "cv_document_id": str(log.cv_document_id) if log.cv_document_id else None,
                "cover_letter_document_id": str(log.cover_letter_document_id) if log.cover_letter_document_id else None,
                "application_status": application.status if application else None,
            })

        return result

    async def get_auto_apply_logs(
        self,
        limit: int = 50,
        offset: int = 0,
        status: Optional[AutoApplyStatus] = None
    ) -> List[AutoApplyLog]:
        """Get user's auto-apply logs."""
        from sqlalchemy.orm import joinedload
        from app.models.job import Job

        stmt = (
            select(AutoApplyLog)
            .options(joinedload(AutoApplyLog.job))
            .where(AutoApplyLog.user_id == self.user_id)
            .order_by(AutoApplyLog.created_at.desc())
            .offset(offset)
            .limit(limit)
        )

        if status:
            stmt = stmt.where(AutoApplyLog.status == status)

        result = await self.db.execute(stmt)
        return list(result.unique().scalars().all())

    async def retry_failed_job(self, log_id: UUID) -> Dict[str, Any]:
        """Retry a failed auto-apply attempt."""
        log_result = await self.db.execute(
            select(AutoApplyLog).where(
                and_(
                    AutoApplyLog.id == log_id,
                    AutoApplyLog.user_id == self.user_id
                )
            )
        )
        log = log_result.scalar_one_or_none()

        if not log:
            return {"success": False, "error": "Log not found"}

        if log.status not in (AutoApplyStatus.FAILED, AutoApplyStatus.MANUAL_ACTION_REQUIRED):
            return {"success": False, "error": "Can only retry failed or manual-action jobs"}

        if log.retry_count >= log.max_retries:
            return {"success": False, "error": "Max retries exceeded"}

        job_id = log.job_id
        log.retry_count += 1
        log.status = AutoApplyStatus.PENDING
        log.error_message = None
        log.error_stage = None
        await self.db.commit()

        # Re-process
        settings = await self.get_or_create_settings()
        result = await self._process_single_job(job_id, settings, retry_log_id=log.id)

        return {"success": True, "result": result}

    async def close(self):
        """Close service resources."""
        await self.ai_integration.close()
        await self.document_service.close()
