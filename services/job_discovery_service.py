from __future__ import annotations
import asyncio
import json
import logging
import subprocess
import uuid
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Any

logger = logging.getLogger("services.job_discovery")

@dataclass
class ScrapedJob:
    """A job scraped from a portal."""
    id: str
    portal: str
    title: str
    company: Optional[str]
    location: Optional[str]
    url: str
    description: Optional[str]
    skills: List[str]
    work_mode: Optional[str]
    regions: List[str]
    countries: List[str]
    cities: List[str]
    posted_date: Optional[str]
    salary: Optional[str]
    seniority: Optional[str]
    category: Optional[str]
    employment_type: Optional[str]
    scraped_at: str
    raw_data: Dict[str, Any]

class JobDiscoveryService:
    """Service for discovering jobs from portal CLIs."""

    PORTAL_CLI_DIR = Path(".agents/skills")

    # Portal CLI command mapping
    PORTALS = {
        "freehire": {
            "cli_dir": "freehire-search/cli",
            "search_cmd": ["bun", "run", "src/cli.ts", "search", "--format", "json"],
            "detail_cmd": ["bun", "run", "src/cli.ts", "detail", "--format", "json"],
        },
        "jobbank": {
            "cli_dir": "jobbank-search/cli",
            "search_cmd": ["bun", "run", "src/cli.ts", "search", "--format", "json"],
            "detail_cmd": ["bun", "run", "src/cli.ts", "detail", "--format", "json"],
        },
        "jobdanmark": {
            "cli_dir": "jobdanmark-search/cli",
            "search_cmd": ["bun", "run", "src/cli.ts", "search", "--format", "json"],
            "detail_cmd": ["bun", "run", "src/cli.ts", "detail", "--format", "json"],
        },
        "jobindex": {
            "cli_dir": "jobindex-search/cli",
            "search_cmd": ["bun", "run", "src/cli.ts", "search", "--format", "json"],
            "detail_cmd": ["bun", "run", "src/cli.ts", "detail", "--format", "json"],
        },
        "jobnet": {
            "cli_dir": "jobnet-search/cli",
            "search_cmd": ["bun", "run", "src/cli.ts", "search", "--format", "json"],
            "detail_cmd": ["bun", "run", "src/cli.ts", "detail", "--format", "json"],
        },
        "linkedin": {
            "cli_dir": "linkedin-search/cli",
            "search_cmd": ["bun", "run", "src/cli.ts", "search", "--format", "json"],
            "detail_cmd": ["bun", "run", "src/cli.ts", "detail", "--format", "json"],
        },
    }

    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.jobs_dir = data_dir / "jobs"
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        self.scraped_jobs_file = self.jobs_dir / "scraped_jobs.json"
        self.portal_status_file = self.jobs_dir / "portal_status.json"

    def _load_scraped_jobs(self) -> List[Dict]:
        """Load existing scraped jobs."""
        if self.scraped_jobs_file.exists():
            try:
                return json.loads(self.scraped_jobs_file.read_text())
            except Exception as e:
                logger.warning(f"Failed to load scraped jobs: {e}")
        return []

    def _save_scraped_jobs(self, jobs: List[Dict]) -> None:
        """Save scraped jobs to file."""
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        self.scraped_jobs_file.write_text(json.dumps(jobs, indent=2, ensure_ascii=False))

    def _load_portal_status(self) -> Dict:
        """Load portal scrape status."""
        if self.portal_status_file.exists():
            try:
                return json.loads(self.portal_status_file.read_text())
            except Exception as e:
                logger.warning(f"Failed to load portal status: {e}")
        return {}

    def _save_portal_status(self, status: Dict) -> None:
        """Save portal scrape status."""
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        self.portal_status_file.write_text(json.dumps(status, indent=2, ensure_ascii=False))

    def _deduplicate_jobs(self, jobs: List[Dict]) -> List[Dict]:
        """Deduplicate jobs by URL."""
        seen = set()
        unique = []
        for job in jobs:
            url = job.get("url", "")
            if url and url not in seen:
                seen.add(url)
                unique.append(job)
        return unique

    async def _run_portal_cli(self, portal_name: str, args: List[str], cwd: Path) -> Optional[Dict]:
        """Run a portal CLI command and parse JSON output."""
        try:
            proc = await asyncio.create_subprocess_exec(
                *args,
                cwd=str(cwd),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await proc.communicate()

            if proc.returncode != 0:
                logger.warning(f"Portal {portal_name} CLI exited with code {proc.returncode}: {stderr.decode()}")
                return None

            output = stdout.decode()
            # The CLI may output warnings to stderr and JSON to stdout
            # Find the JSON part
            try:
                return json.loads(output)
            except json.JSONDecodeError:
                # Try to find JSON in the output
                for line in output.strip().split('\n'):
                    if line.strip().startswith('{'):
                        try:
                            return json.loads(line)
                        except json.JSONDecodeError:
                            continue
                logger.warning(f"Portal {portal_name} CLI output is not valid JSON: {output[:200]}")
                return None

        except FileNotFoundError:
            logger.warning(f"Portal {portal_name} CLI not found at {cwd}")
            return None
        except Exception as e:
            logger.error(f"Error running portal {portal_name} CLI: {e}")
            return None

    async def scrape_portal(
        self,
        portal_name: str,
        query: Optional[str] = None,
        limit: int = 25,
        jobage: int = 30,
        include_description: bool = True,
        **filters
    ) -> List[ScrapedJob]:
        """Scrape jobs from a specific portal."""
        if portal_name not in self.PORTALS:
            raise ValueError(f"Unknown portal: {portal_name}")

        portal_config = self.PORTALS[portal_name]
        cli_dir = self.PORTAL_CLI_DIR / portal_config["cli_dir"]

        if not cli_dir.exists():
            logger.warning(f"Portal {portal_name} CLI directory not found: {cli_dir}")
            return []

        # Build search command
        cmd = portal_config["search_cmd"] + [
            "--limit", str(limit),
            "--jobage", str(jobage),
        ]

        if query:
            cmd.extend(["--query", query])

        if not include_description:
            cmd.append("--no-description")

        # Add facet filters
        for key, value in filters.items():
            if value:
                if isinstance(value, list):
                    for v in value:
                        cmd.extend([f"--{key}", v])
                else:
                    cmd.extend([f"--{key}", str(value)])

        logger.info(f"Running portal CLI: {' '.join(cmd)}")
        result = await self._run_portal_cli(portal_name, cmd, cli_dir)

        if not result:
            return []

        # Parse results
        jobs = []
        results = result.get("results", [])

        for r in results:
            job = ScrapedJob(
                id=str(uuid.uuid4()),
                portal=portal_name,
                title=r.get("title", ""),
                company=r.get("company"),
                location=r.get("location"),
                url=r.get("url", ""),
                description=r.get("description"),
                skills=r.get("skills", []),
                work_mode=r.get("work_mode"),
                regions=r.get("regions", []),
                countries=r.get("countries", []),
                cities=r.get("cities", []),
                posted_date=r.get("date"),
                salary=r.get("salary"),
                seniority=r.get("seniority"),
                category=r.get("category"),
                employment_type=r.get("employment_type"),
                scraped_at=datetime.now().isoformat(),
                raw_data=r,
            )
            jobs.append(job)

        return jobs

    async def scrape_all_portals(
        self,
        query: Optional[str] = None,
        limit: int = 25,
        jobage: int = 30,
        portals: Optional[List[str]] = None,
        include_description: bool = True,
        **filters
    ) -> List[ScrapedJob]:
        """Scrape jobs from all configured portals."""
        if portals is None:
            portals = list(self.PORTALS.keys())

        all_jobs = []

        for portal_name in portals:
            try:
                jobs = await self.scrape_portal(
                    portal_name=portal_name,
                    query=query,
                    limit=limit,
                    jobage=jobage,
                    include_description=include_description,
                    **filters
                )
                all_jobs.extend(jobs)
                logger.info(f"Scraped {len(jobs)} jobs from {portal_name}")
            except Exception as e:
                logger.error(f"Failed to scrape {portal_name}: {e}")

        # Deduplicate by URL
        all_jobs = self._deduplicate_jobs([asdict(j) for j in all_jobs])

        # Convert back to ScrapedJob objects
        return [ScrapedJob(**j) for j in all_jobs]

    async def save_jobs(self, jobs: List[ScrapedJob]) -> int:
        """Save scraped jobs, merging with existing and deduplicating."""
        existing = self._load_scraped_jobs()
        existing_dict = {j.get("url", ""): j for j in existing if j.get("url")}

        new_count = 0
        for job in jobs:
            job_dict = asdict(job)
            url = job_dict.get("url", "")
            if url and url not in existing_dict:
                existing_dict[url] = job_dict
                new_count += 1
            elif url and url in existing_dict:
                # Update scraped_at and raw_data
                existing_dict[url].update(job_dict)

        all_jobs = list(existing_dict.values())
        self._save_scraped_jobs(all_jobs)

        return new_count

    def get_jobs(
        self,
        portal: Optional[str] = None,
        query: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> List[ScrapedJob]:
        """Get scraped jobs with optional filtering."""
        jobs_data = self._load_scraped_jobs()
        jobs = [ScrapedJob(**j) for j in jobs_data]

        if portal:
            jobs = [j for j in jobs if j.portal == portal]

        if query:
            query_lower = query.lower()
            jobs = [
                j for j in jobs
                if query_lower in j.title.lower()
                or (j.company and query_lower in j.company.lower())
                or any(query_lower in s.lower() for s in j.skills)
            ]

        # Sort by scraped_at descending (newest first)
        jobs.sort(key=lambda j: j.scraped_at, reverse=True)

        if limit:
            jobs = jobs[:limit]

        return jobs

    def get_job_by_url(self, url: str) -> Optional[ScrapedJob]:
        """Get a specific job by URL."""
        jobs_data = self._load_scraped_jobs()
        for j in jobs_data:
            if j.get("url") == url:
                return ScrapedJob(**j)
        return None

    def update_portal_status(self, portal: str, status: Dict) -> None:
        """Update portal scrape status."""
        all_status = self._load_portal_status()
        all_status[portal] = {
            **status,
            "last_scraped": datetime.now().isoformat(),
        }
        self._save_portal_status(all_status)

    def get_portal_status(self, portal: Optional[str] = None) -> Dict:
        """Get portal scrape status."""
        status = self._load_portal_status()
        if portal:
            return status.get(portal, {})
        return status