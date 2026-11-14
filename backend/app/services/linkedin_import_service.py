"""Import the signed-in user's own LinkedIn Saved Jobs CSV export."""
import csv
import io
from urllib.parse import urlparse


def parse_linkedin_saved_jobs_csv(content: bytes) -> tuple[list[dict[str, str]], int]:
    try:
        reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
        rows = list(reader)
    except (UnicodeDecodeError, csv.Error) as exc:
        raise ValueError("Could not read this CSV file.") from exc
    if not reader.fieldnames:
        raise ValueError("The CSV is empty or has no header row.")
    if len(rows) > 2000:
        raise ValueError("Import up to 2,000 saved jobs at a time.")

    def value(row: dict, *names: str) -> str:
        normalized = {
            str(key or "").strip().lower().replace("_", " "): val
            for key, val in row.items()
        }
        return next((str(normalized[name]).strip() for name in names if normalized.get(name)), "")

    valid: list[dict[str, str]] = []
    skipped = 0
    for row in rows:
        title = value(row, "job title", "title")
        company = value(row, "company name", "company")
        url = value(row, "job posting url", "job url", "url", "link")
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        if not title or not url or parsed.scheme != "https" or not (host == "linkedin.com" or host.endswith(".linkedin.com")):
            skipped += 1
            continue
        valid.append({
            "title": title[:255],
            "company": company[:255],
            "url": url,
            "saved_date": value(row, "saved date", "date saved"),
        })
    return valid, skipped
