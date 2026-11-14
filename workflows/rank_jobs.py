#!/usr/bin/env python3
"""Rank scraped jobs against profile.

Usage: python -m workflows.rank_jobs [--query <text>] [--limit N] [--min-score N]
"""
from __future__ import annotations
import asyncio
import sys
import argparse
from pathlib import Path

from tools.ai.config import build_ai_client, get_settings
from tools.ai.logging_config import setup_logging
from services.profile_service import ProfileService
from services.job_service import JobService, JobPosting
from services.job_discovery_service import JobDiscoveryService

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
        discovery = JobDiscoveryService(settings.data_dir)

        # Get scraped jobs
        jobs_data = discovery.get_jobs(query=args.query, limit=args.limit)

        if not jobs_data:
            print("No scraped jobs found. Run scrape_jobs.py first.")
            sys.exit(1)

        print(f"Found {len(jobs_data)} scraped jobs. Ranking against profile...")

        # Convert to JobPosting objects
        job_postings = []
        for j in jobs_data:
            job_postings.append(JobPosting(
                url=j.url,
                title=j.title,
                company=j.company or "Unknown",
                raw_text=j.description or "",
            ))

        # Rank jobs
        ranked = await job_service.rank(job_postings, profile)

        # Filter by min score
        if args.min_score is not None:
            ranked = [r for r in ranked if r.score.overall >= args.min_score]

        print(f"\n=== Ranked Jobs (showing top {min(args.top, len(ranked))}) ===")
        for i, r in enumerate(ranked[:args.top], 1):
            print(f"\n{i}. {r.job.title} at {r.job.company}")
            print(f"   Score: {r.score.overall}/100 - {r.score.verdict}")
            print(f"   URL: {r.job.url}")
            if r.score.strengths:
                print(f"   Strengths: {', '.join(r.score.strengths)}")
            if r.score.gaps:
                print(f"   Gaps: {', '.join(r.score.gaps)}")
            if args.show_details:
                print(f"   Technical: {r.score.technical}, Experience: {r.score.experience}")
                print(f"   Behavioral: {r.score.behavioral}, Career: {r.score.career}")

        # Save ranked jobs for later use
        ranked_data = []
        for r in ranked:
            ranked_data.append({
                "url": r.job.url,
                "title": r.job.title,
                "company": r.job.company,
                "score": {
                    "overall": r.score.overall,
                    "verdict": r.score.verdict,
                    "technical": r.score.technical,
                    "experience": r.score.experience,
                    "behavioral": r.score.behavioral,
                    "career": r.score.career,
                    "strengths": r.score.strengths,
                    "gaps": r.score.gaps,
                    "location_verdict": r.score.location_verdict,
                    "language_gate": r.score.language_gate,
                    "language_note": r.score.language_note,
                },
            })

        ranked_file = settings.data_dir / "jobs" / "ranked_jobs.json"
        ranked_file.parent.mkdir(parents=True, exist_ok=True)
        import json
        ranked_file.write_text(json.dumps(ranked_data, indent=2))
        print(f"\nRanked jobs saved to: {ranked_file}")

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        await ai_client.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", help="Filter jobs by query")
    parser.add_argument("--limit", type=int, default=50, help="Max jobs to rank (default: 50)")
    parser.add_argument("--min-score", type=int, help="Minimum overall score to show")
    parser.add_argument("--top", type=int, default=20, help="Number of top jobs to display (default: 20)")
    parser.add_argument("--show-details", action="store_true", help="Show detailed scores")
    args = parser.parse_args()
    asyncio.run(main(args))