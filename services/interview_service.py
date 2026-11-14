from __future__ import annotations
from pathlib import Path
from typing import Optional

from tools.ai.client import AIClient, ModelRole
from tools.ai.schemas import JobAnalysis, InterviewPrep, CandidateProfile

class InterviewService:
    def __init__(self, ai_client: AIClient, data_dir: Path):
        self.ai = ai_client
        self.data_dir = data_dir

    async def prepare(self, analysis: JobAnalysis, profile: CandidateProfile, stage: str = "initial") -> InterviewPrep:
        prompt = f"""Generate interview preparation materials for this job.
Return ONLY valid JSON matching the InterviewPrep schema.

Job: {analysis.title} at {analysis.company}
Location: {analysis.location}
Key responsibilities: {analysis.key_responsibilities}
Required skills: {analysis.required_skills}
Culture signals: {analysis.culture_signals}

Candidate profile:
{profile.model_dump_json(indent=2)}

Interview stage: {stage}"""

        return await self.ai.complete_with_fallback(
            ModelRole.INTERVIEW_PREP,
            [{"role": "user", "content": prompt}],
            response_model=InterviewPrep
        )