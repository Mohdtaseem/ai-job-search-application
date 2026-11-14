from __future__ import annotations
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from tools.ai.client import AIClient, ModelRole
from tools.ai.schemas import JobAnalysis, CVContent, CoverLetterContent, CandidateProfile
from tools.verify_pdf import verify_pdf

@dataclass
class VerificationResult:
    ok: bool
    page_count: int
    issues: list[str]

class DocumentService:
    def __init__(self, ai_client: AIClient, data_dir: Path):
        self.ai = ai_client
        self.data_dir = data_dir
        self.templates_dir = Path("cv")
        self.cover_templates_dir = Path("cover_letters")

    async def generate_cv(self, analysis: JobAnalysis, profile: CandidateProfile) -> Path:
        from tools.ai.schemas import CVContent

        prompt = f"""Generate tailored CV content for this job.
Return ONLY valid JSON matching the CVContent schema.

Job: {analysis.title} at {analysis.company}
Required skills: {analysis.required_skills}
Preferred skills: {analysis.preferred_skills}
Key responsibilities: {analysis.key_responsibilities}

Candidate profile:
{profile.model_dump_json(indent=2)}"""

        cv_content = await self.ai.complete_with_fallback(
            ModelRole.CV_GENERATION,
            [{"role": "user", "content": prompt}],
            response_model=CVContent
        )

        cv_path = self.data_dir / f"cv_{analysis.company}_{analysis.title}.tex".replace(" ", "_").replace("/", "_")
        cv_path.parent.mkdir(parents=True, exist_ok=True)

        template = self._cv_template(cv_content, profile, analysis)
        cv_path.write_text(template)

        return cv_path

    async def generate_cover_letter(self, analysis: JobAnalysis, profile: CandidateProfile) -> Path:
        from tools.ai.schemas import CoverLetterContent

        prompt = f"""Generate a tailored cover letter for this job.
Return ONLY valid JSON matching the CoverLetterContent schema.

Job: {analysis.title} at {analysis.company}
Location: {analysis.location}
Key responsibilities: {analysis.key_responsibilities}
Culture signals: {analysis.culture_signals}

Candidate profile:
{profile.model_dump_json(indent=2)}"""

        cl_content = await self.ai.complete_with_fallback(
            ModelRole.COVER_LETTER,
            [{"role": "user", "content": prompt}],
            response_model=CoverLetterContent
        )

        cl_path = self.data_dir / f"cover_{analysis.company}_{analysis.title}.tex".replace(" ", "_").replace("/", "_")
        cl_path.parent.mkdir(parents=True, exist_ok=True)

        template = self._cover_letter_template(cl_content, profile, analysis)
        cl_path.write_text(template)

        return cl_path

    def _cv_template(self, content: CVContent, profile: CandidateProfile, analysis: JobAnalysis) -> str:
        lines = [
            r"\documentclass[11pt,a4paper]{moderncv}",
            r"\moderncvstyle{banking}",
            r"\moderncvcolor{blue}",
            r"\usepackage[utf8]{inputenc}",
            r"\usepackage[scale=0.75]{geometry}",
            r"\name{" + profile.name + r"}{}",
            r"\address{" + profile.location + r"}{}{}",
            r"\phone[mobile]{+1~000~000~0000}",
            r"\email{email@example.com}",
            r"\begin{document}",
            r"\makecvtitle",
            r"\section{Profile}",
            content.profile_statement,
        ]

        if content.experience_bullets:
            lines.append(r"\section{Experience}")
            for company, bullets in content.experience_bullets.items():
                lines.append(r"\cventry{}{" + company + r"}{}{}{}{")
                for bullet in bullets:
                    lines.append(r"  \item " + bullet)
                lines.append(r"}")

        if content.skills_highlight:
            lines.append(r"\section{Technical Skills}")
            lines.append(r"\cvitem{Skills}{" + ", ".join(content.skills_highlight) + r"}")

        lines.append(r"\end{document}")
        return "\n".join(lines)

    def _cover_letter_template(self, content: CoverLetterContent, profile: CandidateProfile, analysis: JobAnalysis) -> str:
        lines = [
            r"\documentclass[11pt,a4paper]{cover}",
            r"\usepackage{fontspec}",
            r"\setmainfont{Raleway-Medium}",
            r"\namesection{" + profile.name + r"}{Candidate}{email@example.com | +1~000~000~0000 | " + profile.location + r"}",
            r"\begin{document}",
            r"\companyname{" + analysis.company + r"}",
            r"\companyaddress{" + analysis.location + r"\\}",
            r"\currentdate{\today}",
            r"\lettercontent{" + content.opening + r" \\",
            r"\\",
        ]
        for para in content.body_paragraphs:
            lines.append(para + r" \\")
        lines.append(r"\\" + content.closing + r"}")
        if content.ps:
            lines.append(r"\ps{" + content.ps + r"}")
        lines.append(r"\end{document}")
        return "\n".join(lines)

    async def verify_pdf(self, pdf_path: Path, expected_pages: int) -> VerificationResult:
        try:
            result = verify_pdf(pdf_path, expected_pages=expected_pages)
            return VerificationResult(ok=result.ok, page_count=result.page_count, issues=result.issues)
        except Exception as e:
            return VerificationResult(ok=False, page_count=0, issues=[str(e)])

    async def compile_cv(self, tex_path: Path) -> Path:
        pdf_path = tex_path.with_suffix(".pdf")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        result = subprocess.run(
            ["lualatex", "-interaction=nonstopmode", "-halt-on-error", "-output-directory", str(self.data_dir), str(tex_path)],
            capture_output=True, text=True, cwd=str(tex_path.parent)
        )
        if result.returncode != 0:
            raise RuntimeError(f"LaTeX compilation failed: {result.stderr}")
        return pdf_path

    async def compile_cover_letter(self, tex_path: Path) -> Path:
        pdf_path = tex_path.with_suffix(".pdf")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        result = subprocess.run(
            ["xelatex", "-interaction=nonstopmode", "-halt-on-error", "-output-directory", str(self.data_dir), str(tex_path)],
            capture_output=True, text=True, cwd=str(tex_path.parent)
        )
        if result.returncode != 0:
            raise RuntimeError(f"LaTeX compilation failed: {result.stderr}")
        return pdf_path