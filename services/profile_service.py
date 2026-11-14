from __future__ import annotations
import json
import logging
from pathlib import Path
from typing import Optional

from tools.ai.client import AIClient, ModelRole
from tools.ai.schemas import CandidateProfile, ExperienceEntry, EducationEntry
from tools.ai.config import get_settings

logger = logging.getLogger("services.profile")

class ProfileService:
    def __init__(self, ai_client: AIClient, data_dir: Path):
        self.ai = ai_client
        self.data_dir = data_dir
        self.profile_path = data_dir / "profile.json"

    async def load_profile(self) -> Optional[CandidateProfile]:
        if not self.profile_path.exists():
            return None
        try:
            data = json.loads(self.profile_path.read_text())
            return CandidateProfile(**data)
        except Exception:
            return None

    async def save_profile(self, profile: CandidateProfile) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.profile_path.write_text(profile.model_dump_json(indent=2))

    async def generate_from_linkedin(self, linkedin_text: str) -> CandidateProfile:
        from tools.ai.schemas import CandidateProfile
        prompt = f"""Extract a structured candidate profile from this LinkedIn profile text.
Return ONLY valid JSON matching the CandidateProfile schema.

LinkedIn text:
{linkedin_text}"""

        profile = await self.ai.complete_with_fallback(
            ModelRole.PROFILE_GENERATION,
            [{"role": "user", "content": prompt}],
            response_model=CandidateProfile
        )
        await self.save_profile(profile)
        return profile

    async def generate_from_resume(self, resume_text: str) -> CandidateProfile:
        from tools.ai.schemas import CandidateProfile
        prompt = f"""Extract a structured candidate profile from this resume text.
Return ONLY valid JSON matching the CandidateProfile schema.

Resume text:
{resume_text}"""

        profile = await self.ai.complete_with_fallback(
            ModelRole.PROFILE_GENERATION,
            [{"role": "user", "content": prompt}],
            response_model=CandidateProfile
        )
        await self.save_profile(profile)
        return profile

    async def generate_from_resume_file(self, file_path: Path) -> CandidateProfile:
        """Extract text from a resume file (PDF or DOCX) and generate profile."""
        text = await self._extract_resume_text(file_path)
        if not text or len(text.strip()) < 100:
            raise ValueError(f"Could not extract meaningful text from {file_path}")
        return await self.generate_from_resume(text)

    async def generate_from_linkedin_file(self, file_path: Path) -> CandidateProfile:
        """Extract text from a LinkedIn export file (PDF or DOCX) and generate profile."""
        text = await self._extract_resume_text(file_path)
        if not text or len(text.strip()) < 100:
            raise ValueError(f"Could not extract meaningful text from {file_path}")
        return await self.generate_from_linkedin(text)

    async def _extract_resume_text(self, file_path: Path) -> str:
        """Extract text from PDF or DOCX file."""
        suffix = file_path.suffix.lower()

        if suffix == ".pdf":
            return await self._extract_pdf_text(file_path)
        elif suffix in [".docx", ".doc"]:
            return await self._extract_docx_text(file_path)
        elif suffix == ".txt":
            return file_path.read_text(encoding="utf-8", errors="replace")
        else:
            raise ValueError(f"Unsupported file format: {suffix}. Supported: .pdf, .docx, .doc, .txt")

    async def _extract_pdf_text(self, file_path: Path) -> str:
        """Extract text from PDF using pypdf or pdftotext."""
        # Try pypdf first
        try:
            from pypdf import PdfReader
            reader = PdfReader(str(file_path))
            text = "\n".join((page.extract_text() or "") for page in reader.pages)
            if text.strip():
                return text
        except ImportError:
            pass
        except Exception as e:
            logger.warning(f"pypdf extraction failed: {e}")

        # Fallback to pdftotext
        try:
            import subprocess
            result = subprocess.run(
                ["pdftotext", "-layout", "-enc", "UTF-8", str(file_path), "-"],
                capture_output=True, text=True, timeout=30
            )
            if result.returncode == 0 and result.stdout.strip():
                return result.stdout
        except Exception as e:
            logger.warning(f"pdftotext extraction failed: {e}")

        raise RuntimeError(f"Failed to extract text from PDF: {file_path}. Install pypdf or poppler-utils.")

    async def _extract_docx_text(self, file_path: Path) -> str:
        """Extract text from DOCX using python-docx."""
        try:
            from docx import Document
            doc = Document(str(file_path))
            text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
            if text.strip():
                return text
        except ImportError:
            pass
        except Exception as e:
            logger.warning(f"python-docx extraction failed: {e}")

        # Fallback: try using libreoffice to convert to txt
        try:
            import subprocess
            import tempfile
            with tempfile.TemporaryDirectory() as tmpdir:
                result = subprocess.run(
                    ["libreoffice", "--headless", "--convert-to", "txt:Text",
                     "--outdir", tmpdir, str(file_path)],
                    capture_output=True, text=True, timeout=60
                )
                if result.returncode == 0:
                    txt_files = list(Path(tmpdir).glob("*.txt"))
                    if txt_files:
                        return txt_files[0].read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            logger.warning(f"libreoffice conversion failed: {e}")

        raise RuntimeError(f"Failed to extract text from DOCX: {file_path}. Install python-docx or libreoffice.")