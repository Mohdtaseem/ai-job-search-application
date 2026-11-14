#!/usr/bin/env python3
"""Prepare a complete application package for a job posting.

Usage: python -m workflows.prepare_application <job_url>
"""
from __future__ import annotations
import asyncio
import sys
from pathlib import Path

from tools.ai.config import build_ai_client, validate_ai_client, get_settings
from tools.ai.logging_config import setup_logging
from services.workflow_service import WorkflowService
from services.profile_service import ProfileService

async def main(job_url: str):
    setup_logging("INFO")

    # 1. SYNCHRONOUS construction - safe to call anywhere
    ai_client = build_ai_client()

    try:
        # 2. ASYNC validation - MUST be called inside running event loop
        validation_report = await validate_ai_client(ai_client)
        print(f"Validation: {validation_report}")

        # 3. Load or create profile
        settings = get_settings()
        profile_service = ProfileService(ai_client, settings.data_dir)
        profile = await profile_service.load_profile()

        if not profile:
            print("No profile found. Please run setup_profile.py first.")
            sys.exit(1)

        # 4. Use client via workflow service
        workflow = WorkflowService(settings.data_dir, ai_client)

        # 5. Prepare application
        package = await workflow.prepare_application(job_url, profile)

        print(f"\n=== Application Package Prepared ===")
        print(f"Job: {package.job.title} at {package.job.company}")
        print(f"Ranking: {package.ranking.score.overall} - {package.ranking.score.verdict}")
        print(f"CV: {package.cv_path} (verified: {package.cv_verification.ok})")
        print(f"Cover Letter: {package.cover_letter_path} (verified: {package.cl_verification.ok})")
        print(f"\nTrack with: python -m workflows.track_outcome {package.job.url}")

        # 6. Track locally
        record = await workflow.track_application(package)
        print(f"Recorded: {record.id}")

    finally:
        # 7. Explicit cleanup
        await ai_client.close()

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python -m workflows.prepare_application <job_url>")
        sys.exit(1)
    asyncio.run(main(sys.argv[1]))