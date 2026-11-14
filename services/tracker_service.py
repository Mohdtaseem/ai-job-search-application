from __future__ import annotations
import csv
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

from services.job_service import JobPosting

@dataclass
class ApplicationRecord:
    id: str
    job_title: str
    company: str
    job_url: str
    cv_path: Path
    cover_letter_path: Path
    applied_at: str
    ranking_score: int
    ranking_verdict: str
    notes: str
    status: str = "applied"
    outcome: Optional[str] = None

class TrackerService:
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.tracker_path = data_dir / "applications.csv"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._init_tracker()

    def _init_tracker(self) -> None:
        if not self.tracker_path.exists():
            with open(self.tracker_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "id", "job_title", "company", "job_url", "cv_path", "cover_letter_path",
                    "applied_at", "ranking_score", "ranking_verdict", "notes", "status", "outcome"
                ])

    def record_application(self, job: JobPosting, cv_path: Path, cl_path: Path,
                           notes: str = "", ranking_score: int = 0, ranking_verdict: str = "") -> ApplicationRecord:
        app_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        applied_at = datetime.now().isoformat()

        record = ApplicationRecord(
            id=app_id,
            job_title=job.title,
            company=job.company,
            job_url=job.url,
            cv_path=cv_path,
            cover_letter_path=cl_path,
            applied_at=applied_at,
            ranking_score=ranking_score,
            ranking_verdict=ranking_verdict,
            notes=notes
        )

        with open(self.tracker_path, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                record.id, record.job_title, record.company, record.job_url,
                str(record.cv_path), str(record.cover_letter_path),
                record.applied_at, record.ranking_score, record.ranking_verdict,
                record.notes, record.status, record.outcome or ""
            ])

        return record

    def update_status(self, app_id: str, status: str, outcome: Optional[str] = None) -> bool:
        rows = []
        found = False
        with open(self.tracker_path, "r", newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            header = next(reader)
            for row in reader:
                if row[0] == app_id:
                    row[10] = status
                    if outcome:
                        row[11] = outcome
                    found = True
                rows.append(row)

        if found:
            with open(self.tracker_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(header)
                writer.writerows(rows)
        return found

    def list_applications(self) -> list[ApplicationRecord]:
        records = []
        if not self.tracker_path.exists():
            return records
        with open(self.tracker_path, "r", newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            next(reader)
            for row in reader:
                records.append(ApplicationRecord(
                    id=row[0], job_title=row[1], company=row[2], job_url=row[3],
                    cv_path=Path(row[4]), cover_letter_path=Path(row[5]),
                    applied_at=row[6], ranking_score=int(row[7]) if row[7] else 0,
                    ranking_verdict=row[8], notes=row[9], status=row[10],
                    outcome=row[11] if row[11] else None
                ))
        return records