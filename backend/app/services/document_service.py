"""Document service for LaTeX generation and PDF verification."""
import json
import logging
import os
import tempfile
import uuid
from pathlib import Path
from typing import Optional, Dict, Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.job import Application, GeneratedDocument
from app.models.profile import CandidateProfile
from app.services.ai_integration import AIIntegrationService

logger = logging.getLogger("services.document")
settings = get_settings()


class DocumentService:
    def __init__(self, db: AsyncSession, user_id: UUID):
        self.db = db
        self.user_id = user_id
        self.ai_integration = AIIntegrationService(db, user_id)

    async def generate_cv_pdf(
        self,
        job_id: UUID,
        profile: CandidateProfile,
        output_dir: Optional[str] = None,
    ) -> GeneratedDocument:
        """Generate tailored CV as PDF."""
        # Get job
        from app.models.job import Job
        job_result = await self.db.execute(select(Job).where(Job.id == job_id))
        job = job_result.scalar_one_or_none()
        if not job:
            raise ValueError("Job not found")

        # Generate CV content using AI
        cv_content = await self.ai_integration.generate_cv(job, profile)

        # Generate LaTeX and PDF
        file_path, latex_path = await self._generate_cv_latex_pdf(cv_content, job, profile, output_dir)

        # Verify PDF
        if not await self._verify_pdf(file_path):
            raise RuntimeError("PDF verification failed")

        # Save document record
        doc = await self._create_document_record(
            document_type="cv",
            file_path=file_path,
            latex_source_path=latex_path,
            content_json=cv_content,
            application_id=None,
        )

        return doc

    async def generate_cover_letter_pdf(
        self,
        job_id: UUID,
        profile: CandidateProfile,
        output_dir: Optional[str] = None,
    ) -> GeneratedDocument:
        """Generate tailored cover letter as PDF."""
        from app.models.job import Job
        job_result = await self.db.execute(select(Job).where(Job.id == job_id))
        job = job_result.scalar_one_or_none()
        if not job:
            raise ValueError("Job not found")

        # Generate cover letter content using AI
        cl_content = await self.ai_integration.generate_cover_letter(job, profile)

        # Generate LaTeX and PDF
        file_path, latex_path = await self._generate_cover_letter_latex_pdf(cl_content, job, profile, output_dir)

        # Verify PDF
        if not await self._verify_pdf(file_path):
            raise RuntimeError("PDF verification failed")

        # Save document record
        doc = await self._create_document_record(
            document_type="cover_letter",
            file_path=file_path,
            latex_source_path=latex_path,
            content_json=cl_content,
            application_id=None,
        )

        return doc

    async def generate_application_documents(
        self,
        application_id: UUID,
        profile: CandidateProfile,
        output_dir: Optional[str] = None,
    ) -> Dict[str, GeneratedDocument]:
        """Generate both CV and cover letter for an application."""
        # Get application with job
        app_result = await self.db.execute(
            select(Application).where(
                Application.id == application_id,
                Application.user_id == self.user_id,
            )
        )
        application = app_result.scalar_one_or_none()
        if not application:
            raise ValueError("Application not found")

        # Generate CV
        cv_doc = await self.generate_cv_pdf(application.job_id, profile, output_dir)

        # Generate cover letter
        cl_doc = await self.generate_cover_letter_pdf(application.job_id, profile, output_dir)

        # Link documents to application
        cv_doc.application_id = application_id
        cl_doc.application_id = application_id
        await self.db.commit()

        return {"cv": cv_doc, "cover_letter": cl_doc}

    async def generate_interview_prep(
        self,
        job_id: UUID,
        profile: CandidateProfile,
        stage: str = "initial",
    ) -> GeneratedDocument:
        """Generate interview preparation materials and persist as a document."""
        from app.models.job import Job
        job_result = await self.db.execute(select(Job).where(Job.id == job_id))
        job = job_result.scalar_one_or_none()
        if not job:
            raise ValueError("Job not found")

        # Generate interview prep content using AI
        prep_content = await self.ai_integration.prepare_interview(job, profile, stage)

        # Save prep content as JSON file for download/preview
        import json
        import uuid
        output_dir = settings.UPLOAD_DIR + "/generated"
        Path(output_dir).mkdir(parents=True, exist_ok=True)

        unique_id = uuid.uuid4().hex[:8]
        base_name = f"interview_prep_{job.id}_{unique_id}"
        json_path = Path(output_dir) / f"{base_name}.json"
        json_path.write_text(json.dumps(prep_content, indent=2), encoding="utf-8")

        # Save document record
        doc = await self._create_document_record(
            document_type="interview_prep",
            file_path=str(json_path),
            latex_source_path=None,
            content_json=prep_content,
            application_id=None,
        )

        return doc

    async def _generate_cv_latex_pdf(
        self,
        cv_content: Dict[str, Any],
        job: "Job",
        profile: CandidateProfile,
        output_dir: Optional[str] = None,
    ) -> tuple[str, str]:
        """Generate CV LaTeX and compile to PDF."""
        from tools.render_latex import render_latex_cv

        # Use temp directory if not specified
        if output_dir is None:
            output_dir = settings.UPLOAD_DIR + "/generated"
        Path(output_dir).mkdir(parents=True, exist_ok=True)

        # Generate unique filenames
        unique_id = uuid.uuid4().hex[:8]
        base_name = f"cv_{job.id}_{unique_id}"
        latex_path = Path(output_dir) / f"{base_name}.tex"
        pdf_path = Path(output_dir) / f"{base_name}.pdf"

        # Render LaTeX
        latex_content = render_latex_cv(cv_content, job, profile)
        latex_path.write_text(latex_content, encoding="utf-8")

        # Compile to PDF
        await self._compile_cv_latex(latex_path, pdf_path)

        return str(pdf_path), str(latex_path)

    async def _generate_cover_letter_latex_pdf(
        self,
        cl_content: Dict[str, Any],
        job: "Job",
        profile: CandidateProfile,
        output_dir: Optional[str] = None,
    ) -> tuple[str, str]:
        """Generate cover letter LaTeX and compile to PDF."""
        from tools.render_latex import render_latex_cover_letter

        if output_dir is None:
            output_dir = settings.UPLOAD_DIR + "/generated"
        Path(output_dir).mkdir(parents=True, exist_ok=True)

        unique_id = uuid.uuid4().hex[:8]
        base_name = f"cl_{job.id}_{unique_id}"
        latex_path = Path(output_dir) / f"{base_name}.tex"
        pdf_path = Path(output_dir) / f"{base_name}.pdf"

        latex_content = render_latex_cover_letter(cl_content, job, profile)
        latex_path.write_text(latex_content, encoding="utf-8")

        # Copy cover.cls and OpenFonts to output directory so xelatex can find them
        import shutil
        cover_cls_src = Path("/app/tools/cover.cls")
        cover_cls_dst = Path(output_dir) / "cover.cls"
        if cover_cls_src.exists():
            cover_cls_dst.write_bytes(cover_cls_src.read_bytes())
        else:
            logger.warning(f"cover.cls not found at {cover_cls_src}")

        openfonts_src = Path("/app/tools/OpenFonts")
        openfonts_dst = Path(output_dir) / "OpenFonts"
        if openfonts_src.exists():
            if openfonts_dst.exists():
                shutil.rmtree(openfonts_dst)
            shutil.copytree(openfonts_src, openfonts_dst)
        else:
            logger.warning(f"OpenFonts not found at {openfonts_src}")

        await self._compile_cover_letter_latex(latex_path, pdf_path)

        return str(pdf_path), str(latex_path)

    async def _compile_latex(self, latex_path: Path, pdf_path: Path, compiler: str = "pdflatex") -> None:
        """Compile LaTeX to PDF using specified compiler."""
        import subprocess

        try:
            # Add -halt-on-error to stop on first error (xelatex/lualatex)
            cmd = [compiler, "-interaction=nonstopmode", "-halt-on-error", "-output-directory", str(latex_path.parent), str(latex_path)]
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,
                cwd=str(latex_path.parent),
            )
            # xelatex often returns non-zero even on success (warnings), so check PDF creation
            pdf_created = pdf_path.exists()
            output_text = result.stdout or result.stderr or ""
            success_indicated = "Output written" in output_text

            if not pdf_created and not success_indicated:
                # Only treat as failure if no PDF and no success message
                error_output = result.stderr or result.stdout or "Unknown error (no output captured)"
                logger.error(f"LaTeX compilation failed (returncode={result.returncode}): {error_output}")
                logger.error(f"stdout: {result.stdout}")
                logger.error(f"stderr: {result.stderr}")
                raise RuntimeError(f"LaTeX compilation failed: {error_output}")

            # Verify PDF was created
            if not pdf_path.exists():
                raise RuntimeError("PDF file was not created")

            if result.returncode != 0:
                logger.warning(f"LaTeX returned non-zero exit code ({result.returncode}) but PDF was created successfully")

        except subprocess.TimeoutExpired:
            raise RuntimeError("LaTeX compilation timed out")
        except FileNotFoundError:
            raise RuntimeError(f"{compiler} not found. Install TeX Live or MikTeX.")

    async def _compile_cv_latex(self, latex_path: Path, pdf_path: Path) -> None:
        """Compile CV LaTeX to PDF using lualatex (required for moderncv banking style)."""
        await self._compile_latex(latex_path, pdf_path, "lualatex")

    async def _compile_cover_letter_latex(self, latex_path: Path, pdf_path: Path) -> None:
        """Compile cover letter LaTeX to PDF using xelatex (required for cover.cls)."""
        await self._compile_latex(latex_path, pdf_path, "xelatex")

    async def _verify_pdf(self, pdf_path: str) -> bool:
        """Verify PDF using existing verification tool."""
        try:
            from tools.verify_pdf import verify_pdf
            # verify_pdf is synchronous, run in thread pool
            import asyncio
            await asyncio.to_thread(verify_pdf, pdf_path)
            return True
        except Exception as e:
            logger.error(f"PDF verification failed: {e}")
            return False

    async def _create_document_record(
        self,
        document_type: str,
        file_path: str,
        latex_source_path: str,
        content_json: Dict[str, Any],
        application_id: Optional[UUID] = None,
    ) -> GeneratedDocument:
        """Create GeneratedDocument record."""
        doc = GeneratedDocument(
            user_id=self.user_id,
            document_type=document_type,
            file_path=file_path,
            latex_source_path=latex_source_path,
            content_json=content_json,
            application_id=application_id,
        )
        self.db.add(doc)
        await self.db.commit()
        await self.db.refresh(doc)
        return doc

    async def close(self):
        await self.ai_integration.close()