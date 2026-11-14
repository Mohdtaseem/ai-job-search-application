#!/usr/bin/env python3
"""Track application outcome.

Usage: python -m workflows.track_outcome <job_url> --status <status> [--outcome <outcome>]
"""
from __future__ import annotations
import asyncio
import sys
import argparse
from pathlib import Path

from tools.ai.config import build_ai_client, get_settings
from tools.ai.logging_config import setup_logging
from services.tracker_service import TrackerService

async def main(args):
    setup_logging("INFO")

    ai_client = build_ai_client()

    try:
        settings = get_settings()
        tracker = TrackerService(settings.data_dir)

        apps = tracker.list_applications()
        target = None
        for app in apps:
            if app.job_url == args.job_url:
                target = app
                break

        if not target:
            print(f"No application found for {args.job_url}")
            sys.exit(1)

        tracker.update_status(target.id, args.status, args.outcome)
        print(f"Updated application {target.id}: status={args.status}" + (f", outcome={args.outcome}" if args.outcome else ""))

    finally:
        await ai_client.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("job_url", help="Job URL to track")
    parser.add_argument("--status", required=True, choices=["applied", "interviewing", "rejected", "offer", "accepted", "withdrawn"])
    parser.add_argument("--outcome", help="Outcome details")
    args = parser.parse_args()
    asyncio.run(main(args))