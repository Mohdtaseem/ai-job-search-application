import pytest

from app.services.linkedin_import_service import parse_linkedin_saved_jobs_csv


def test_parses_linkedin_saved_jobs_export_and_counts_non_linkedin_rows():
    csv_data = (
        "Saved Date,Job Title,Company Name,Job Posting URL\n"
        "2026-11-14,Software Engineer,Example Inc,https://www.linkedin.com/jobs/view/123\n"
        "2026-11-13,Other Role,Example Ltd,https://example.com/jobs/456\n"
    ).encode()

    jobs, skipped = parse_linkedin_saved_jobs_csv(csv_data)

    assert jobs == [{
        "title": "Software Engineer",
        "company": "Example Inc",
        "url": "https://www.linkedin.com/jobs/view/123",
        "saved_date": "2026-11-14",
    }]
    assert skipped == 1


def test_rejects_invalid_csv_encoding():
    with pytest.raises(ValueError, match="Could not read"):
        parse_linkedin_saved_jobs_csv(b"\xff\xfe\x00")


def test_normalizes_header_aliases():
    csv_data = (
        "title,company,url\n"
        "QA Engineer,Example,https://linkedin.com/jobs/view/1\n"
    ).encode()

    jobs, skipped = parse_linkedin_saved_jobs_csv(csv_data)

    assert jobs[0]["title"] == "QA Engineer"
    assert skipped == 0
