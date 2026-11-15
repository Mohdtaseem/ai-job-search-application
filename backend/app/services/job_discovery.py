"""Automated job discovery service for scraping jobs from multiple sources."""
import asyncio
import logging
import re
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Tuple
from uuid import UUID
from urllib.parse import urlparse

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.application_urls import normalize_application_url, sanitize_application_raw_data
from app.models.job import Job, SavedJob, JobSource, JobSourceType
from app.models.profile import CandidateProfile
from app.services.ai_integration import AIIntegrationService
from app.services.provider_registry import get_provider_registry
from tools.fetch_page import fetch_page_text

logger = logging.getLogger("services.job_discovery")
settings = get_settings()


# Generic words that should not count as meaningful matches on their own
GENERIC_TECH_WORDS = {
    "ai", "ml", "engineer", "engineering", "developer", "development",
    "software", "programmer", "programming", "data", "scientist",
    "analyst", "manager", "management", "lead", "senior", "junior",
    "remote", "full", "time", "part", "contract", "full-time",
    "backend", "frontend", "fullstack", "devops", "cloud",
    "web", "mobile", "app", "application", "system", "systems",
}


class SerpAPIError(Exception):
    """Custom exception for SerpAPI errors with structured details."""
    def __init__(self, message: str, status_code: Optional[int] = None, error_type: Optional[str] = None):
        super().__init__(message)
        self.status_code = status_code
        self.error_type = error_type


class JobDiscoveryService:
    """Service for automatically discovering jobs from configured sources."""

    def __init__(self, db: AsyncSession, user_id: UUID):
        self.db = db
        self.user_id = user_id
        self.ai_integration = AIIntegrationService(db, user_id)
        self._searches_used = 0
        self._last_search_outcome: Dict[str, Any] = {}

    @staticmethod
    def _clean_profile_job_title(value: Any) -> str:
        """Reduce a profile headline/title to a concise role phrase."""
        if not isinstance(value, str):
            return ""
        title = re.sub(r"\s+", " ", value).strip(" \t\r\n|,;:-")
        title = re.split(r"\s+(?:at|@)\s+", title, maxsplit=1, flags=re.IGNORECASE)[0]
        title = re.split(r"\s*(?:\||·|—|–)\s*", title, maxsplit=1)[0]
        title = re.sub(
            r"\b(open to work|actively seeking|looking for opportunities)\b.*$",
            "", title, flags=re.IGNORECASE,
        )
        title = re.sub(r"\s+", " ", title).strip(" \t\r\n|,;:-")
        tokens = []
        seen = set()
        for token in title.split():
            normalized = token.casefold().strip(".,;:")
            if normalized and normalized not in seen:
                tokens.append(token.strip(".,;:"))
                seen.add(normalized)
        title = " ".join(tokens)
        if not title or len(title.split()) > 8:
            return ""
        if title.casefold() in {"open to work", "looking for work", "available for opportunities"}:
            return ""
        return title

    @classmethod
    def _build_profile_search_queries(cls, profile: CandidateProfile, max_queries: int = 3) -> List[str]:
        """Create up to three distinct, focused queries supported by the profile."""
        experience = profile.experience or []
        headline_role = cls._clean_profile_job_title(profile.linkedin_headline)
        experience_titles = [
            cls._clean_profile_job_title(item.get("title"))
            for item in experience if isinstance(item, dict)
        ]
        experience_titles = [title for title in experience_titles if title]
        role = headline_role or (experience_titles[0] if experience_titles else "")

        skills = []
        seen_skills = set()
        for raw_skill in (profile.technical_skills or []):
            skill = re.sub(r"\s+", " ", str(raw_skill)).strip()
            normalized = skill.casefold()
            if skill and normalized not in seen_skills:
                skills.append(skill)
                seen_skills.add(normalized)

        candidates = []
        if role:
            candidates.append(role)
            if skills:
                secondary_tokens = []
                seen_tokens = set()
                for token in [*role.split(), *" ".join(skills[:2]).split()]:
                    normalized = token.casefold().strip(".,;:")
                    if normalized and normalized not in seen_tokens:
                        secondary_tokens.append(token.strip(".,;:"))
                        seen_tokens.add(normalized)
                candidates.append(" ".join(secondary_tokens))
            alternate = next((title for title in experience_titles if title.casefold() != role.casefold()), "")
            if alternate:
                candidates.append(alternate)
        elif skills:
            # Profiles without a title can still search the most prominent skill.
            candidates.append(skills[0])

        queries = []
        seen_queries = set()
        for candidate in candidates:
            query = re.sub(r"\s+", " ", candidate).strip()
            key = query.casefold()
            if query and key not in seen_queries:
                queries.append(query)
                seen_queries.add(key)
            if len(queries) >= max(1, min(3, max_queries)):
                break
        return queries

    async def get_active_sources(self) -> List[JobSource]:
        """Get all active job sources for the user."""
        result = await self.db.execute(
            select(JobSource).where(
                JobSource.user_id == self.user_id,
                JobSource.is_active == True,
            )
        )
        return list(result.scalars().all())

    async def ensure_profile_search_source(self) -> tuple[JobSource, bool]:
        """Provision one structured Google Jobs search source from the candidate profile.

        The provider credential is configured once by the application operator; users
        only need a profile and the Discover action. Source rows remain user-scoped so
        each user's query can use their own role and location.
        """
        profile = await self.ai_integration.get_user_profile()
        if not profile:
            raise ValueError("Create a candidate profile before discovering jobs.")

        if not settings.SERPAPI_KEY:
            raise RuntimeError("Job discovery is not configured. The app operator must set SERPAPI_KEY once on the server.")

        configured_limit = getattr(settings, "JOB_DISCOVERY_MAX_SEARCHES_PER_OPERATION", 3)
        max_searches = configured_limit if isinstance(configured_limit, int) else 3
        max_searches = max(1, min(3, max_searches))
        queries = self._build_profile_search_queries(profile, max_searches)
        if not queries:
            raise ValueError("Add a job title or skills to your profile before searching.")

        # A single structured Google Jobs search avoids Google organic result
        # redirects and lets us validate the actual provider application URLs.
        source_specs = [{
            "name": "Google Jobs (profile)",
            "engine": "google_jobs",
            "query": queries[0],
            "queries": queries,
        }]
        legacy_source_names = (
            "LinkedIn Jobs (profile)",
            "Indeed Jobs (profile)",
            "Naukri Jobs (profile)",
            "Glassdoor Jobs (profile)",
            "Wellfound Jobs (profile)",
            "Monster Jobs (profile)",
        )
        existing_result = await self.db.execute(
            select(JobSource).where(
                JobSource.user_id == self.user_id,
                JobSource.source_type == JobSourceType.SEARCH,
                JobSource.name.in_([source_specs[0]["name"], *legacy_source_names]),
            )
        )
        existing_sources = list(existing_result.scalars().all())
        unified_sources = [source for source in existing_sources if source.name == source_specs[0]["name"]]
        source = unified_sources[0] if unified_sources else None
        source_created = False
        if source is None:
            source = JobSource(
                user_id=self.user_id,
                name=source_specs[0]["name"],
                source_type=JobSourceType.SEARCH,
                url="https://serpapi.com/search",
                params={},
                search_query=source_specs[0]["query"],
                max_results=20,
                is_active=True,
            )
            self.db.add(source)
            source_created = True
        source.is_active = True
        source.params = {
            "engine": source_specs[0]["engine"],
            "queries": source_specs[0]["queries"],
            **({"location": profile.location} if profile.location else {}),
        }
        source.search_query = source_specs[0]["query"]
        for duplicate in unified_sources[1:]:
            duplicate.is_active = False
        for legacy in existing_sources:
            if legacy.name in legacy_source_names:
                legacy.is_active = False
        await self.db.commit()
        await self.db.refresh(source)
        return source, source_created

    async def discover_jobs_from_source(self, source: JobSource) -> List[Job]:
        """Discover jobs from a single source."""
        jobs = []

        if source.source_type == "rss":
            jobs = await self._discover_from_rss(source)
        elif source.source_type == "api":
            jobs = await self._discover_from_api(source)
        elif source.source_type == "search":
            jobs = await self._discover_from_search(source)
        else:
            logger.warning(f"Unknown source type: {source.source_type}")

        return jobs

    async def _discover_from_rss(self, source: JobSource) -> List[Job]:
        """Discover jobs from RSS feed."""
        jobs = []
        try:
            import feedparser
            feed = feedparser.parse(source.url)

            for entry in feed.entries[:source.max_results or 20]:
                # Extract job URL
                job_url = entry.get("link", "")
                if not job_url:
                    continue

                # Check if already exists
                existing = await self._get_job_by_url(job_url)
                if existing:
                    # A globally known job may still be new to this user. Return it
                    # so the profile relevance and per-user save steps can run.
                    jobs.append(existing)
                    continue

                # Extract title and company
                title = entry.get("title", "Unknown")
                company = self._extract_company(entry)

                job = Job(
                    url=job_url,
                    title=title,
                    company=company,
                    location=entry.get("location", ""),
                    description=entry.get("summary", ""),
                    portal=source.name,
                    scraped_at=datetime.now(),
                    raw_data={"rss_entry": entry, "source_type": source.source_type},
                )
                self.db.add(job)
                jobs.append(job)

            await self.db.commit()
            for job in jobs:
                await self.db.refresh(job)
                # Create ATS provider mapping after job is committed
                await self._create_provider_mapping(job)

        except Exception as e:
            logger.error(f"Failed to discover from RSS {source.url}: {e}")

        return jobs

    async def _discover_from_api(self, source: JobSource) -> List[Job]:
        """Discover jobs from API endpoint."""
        jobs = []
        try:
            import httpx
            headers = source.headers or {}
            params = source.params or {}

            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(source.url, headers=headers, params=params)
                response.raise_for_status()
                data = response.json()

            # Handle different API response formats
            job_list = self._extract_jobs_from_api_response(data, source)

            for job_data in job_list[:source.max_results or 20]:
                job_url = job_data.get("url") or job_data.get("apply_url") or job_data.get("link")
                if not job_url:
                    continue

                existing = await self._get_job_by_url(job_url)
                if existing:
                    # Deduplicate the global Job row, not this user's discovery.
                    jobs.append(existing)
                    continue

                job = Job(
                    url=job_url,
                    title=job_data.get("title", "Unknown"),
                    company=job_data.get("company", "Unknown"),
                    location=job_data.get("location", ""),
                    description=job_data.get("description", ""),
                    portal=source.name,
                    scraped_at=datetime.now(),
                    raw_data={**job_data, "source_type": source.source_type},
                )
                self.db.add(job)
                jobs.append(job)

            await self.db.commit()
            for job in jobs:
                await self.db.refresh(job)
                # Create ATS provider mapping after job is committed
                await self._create_provider_mapping(job)

        except Exception as e:
            logger.error(f"Failed to discover from API {source.url}: {e}")

        return jobs

    async def _discover_from_search(self, source: JobSource) -> List[Job]:
        """Run a bounded query plan and merge eligible LinkedIn/Indeed jobs."""
        import httpx

        self._last_search_outcome = {
            "status": "error", "raw_results_count": 0, "eligible_results_count": 0,
            "searches_performed": 0, "errors": [],
        }
        serpapi_key = settings.SERPAPI_KEY
        if not serpapi_key:
            self._last_search_outcome["errors"].append({"type": "configuration"})
            return []

        params = source.params or {}
        engine = params.get("engine", "google_jobs")
        configured_limit = getattr(settings, "JOB_DISCOVERY_MAX_SEARCHES_PER_OPERATION", 3)
        max_searches = configured_limit if isinstance(configured_limit, int) else 3
        max_searches = max(1, min(3, max_searches))
        raw_queries = params.get("queries")
        if not isinstance(raw_queries, list) or not raw_queries:
            raw_queries = [source.search_query] if source.search_query else []
        queries, seen = [], set()
        for raw_query in raw_queries:
            if not isinstance(raw_query, str):
                continue
            query = re.sub(r"\s+", " ", raw_query).strip()
            if query and query.casefold() not in seen:
                queries.append(query)
                seen.add(query.casefold())
            if len(queries) >= max_searches:
                break
        if not queries:
            self._last_search_outcome["errors"].append({"type": "configuration"})
            return []

        results: List[Dict[str, Any]] = []
        raw_results_count = 0
        successful_searches = 0
        errors: List[Dict[str, Any]] = []
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                for query_index, query in enumerate(queries, start=1):
                    if self._searches_used >= max_searches:
                        break
                    attempts = 0
                    while attempts < 2 and self._searches_used < max_searches:
                        attempts += 1
                        self._searches_used += 1
                        request_params = self._build_serpapi_params(
                            query=query, engine=engine, api_key=serpapi_key,
                            max_results=source.max_results or 20, source_params=params,
                        )
                        try:
                            response = await client.get(
                                source.url or "https://serpapi.com/search", params=request_params,
                            )
                            if response.status_code != 200:
                                raise SerpAPIError(
                                    "SerpAPI request failed",
                                    status_code=response.status_code,
                                    error_type=self._classify_serpapi_error(response.status_code),
                                )
                            data = response.json()
                            if not isinstance(data, dict):
                                raise SerpAPIError("Invalid SerpAPI response", error_type="provider_error")

                            provider_error = data.get("error")
                            metadata_status = str((data.get("search_metadata") or {}).get("status", "")).casefold()
                            if provider_error or metadata_status == "error":
                                error_text = str(provider_error or "SerpAPI reported a failed search")
                                error_lower = error_text.casefold()
                                raw = data.get("jobs_results")
                                if not raw and ("hasn't returned any results" in error_lower or "no results" in error_lower):
                                    successful_searches += 1
                                    break
                                if "api key" in error_lower or "authentication" in error_lower:
                                    error_type = "authentication"
                                elif "rate limit" in error_lower or "credit" in error_lower or "searches per month" in error_lower:
                                    error_type = "rate_limit"
                                elif any(
                                    word in error_lower
                                    for word in ("invalid parameter", "invalid query", "unsupported parameter")
                                ):
                                    error_type = "invalid_parameters"
                                elif "try again" in error_lower or "temporarily" in error_lower:
                                    error_type = "server_error"
                                else:
                                    error_type = "provider_error"
                                raise SerpAPIError("SerpAPI reported a provider error", error_type=error_type)

                            raw = data.get("jobs_results") if engine == "google_jobs" else data.get("organic_results")
                            raw_count = len(raw) if isinstance(raw, list) else 0
                            raw_results_count += raw_count
                            parsed = self._extract_jobs_from_serpapi_response(data, engine)
                            results.extend(parsed)
                            successful_searches += 1
                            logger.info(
                                "Job search query %s completed: raw_results=%s eligible_results=%s",
                                query_index, raw_count, len(parsed),
                            )
                            break
                        except httpx.TimeoutException:
                            exc = SerpAPIError("SerpAPI request timed out", error_type="timeout")
                        except httpx.TransportError:
                            exc = SerpAPIError("SerpAPI connection failed", error_type="network_error")
                        except SerpAPIError as caught:
                            exc = caught
                        except Exception:
                            exc = SerpAPIError("Invalid SerpAPI response", error_type="provider_error")

                        retryable = exc.error_type in {"timeout", "network_error", "server_error", "rate_limit"}
                        if retryable and attempts < 2 and self._searches_used < max_searches:
                            await asyncio.sleep(0.1)
                            continue
                        errors.append({"type": exc.error_type or "provider_error", "query_index": query_index})
                        logger.warning("Job search query %s failed: type=%s", query_index, exc.error_type or "provider_error")
                        break
                    enough = len(self._deduplicate_supported_job_results(results)) >= min(source.max_results or 10, 10)
                    if enough:
                        break
        except Exception:
            errors.append({"type": "provider_error"})
            logger.exception("Unable to initialize SerpAPI job search client")

        merged_results = self._deduplicate_supported_job_results(results)
        max_results = source.max_results or 20
        self._last_search_outcome = {
            "status": "completed",
            "raw_results_count": raw_results_count,
            "eligible_results_count": len(merged_results),
            "successful_searches": successful_searches,
            "searches_performed": self._searches_used,
            "errors": errors,
        }

        if errors and successful_searches:
            self._last_search_outcome["status"] = "partial"
        elif errors:
            self._last_search_outcome["status"] = "error"
        elif not merged_results and raw_results_count > 0:
            self._last_search_outcome["status"] = "no_eligible_jobs"
        elif not merged_results:
            self._last_search_outcome["status"] = "no_results"

        jobs: List[Job] = []
        for job_data in merged_results[:max_results]:
            application_options = job_data["application_options"]
            existing = None
            for option in application_options:
                existing = await self._get_job_by_url(option["url"])
                if existing:
                    break
            if existing:
                old_options = self._extract_supported_application_options(
                    (existing.raw_data or {}).get("application_options") or
                    (existing.raw_data or {}).get("apply_options") or [],
                    fallback_urls=[existing.url],
                )
                merged_options = self._merge_application_options(old_options, application_options)
                for attr, incoming in (("title", job_data.get("title")), ("company", job_data.get("company_name")),
                                       ("location", job_data.get("location")), ("description", job_data.get("description"))):
                    current = getattr(existing, attr, None)
                    if incoming and (not current or (attr == "description" and len(incoming) > len(current))):
                        setattr(existing, attr, incoming)
                existing_raw = sanitize_application_raw_data(existing.raw_data)
                incoming_raw = sanitize_application_raw_data(job_data.get("raw_data"))
                existing_raw = {**incoming_raw, **existing_raw}
                existing_raw["application_options"] = merged_options
                existing_raw.pop("apply_options", None)
                existing.raw_data = existing_raw
                jobs.append(existing)
                continue

            job = Job(
                url=job_data["url"], title=job_data.get("title") or "Unknown",
                company=job_data.get("company_name") or "Unknown", location=job_data.get("location") or "",
                description=job_data.get("description") or "", portal=application_options[0]["provider"].lower(),
                scraped_at=datetime.now(),
                raw_data={**sanitize_application_raw_data(job_data.get("raw_data") or job_data),
                          "application_options": application_options, "source_type": source.source_type},
            )
            self.db.add(job)
            jobs.append(job)

        if jobs:
            await self.db.commit()
            for job in jobs:
                await self.db.refresh(job)
                await self._create_provider_mapping(job)
        return jobs

    def _build_serpapi_params(
        self,
        query: str,
        engine: str,
        api_key: str,
        max_results: int,
        source_params: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """Build SerpAPI request parameters based on engine type."""
        base_params = {
            "engine": engine,
            "q": query,
            "api_key": api_key,
        }
        if engine != "google_jobs":
            base_params["num"] = min(max_results, 100)

        # Add optional location parameter if provided
        if source_params and source_params.get("location"):
            base_params["location"] = source_params["location"]

        # Engine-specific parameters
        if engine == "google":
            # For Google web search, we can add additional parameters
            base_params["safe"] = "active"
            # Optional: gl (country), hl (language) could be added from source_params
            if source_params and source_params.get("gl"):
                base_params["gl"] = source_params["gl"]
            if source_params and source_params.get("hl"):
                base_params["hl"] = source_params["hl"]

        return base_params

    def _extract_jobs_from_serpapi_response(self, data: Dict, engine: str) -> List[Dict]:
        """Extract and normalize job list from SerpAPI response based on engine."""
        if engine == "google_jobs":
            return self._extract_jobs_from_google_jobs(data)
        elif engine == "google":
            return self._extract_jobs_from_google_organic(data)
        else:
            logger.warning(f"Unsupported SerpAPI engine: {engine}, defaulting to google_jobs parser")
            return self._extract_jobs_from_google_jobs(data)

    @staticmethod
    def _provider_for_application_url(url: Optional[str]) -> Optional[str]:
        """Return the provider only for a verified direct HTTPS job URL."""
        normalized = normalize_application_url(url)
        return normalized[0] if normalized else None

    @classmethod
    def _extract_supported_application_options(
        cls,
        options: Any,
        fallback_urls: Optional[List[Optional[str]]] = None,
    ) -> List[Dict[str, str]]:
        """Normalize valid LinkedIn/Indeed options; reject redirects and lookalikes."""
        candidates: List[Tuple[Optional[str], Optional[str]]] = []
        if isinstance(options, list):
            for option in options:
                if isinstance(option, dict):
                    candidates.append((option.get("link") or option.get("url"), option.get("title")))
        for url in fallback_urls or []:
            candidates.append((url, None))

        by_url: Dict[str, Dict[str, str]] = {}
        for url, _label in candidates:
            normalized = normalize_application_url(url)
            if not normalized:
                continue
            provider, normalized_url = normalized
            by_url.setdefault(normalized_url, {"provider": provider, "url": normalized_url})

        # Stable primary URL means repeated searches deduplicate even when the
        # provider option order returned by Google changes.
        return sorted(by_url.values(), key=lambda item: (item["provider"] != "LinkedIn", item["url"]))

    @classmethod
    def _merge_application_options(
        cls,
        existing: List[Dict[str, str]],
        incoming: List[Dict[str, str]],
    ) -> List[Dict[str, str]]:
        return cls._extract_supported_application_options(existing + incoming)

    @staticmethod
    def _job_result_identity(job: Dict[str, Any]) -> Tuple[str, ...]:
        job_id = str(job.get("job_id") or "").strip().lower()
        if job_id:
            return ("id", job_id)
        title = " ".join(str(job.get("title") or "").lower().split())
        company = " ".join(str(job.get("company_name") or "").lower().split())
        location = " ".join(str(job.get("location") or "").lower().split())
        if title and company:
            return ("details", title, company, location)
        canonical_urls = []
        for option in job.get("application_options") or []:
            normalized = normalize_application_url(option.get("url")) if isinstance(option, dict) else None
            if normalized:
                canonical = normalized[1]
                canonical = canonical.replace("://www.linkedin.com/", "://linkedin.com/")
                canonical = canonical.replace("://www.indeed.com/", "://indeed.com/")
                canonical_urls.append(canonical)
        if canonical_urls:
            return ("url", *sorted(set(canonical_urls)))
        if title or company or location:
            return ("details", title, company, location)
        return ("url", str(job.get("url") or "").strip().lower())

    @classmethod
    def _deduplicate_supported_job_results(cls, jobs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        deduplicated: Dict[Tuple[str, ...], Dict[str, Any]] = {}
        for job in jobs:
            if not isinstance(job, dict):
                continue
            options = cls._extract_supported_application_options(
                job.get("application_options") or job.get("apply_options") or [],
                fallback_urls=[job.get("url"), job.get("apply_link"), job.get("source_link"), job.get("share_link")],
            )
            if not options:
                continue
            normalized = {**job, "application_options": options, "url": options[0]["url"]}
            identity = cls._job_result_identity(normalized)
            if identity in deduplicated:
                current = deduplicated[identity]
                current["application_options"] = cls._merge_application_options(
                    current["application_options"], options
                )
                current["url"] = current["application_options"][0]["url"]
                for field in ("title", "company_name", "location", "via"):
                    if not current.get(field) and normalized.get(field):
                        current[field] = normalized[field]
                old_description = str(current.get("description") or "")
                new_description = str(normalized.get("description") or "")
                if len(new_description) > len(old_description):
                    current["description"] = normalized["description"]
                current["extensions"] = list(dict.fromkeys(
                    list(current.get("extensions") or []) + list(normalized.get("extensions") or [])
                ))
                current_raw = dict(current.get("raw_data") or {})
                incoming_raw = dict(normalized.get("raw_data") or {})
                current_raw = {**incoming_raw, **current_raw}
                current_raw.update({
                    "title": current.get("title", ""),
                    "company_name": current.get("company_name", ""),
                    "location": current.get("location", ""),
                    "description": current.get("description", ""),
                    "extensions": current.get("extensions", []),
                })
                current_raw["application_options"] = current["application_options"]
                current_raw.pop("apply_options", None)
                current["raw_data"] = current_raw
            else:
                deduplicated[identity] = normalized
        return list(deduplicated.values())

    def _extract_jobs_from_google_jobs(self, data: Dict) -> List[Dict]:
        """Extract Google Jobs results with verified LinkedIn/Indeed apply links only."""
        jobs = []

        # SerpAPI Google Jobs returns jobs in 'jobs_results' array
        if isinstance(data, dict) and "jobs_results" in data:
            jobs_results = data["jobs_results"]
            if isinstance(jobs_results, list):
                for job in jobs_results:
                    if isinstance(job, dict):
                        # apply_options are authoritative. SerpAPI's top-level
                        # links are considered only when their parsed hostname
                        # independently verifies as LinkedIn or Indeed.
                        options = self._extract_supported_application_options(
                            job.get("apply_options") or [],
                            fallback_urls=[job.get("apply_link"), job.get("source_link"), job.get("share_link")],
                        )
                        if not options:
                            continue
                        normalized = {
                            "title": job.get("title") or "",
                            "company_name": job.get("company_name") or "",
                            "location": job.get("location") or "",
                            "description": job.get("description") or "",
                            "url": options[0]["url"],
                            "application_options": options,
                            "via": job.get("via", ""),
                            "extensions": job.get("extensions", []),
                            "job_id": job.get("job_id", ""),
                            "raw_data": dict(job),
                        }
                        jobs.append(normalized)

        return jobs

    def _extract_jobs_from_google_organic(self, data: Dict) -> List[Dict]:
        """Extract job list from SerpAPI Google Web Search response (organic_results).

        Normalizes organic search results into job-like structures.
        Filters for direct LinkedIn/Indeed job URLs and extracts available metadata.
        """
        jobs = []

        if not isinstance(data, dict) or "organic_results" not in data:
            return jobs

        organic_results = data["organic_results"]
        if not isinstance(organic_results, list):
            return jobs

        for result in organic_results:
            if not isinstance(result, dict):
                continue

            # Organic results are retained only when their actual hostname is
            # a supported application provider; Google redirect URLs fail this.
            url = result.get("link", "")
            application_options = self._extract_supported_application_options([], fallback_urls=[url])
            if not application_options:
                continue

            # Extract title
            title = result.get("title", "").strip()
            if not title:
                continue

            # Extract snippet/description
            description = result.get("snippet", "") or result.get("description", "") or ""

            # Extract company name from rich snippets or title heuristics
            company_name = self._extract_company_from_organic_result(result, title)

            # Extract location if available in rich snippets
            location = self._extract_location_from_organic_result(result)

            normalized = {
                "title": title,
                "company_name": company_name,
                "location": location,
                "description": description,
                "url": application_options[0]["url"],
                "application_options": application_options,
                "via": application_options[0]["provider"],
                "extensions": [],
                "job_id": "",
                "raw_data": dict(result),
            }
            jobs.append(normalized)

        return jobs

    def _extract_company_from_organic_result(self, result: Dict, title: str) -> str:
        """Extract company name from Google organic result."""
        # Try rich snippets / structured data
        if "rich_snippet" in result and isinstance(result["rich_snippet"], dict):
            rich = result["rich_snippet"]
            # Check for organization/organization name
            if rich.get("type") == "job_posting":
                if "hiring_organization" in rich and isinstance(rich["hiring_organization"], dict):
                    return rich["hiring_organization"].get("name", "")
                if "organization" in rich and isinstance(rich["organization"], dict):
                    return rich["organization"].get("name", "")

        # Try sitelinks or inline structured data
        if "sitelinks" in result and isinstance(result["sitelinks"], dict):
            inline = result["sitelinks"].get("inline", [])
            if inline and isinstance(inline, list):
                for link in inline:
                    if isinstance(link, dict) and "title" in link:
                        # Often the first sitelink is the company
                        return link["title"]

        # Fallback: heuristic from title
        # Common patterns: "Job Title at Company Name" or "Company Name - Job Title"
        patterns = [
            r"\s+at\s+([^-|]+?)(?:\s*[-|]\s*|\s*$)",  # "at Company Name"
            r"^([^-|]+?)\s*[-|]\s*",                   # "Company Name - "
            r"^([^-|]+?)\s+is hiring",                 # "Company Name is hiring"
        ]
        for pattern in patterns:
            match = re.search(pattern, title, re.IGNORECASE)
            if match:
                company = match.group(1).strip()
                # Filter out generic words
                if company.lower() not in GENERIC_TECH_WORDS and len(company) > 1:
                    return company

        return "Unknown"

    def _extract_location_from_organic_result(self, result: Dict) -> str:
        """Extract location from Google organic result rich snippets."""
        # Check rich snippets for job_posting location
        if "rich_snippet" in result and isinstance(result["rich_snippet"], dict):
            rich = result["rich_snippet"]
            if rich.get("type") == "job_posting":
                location = rich.get("job_location")
                if isinstance(location, dict):
                    parts = []
                    if location.get("address", {}).get("addressLocality"):
                        parts.append(location["address"]["addressLocality"])
                    if location.get("address", {}).get("addressRegion"):
                        parts.append(location["address"]["addressRegion"])
                    if location.get("address", {}).get("addressCountry"):
                        parts.append(location["address"]["addressCountry"])
                    return ", ".join(parts) if parts else ""
                elif isinstance(location, str):
                    return location

        # Check for displayed_location or similar fields
        for field in ["displayed_location", "location", "job_location"]:
            if field in result and result[field]:
                val = result[field]
                if isinstance(val, str):
                    return val
                elif isinstance(val, dict) and val.get("name"):
                    return val["name"]

        return ""

    def _is_valid_job_url(self, url: str) -> bool:
        """Validate job URL format."""
        try:
            parsed = urlparse(url)
            if not (parsed.scheme and parsed.netloc):
                return False
            # Must be HTTP/HTTPS
            if parsed.scheme not in ("http", "https"):
                return False
            # Allow Google Jobs redirect URLs (they contain /search?ibp=htl;jobs parameter)
            # These are Google search URLs that redirect to actual job postings
            query = parsed.query.lower()
            if "google.com" in parsed.netloc.lower() and "ibp=htl;jobs" in query:
                return True
            # Skip obvious non-job paths
            path = parsed.path.lower()
            if any(skip in path for skip in ["/login", "/signup", "/register", "/auth", "/search", "/jobs/search"]):
                return False
            return True
        except Exception:
            return False

    @staticmethod
    def _is_linkedin_job_url(url: str) -> bool:
        """Accept only direct LinkedIn job-detail URLs for LinkedIn searches."""
        try:
            parsed = urlparse(url)
            hostname = (parsed.hostname or "").lower()
            return (
                parsed.scheme in ("http", "https")
                and (hostname == "linkedin.com" or hostname.endswith(".linkedin.com"))
                and parsed.path.lower().startswith("/jobs/view/")
            )
        except Exception:
            return False

    @staticmethod
    def _url_matches_domain(url: str, domain: str) -> bool:
        """Match a result only when its URL is hosted on the requested job board."""
        try:
            hostname = (urlparse(url).hostname or "").lower().rstrip(".")
            expected = domain.lower().lstrip(".").rstrip(".")
            return bool(hostname and (hostname == expected or hostname.endswith(f".{expected}")))
        except (TypeError, ValueError):
            return False

    def _parse_serpapi_error(self, response) -> str:
        """Parse SerpAPI error response for meaningful error messages."""
        try:
            error_data = response.json()
            if isinstance(error_data, dict):
                # SerpAPI error format: {"error": "message", ...}
                return error_data.get("error") or error_data.get("message") or response.text[:200]
        except Exception:
            pass
        return response.text[:200] if response.text else f"HTTP {response.status_code}"

    def _classify_serpapi_error(self, status_code: int) -> str:
        """Classify SerpAPI error type for proper handling."""
        if status_code in (401, 403):
            return "authentication"
        elif status_code == 429:
            return "rate_limit"
        elif status_code >= 500:
            return "server_error"
        elif status_code == 400:
            return "invalid_parameters"
        elif status_code == 404:
            return "not_found"
        else:
            return "unknown"

    def _extract_company(self, entry: Dict) -> str:
        """Extract company name from RSS entry."""
        # Try various fields
        for field in ["company", "author", "publisher", "source"]:
            if entry.get(field):
                return entry[field]

        # Try to extract from title - handle "Company: Title" format
        title = entry.get("title", "")
        # Pattern: "Company: Title" or "Company - Title"
        match = re.search(r"^([^:|-]+)[:|-]\s", title)
        if match:
            return match.group(1).strip()

        # Pattern: "at Company" (original pattern)
        match = re.search(r"at\s+([^-|]+)", title, re.IGNORECASE)
        if match:
            return match.group(1).strip()

        return "Unknown"

    def _extract_jobs_from_api_response(self, data: Any, source: JobSource) -> List[Dict]:
        """Extract job list from various API response formats."""
        # Handle common formats
        if isinstance(data, list):
            return data

        if isinstance(data, dict):
            for key in ["jobs", "results", "data", "items", "postings"]:
                if key in data and isinstance(data[key], list):
                    return data[key]

            # Single job object
            return [data]

        return []

    async def _get_job_by_url(self, url: str) -> Optional[Job]:
        """Check if job already exists by URL."""
        result = await self.db.execute(select(Job).where(Job.url == url))
        return result.scalar_one_or_none()

    def _build_profile_keywords(self, profile: CandidateProfile) -> List[str]:
        """Build expanded keyword list from all profile signals."""
        keywords = set()

        # Technical skills (primary signal)
        for skill in (profile.technical_skills or []):
            skill_lower = skill.lower().strip()
            if skill_lower and skill_lower not in GENERIC_TECH_WORDS:
                keywords.add(skill_lower)

        # Target sectors (list of dicts: {"sector": "...", "example_companies": [...]})
        target_sectors = profile.target_sectors or []
        if isinstance(target_sectors, dict):
            sector_iter = target_sectors.keys()
        elif isinstance(target_sectors, list):
            sector_iter = [s.get("sector", "") for s in target_sectors if isinstance(s, dict)]
        else:
            sector_iter = []

        for sector in sector_iter:
            sector_lower = sector.lower().strip()
            if sector_lower:
                keywords.add(sector_lower)

        # Passions
        for passion in (profile.passions or []):
            passion_lower = passion.lower().strip()
            if passion_lower and passion_lower not in GENERIC_TECH_WORDS:
                keywords.add(passion_lower)

        # Experience titles - extract meaningful words
        for exp in (profile.experience or []):
            title = exp.get("title", "").lower().strip()
            if title:
                words = title.split()
                for word in words:
                    if len(word) > 3 and word not in GENERIC_TECH_WORDS:
                        keywords.add(word)

        # Education fields
        for edu in (profile.education or []):
            field = edu.get("field", "").lower().strip()
            if field:
                words = field.split()
                for word in words:
                    if len(word) > 3 and word not in GENERIC_TECH_WORDS:
                        keywords.add(word)

        return list(keywords)

    def _stage1_keyword_filter(self, job: Job, profile: CandidateProfile) -> Tuple[bool, List[str]]:
        """
        Stage 1: Fast keyword-based filter using expanded profile signals.
        Returns (passes_filter, matched_keywords).

        Logic:
        - If profile has no keywords → pass through to Stage 2
        - If job has >= min_hits meaningful keyword matches → pass
        - If job has 0 meaningful matches → pass through to Stage 2 (let AI decide)
        - If job has 1 to min_hits-1 matches → reject (insufficient signal)
        """
        keywords = self._build_profile_keywords(profile)

        if not keywords:
            # No profile keywords to match against - pass through to AI
            return True, []

        job_text = f"{job.title} {job.description or ''}".lower()
        hits = [kw for kw in keywords if kw in job_text]

        min_hits = settings.JOB_DISCOVERY_STAGE1_MIN_KEYWORD_HITS

        if len(hits) >= min_hits:
            return True, hits
        elif len(hits) == 0:
            # No matches at all - don't reject, let Stage 2 AI decide
            return True, []
        else:
            # Some matches but not enough - reject
            return False, hits

    async def _stage2_ai_relevance(self, job: Job, profile: CandidateProfile) -> Tuple[bool, float, str]:
        """
        Stage 2: Optional AI relevance check for Stage 1 passes.
        Returns (passes_filter, confidence, reason).
        """
        if not settings.JOB_DISCOVERY_USE_AI_RELEVANCE:
            return True, 1.0, "AI check disabled"

        try:
            result = await self.ai_integration.check_job_relevance(job, profile)
            threshold = settings.JOB_DISCOVERY_AI_CONFIDENCE_THRESHOLD
            passes = result.relevant and result.confidence >= threshold
            return passes, result.confidence, result.reason
        except Exception as e:
            logger.warning(f"Stage 2 AI relevance check failed for job {job.id}: {e}")
            # On AI failure, default to pass with low confidence to avoid blocking
            return True, 0.3, f"AI check error: {e}"

    async def _should_auto_save(self, job: Job, profile: CandidateProfile) -> Tuple[bool, Dict[str, Any]]:
        """
        Complete two-stage relevance pipeline.
        Returns (should_save, details_dict).
        """
        # Stage 1: Keyword filter
        stage1_pass, hits = self._stage1_keyword_filter(job, profile)
        if not stage1_pass:
            return False, {
                "stage": 1,
                "reason": f"Insufficient keyword hits ({len(hits)} < {settings.JOB_DISCOVERY_STAGE1_MIN_KEYWORD_HITS})",
                "matched_keywords": hits,
            }

        # Stage 2: AI relevance check
        stage2_pass, confidence, reason = await self._stage2_ai_relevance(job, profile)
        if not stage2_pass:
            return False, {
                "stage": 2,
                "reason": reason,
                "confidence": confidence,
                "matched_keywords": hits,
            }

        return True, {
            "stage": 2,
            "confidence": confidence,
            "reason": reason,
            "matched_keywords": hits,
        }

    async def run_discovery(self) -> Dict[str, Any]:
        """Run job discovery for all active sources."""
        self._searches_used = 0
        sources = await self.get_active_sources()
        if not sources:
            return {"status": "no_sources", "message": "No active job sources configured"}

        total_discovered = 0
        total_saved = 0
        saved_job_ids: List[str] = []
        errors = []
        warning = None
        raw_results_count = 0
        eligible_results_count = 0
        successful_searches = 0

        # Get user profile for auto-saving
        profile = await self.ai_integration.get_user_profile()

        if not profile:
            warning = (
                "No active candidate profile found. Jobs were discovered but not auto-saved. "
                "Create a profile at POST /api/v1/profiles to enable relevance-based auto-save."
            )

        for source in sources:
            try:
                # Update last_checked
                source.last_checked = datetime.now()
                await self.db.commit()

                discovered = await self.discover_jobs_from_source(source)
                total_discovered += len(discovered)
                if source.source_type == "search":
                    outcome = self._last_search_outcome or {}
                    raw_results_count += outcome.get("raw_results_count", 0)
                    eligible_results_count += outcome.get("eligible_results_count", len(discovered))
                    successful_searches += outcome.get("successful_searches", 0)
                    errors.extend(outcome.get("errors", []))

                # Auto-save relevant jobs if profile exists
                if profile and discovered:
                    for job in discovered:
                        should_save, details = await self._should_auto_save(job, profile)
                        if should_save:
                            if await self._save_job_if_new(job):
                                total_saved += 1
                                saved_job_ids.append(str(job.id))
                                logger.info(
                                    f"Auto-saved job {job.id} ({job.title} at {job.company}) "
                                    f"for user {self.user_id}: stage={details.get('stage')}, "
                                    f"confidence={details.get('confidence')}, "
                                    f"matched_keywords={details.get('matched_keywords')}"
                                )
                        else:
                            logger.debug(
                                f"Job {job.id} ({job.title}) filtered out: "
                                f"stage={details.get('stage')}, reason={details.get('reason')}"
                            )

            except SerpAPIError as e:
                logger.warning("Job discovery source failed: type=%s", e.error_type or "provider_error")
                errors.append({"type": e.error_type or "provider_error"})
            except Exception as e:
                logger.warning("Job discovery source failed: type=%s", type(e).__name__)
                errors.append({"type": "provider_error"})

        if errors and successful_searches:
            outcome_status = "partial"
        elif errors:
            outcome_status = "error"
        elif total_discovered == 0 and raw_results_count > 0:
            outcome_status = "no_eligible_jobs"
        elif total_discovered == 0:
            outcome_status = "no_results"
        else:
            outcome_status = "completed"

        return {
            "status": outcome_status,
            "sources_checked": len(sources),
            "jobs_discovered": total_discovered,
            "jobs_saved": total_saved,
            "raw_results_count": raw_results_count,
            "eligible_results_count": eligible_results_count or total_discovered,
            "searches_performed": self._searches_used,
            "saved_job_ids": saved_job_ids,
            "errors": errors,
            "warning": warning,
        }

    async def _create_provider_mapping(self, job: Job) -> bool:
        """Create ATS provider mapping for a job if detectable."""
        try:
            provider_registry = get_provider_registry(self.db)
            mapping = await provider_registry.detect_and_map_job(job)
            if mapping:
                logger.info(f"Created ATS mapping for job {job.id}: {mapping.provider_type} (confidence: {mapping.detection_confidence})")
                return True
        except Exception as e:
            logger.warning(f"Failed to create provider mapping for job {job.id}: {e}")
        return False

    async def _save_job_if_new(self, job: Job) -> bool:
        """Save job to user's saved jobs if not already saved."""
        # Check if already saved
        existing = await self.db.execute(
            select(SavedJob).where(
                SavedJob.user_id == self.user_id,
                SavedJob.job_id == job.id,
            )
        )
        if existing.scalar_one_or_none():
            return False

        saved_job = SavedJob(
            user_id=self.user_id,
            job_id=job.id,
            notes=f"Auto-discovered from {job.portal}",
            tags=["auto-discovered"],
        )
        self.db.add(saved_job)
        await self.db.commit()
        return True

    async def close(self):
        await self.ai_integration.close()


# Worker task for automated discovery
async def discover_jobs_task(ctx: dict, user_id: str) -> dict:
    """Background task to run automated job discovery for a user."""
    from app.core.database import get_worker_db_session

    logger.info(f"Starting automated job discovery for user: {user_id}")
    db = get_worker_db_session()
    try:
        service = JobDiscoveryService(db, UUID(user_id))
        result = await service.run_discovery()

        # Chain ranking task if jobs were saved
        if result.get("jobs_saved", 0) > 0:
            try:
                from arq import create_pool
                from arq.connections import RedisSettings
                redis = await create_pool(RedisSettings.from_dsn(settings.REDIS_URL))
                await redis.enqueue_job("rank_all_saved_jobs_task", user_id)
                await redis.close()
                logger.info(f"Enqueued rank_all_saved_jobs_task for user {user_id} after discovery")
            except Exception as e:
                logger.warning(f"Failed to enqueue ranking task after discovery: {e}")

        return result
    except Exception as e:
        logger.error(f"Job discovery failed: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        await db.close()
