#!/usr/bin/env python3
"""Prepare interview materials for a job.

Usage: python -m workflows.prepare_interview <job_url> [--stage initial|final]
"""
from __future__ import annotations
import asyncio
import sys
import argparse
from pathlib import Path

from tools.ai.config import build_ai_client, get_settings
from tools.ai.logging_config import setup_logging
from services.profile_service import ProfileService
from services.job_service import JobService
from services.interview_service import InterviewService

async def main(args):
    setup_logging("INFO")

    ai_client = build_ai_client()

    try:
        settings = get_settings()
        profile_service = ProfileService(ai_client, settings.data_dir)
        profile = await profile_service.load_profile()

        if not profile:
            print("No profile found. Run setup_profile.py first.")
            sys.exit(1)

        job_service = JobService(ai_client, settings.data_dir)
        job_text = await job_service.fetch_job_text(args.job_url)
        analysis = await job_service.analyze(job_text)

        interview_service = InterviewService(ai_client, settings.data_dir)
        prep = await interview_service.prepare(analysis, profile, stage=args.stage)

        print(f"\n=== Interview Prep for {analysis.title} at {analysis.company} ===")
        print(f"Stage: {args.stage}")
        print(f"\nCompany Research:\n{prep.company_research}")
        print(f"\nLikely Questions:")
        for q in prep.likely_questions:
            print(f"  Q: {q.get('question', '')}")
            print(f"  A: {q.get('answer', '')}")
        print(f"\nQuestions to Ask:")
        for q in prep.questions_to_ask:
            print(f"  - {q}")
        print(f"\nTalking Points:")
        for tp in prep.talking_points:
            print(f"  - {tp}")

    finally:
        await ai_client.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("job_url", help="Job URL")
    parser.add_argument("--stage", choices=["initial", "final"], default="initial")
    args = parser.parse_args()
    asyncio.run(main(args))