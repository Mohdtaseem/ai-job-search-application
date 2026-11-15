"""Strict validation and canonicalization for supported job application links."""
from __future__ import annotations

import re
from typing import Any, Optional
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


_LINKEDIN_HOSTS = {"linkedin.com", "www.linkedin.com", "uk.linkedin.com", "in.linkedin.com"}
# These are the exact Indeed hosts represented by existing SerpAPI responses/tests.
_INDEED_HOSTS = {"indeed.com", "www.indeed.com", "uk.indeed.com", "ca.indeed.com"}
_REDIRECT_QUERY_KEYS = {
    "url", "redirect", "redirect_url", "redirecturl", "target", "destination",
    "dest", "continue", "next", "return", "return_to", "returnurl",
}
_TRACKING_QUERY_KEYS = {"gclid", "fbclid"}


def normalize_application_url(value: Any) -> Optional[tuple[str, str]]:
    """Return (provider, canonical URL) only for direct supported job pages.

    LinkedIn job IDs are path-based; Indeed's direct ``/viewjob`` page requires
    its ``jk`` job identifier. Query parameters such as LinkedIn ``position``
    and Indeed ``jk`` are retained, while common analytics parameters are
    removed for stable deduplication.
    """
    if not isinstance(value, str) or not value or value != value.strip():
        return None
    if any(ord(char) < 0x21 or char == "\\" for char in value):
        return None
    if re.search(r"%(?![0-9a-fA-F]{2})", value):
        return None
    try:
        parsed = urlsplit(value)
        # Accessing .port also rejects malformed/out-of-range port values.
        port = parsed.port
        hostname = parsed.hostname
    except (ValueError, TypeError):
        return None

    if parsed.scheme.lower() != "https" or not hostname:
        return None
    if parsed.netloc.endswith(":"):
        return None
    if parsed.username is not None or parsed.password is not None or parsed.fragment:
        return None
    if port not in (None, 443):
        return None

    hostname = hostname.lower()
    path = parsed.path
    if hostname in _LINKEDIN_HOSTS:
        provider = "LinkedIn"
        if not re.fullmatch(r"/jobs/view/(?:[^/]+-)?\d+/?", path, flags=re.IGNORECASE):
            return None
    elif hostname in _INDEED_HOSTS:
        provider = "Indeed"
        if not re.fullmatch(r"/viewjob/?", path, flags=re.IGNORECASE):
            return None
        try:
            params = parse_qsl(parsed.query, keep_blank_values=True, strict_parsing=False)
        except ValueError:
            return None
        if not any(key.casefold() == "jk" and job_key.strip() for key, job_key in params):
            return None
    else:
        return None

    try:
        query_pairs = parse_qsl(parsed.query, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        return None
    if any(key.casefold() in _REDIRECT_QUERY_KEYS for key, _ in query_pairs):
        return None
    query_pairs = [
        (key, query_value) for key, query_value in query_pairs
        if not key.casefold().startswith("utm_") and key.casefold() not in _TRACKING_QUERY_KEYS
    ]
    query_pairs.sort(key=lambda pair: (pair[0].casefold(), pair[1]))

    # Canonicalize hostname and default TLS port, retaining job IDs and other
    # non-tracking parameters that belong to the provider's direct job page.
    # The default TLS port is omitted so :443 and an implicit HTTPS port
    # normalize to the same direct URL.
    netloc = hostname
    canonical = urlunsplit(("https", netloc, path.rstrip("/") or "/", urlencode(query_pairs, doseq=True), ""))
    return provider, canonical


def sanitize_application_raw_data(value: Any) -> dict:
    """Remove untrusted application URL fields from a job's raw JSON payload."""
    data = dict(value) if isinstance(value, dict) else {}
    data.pop("apply_options", None)

    options = data.get("application_options")
    safe_options = {}
    if isinstance(options, list):
        for option in options:
            if not isinstance(option, dict):
                continue
            normalized = normalize_application_url(option.get("url") or option.get("link"))
            if normalized:
                provider, url = normalized
                safe_options.setdefault(url, {"provider": provider, "url": url})
    data["application_options"] = sorted(
        safe_options.values(), key=lambda item: (item["provider"] != "LinkedIn", item["url"]),
    )

    # Legacy/provider payloads may retain raw click-through fields alongside
    # application_options. Remove them unless they independently pass the same
    # direct-link validation.
    for key in ("url", "link", "apply_link", "source_link", "share_link", "redirect_url", "redirect_link"):
        if key not in data:
            continue
        normalized = normalize_application_url(data[key])
        if normalized:
            data[key] = normalized[1]
        else:
            data.pop(key, None)
    return data
