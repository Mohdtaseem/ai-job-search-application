#!/usr/bin/env python3
"""Set up candidate profile from LinkedIn or resume text/file.

Usage: python -m workflows.setup_profile --linkedin <file> OR --resume <file> OR --linkedin-text <file> OR --resume-text <file>
"""
from __future__ import annotations
import asyncio
import sys
import argparse
from pathlib import Path

from tools.ai.config import build_ai_client, validate_ai_client, get_settings
from tools.ai.logging_config import setup_logging
from services.profile_service import ProfileService

async def main(args):
    setup_logging("INFO")

    ai_client = build_ai_client()

    try:
        validation_report = await validate_ai_client(ai_client)
        print(f"Validation: {validation_report}")

        settings = get_settings()
        profile_service = ProfileService(ai_client, settings.data_dir)

        if args.linkedin:
            linkedin_path = Path(args.linkedin)
            if not linkedin_path.exists():
                print(f"Error: File not found: {linkedin_path}")
                sys.exit(1)
            print(f"Extracting profile from LinkedIn file: {linkedin_path}")
            profile = await profile_service.generate_from_linkedin_file(linkedin_path)
        elif args.resume:
            resume_path = Path(args.resume)
            if not resume_path.exists():
                print(f"Error: File not found: {resume_path}")
                sys.exit(1)
            print(f"Extracting profile from resume file: {resume_path}")
            profile = await profile_service.generate_from_resume_file(resume_path)
        elif args.linkedin_text:
            linkedin_text = Path(args.linkedin_text).read_text()
            print("Generating profile from LinkedIn text...")
            profile = await profile_service.generate_from_linkedin(linkedin_text)
        elif args.resume_text:
            resume_text = Path(args.resume_text).read_text()
            print("Generating profile from resume text...")
            profile = await profile_service.generate_from_resume(resume_text)
        else:
            print("Error: Provide --linkedin, --resume, --linkedin-text, or --resume-text")
            sys.exit(1)

        print(f"\nProfile created for: {profile.name}")
        print(f"Location: {profile.location}")
        print(f"Experience entries: {len(profile.experience)}")
        print(f"Education entries: {len(profile.education)}")
        print(f"Skills categories: {list(profile.technical_skills.keys())}")
        print(f"Saved to: {settings.data_dir / 'profile.json'}")

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        await ai_client.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--linkedin", help="Path to LinkedIn profile file (PDF, DOCX, TXT)")
    parser.add_argument("--resume", help="Path to resume file (PDF, DOCX, TXT)")
    parser.add_argument("--linkedin-text", help="Path to LinkedIn profile text file")
    parser.add_argument("--resume-text", help="Path to resume text file")
    args = parser.parse_args()
    asyncio.run(main(args))