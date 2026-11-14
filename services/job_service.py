from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from tools.ai.client import AIClient, ModelRole
from tools.ai.schemas import JobAnalysis, JobScore
from tools.ai.config import get_settings
from tools.fetch_page import fetch_page_text

@dataclass
class JobPosting:
    url: str
    title: str = ""
    company: str = ""
    raw_text: str = ""

@dataclass
class RankedJob:
    job: JobPosting
    analysis: JobAnalysis
    score: JobScore

class JobService:
    def __init__(self, ai_client: AIClient, data_dir: Path):
        self.ai = ai_client
        self.data_dir = data_dir

    async def fetch_job_text(self, url: str) -> str:
        return await fetch_page_text(url)

    async def analyze(self, job_text: str) -> JobAnalysis:
        prompt = f"""Analyze this job posting and extract structured information.
Return ONLY valid JSON matching the JobAnalysis schema.

Job posting text:
{job_text}"""

        return await self.ai.complete_with_fallback(
            ModelRole.JOB_ANALYSIS,
            [{"role": "user", "content": prompt}],
            response_model=JobAnalysis
        )

    async def rank(self, jobs: List[JobPosting], profile) -> List[RankedJob]:
        from tools.ai.schemas import CandidateProfile
        ranked = []
        for job in jobs:
            if not job.analysis:
                job.analysis = await self.analyze(job.raw_text)

            profile_json = profile.model_dump_json() if hasattr(profile, 'model_dump_json') else str(profile)

            prompt = f"""Score this job against the candidate profile.
Return ONLY valid JSON matching the JobScore schema.

Candidate profile:
{profile_json}

Job analysis:
Title: {job.analysis.title}
Company: {job.analysis.company}
Location: {job.analysis.location}
Required skills: {job.analysis.required_skills}
Preferred skills: {job.analysis.preferred_skills}
Experience years: {job.analysis.experience_years}
Education level: {job.analysis.education_level}
Languages required: {job.analysis.languages_required}
Remote policy: {job.analysis.remote_policy}
Salary range: {job.analysis.salary_range}
Key responsibilities: {job.analysis.key_responsibilities}
Culture signals: {job.analysis.culture_signals}"""

            score = await self.ai.complete_with_fallback(
                ModelRole.JOB_RANKING,
                [{"role": "user", "content": prompt}],
                response_model=JobScore
            )
            ranked.append(RankedJob(job=job, analysis=job.analysis, score=score))

        ranked.sort(key=lambda r: r.score.overall, reverse=True)
        return ranked