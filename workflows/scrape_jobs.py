#!/usr/bin/env python3
"""Scrape jobs from configured portals.

Usage: python -m workflows.scrape_jobs [--query <text>] [--portal <name>] [--limit N] [--jobage N] [--no-description]
"""
from __future__ import annotations
import asyncio
import sys
import argparse
from pathlib import Path

from tools.ai.config import build_ai_client, get_settings
from tools.ai.logging_config import setup_logging
from services.job_discovery_service import JobDiscoveryService

async def main(args):
    setup_logging("INFO")

    ai_client = build_ai_client()

    try:
        settings = get_settings()
        discovery = JobDiscoveryService(settings.data_dir)

        portals = None
        if args.portal:
            portals = [p.strip() for p in args.portal.split(",")]

        print(f"Scraping jobs from portals: {portals or 'all'}")
        print(f"Query: {args.query or 'none'}")
        print(f"Limit per portal: {args.limit}")
        print(f"Job age (days): {args.jobage}")

        jobs = await discovery.scrape_all_portals(
            query=args.query,
            limit=args.limit,
            jobage=args.jobage,
            portals=portals,
            include_description=not args.no_description,
        )

        new_count = await discovery.save_jobs(jobs)

        print(f"\n=== Scraping Complete ===")
        print(f"Total jobs found: {len(jobs)}")
        print(f"New jobs saved: {new_count}")
        print(f"Jobs stored in: {settings.data_dir / 'jobs' / 'scraped_jobs.json'}")

        # Show top 5 jobs
        if jobs:
            print(f"\nTop jobs found:")
            for job in jobs[:5]:
                print(f"  - {job.title} at {job.company or 'Unknown'} ({job.portal})")

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    finally:
        await ai_client.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", help="Search query (keywords, title, skill)")
    parser.add_argument("--portal", help="Comma-separated list of portals (default: all)")
    parser.add_argument("--limit", type=int, default=25, help="Results per portal (default: 25)")
    parser.add_argument("--jobage", type=int, default=30, help="Max job age in days (default: 30)")
    parser.add_argument("--no-description", action="store_true", help="Skip description for faster scraping")
    args = parser.parse_args()
    asyncio.run(main(args))