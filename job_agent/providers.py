from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request
from urllib.error import HTTPError
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any

from job_agent.config import AppConfig
from job_agent.models import Job


class JobProvider(ABC):
    @abstractmethod
    def search(self, config: AppConfig) -> list[Job]:
        raise NotImplementedError


class SampleProvider(JobProvider):
    def search(self, config: AppConfig) -> list[Job]:
        return [
            Job(
                title="Data Analyst",
                company="Northstar Health",
                location="Remote - United States",
                url="https://example.com/jobs/data-analyst",
                source="sample",
                posted_at="today",
                salary="$75,000 - $95,000",
                description=(
                    "Analyze operational data using SQL and Excel. Build Power BI dashboards, "
                    "partner with stakeholders, and communicate trends to business leaders."
                ),
            ),
            Job(
                title="Business Analyst",
                company="FinEdge Services",
                location="Chicago, IL",
                url="https://example.com/jobs/business-analyst",
                source="sample",
                posted_at="yesterday",
                salary="$70,000 - $88,000",
                description=(
                    "Gather requirements, document workflows, create Tableau dashboards, "
                    "and support reporting for finance and operations teams."
                ),
            ),
            Job(
                title="Principal Analytics Director",
                company="MegaCorp",
                location="New York, NY",
                url="https://example.com/jobs/principal-director",
                source="sample",
                posted_at="today",
                salary="$180,000+",
                description="Lead analytics strategy for a global team. Principal senior director role.",
            ),
        ][: config.search.max_results]


class HttpJsonProvider(JobProvider):
    """Generic JSON provider for approved job-search APIs.

    Expected response shapes:
    - a top-level list of jobs, or
    - an object with a `jobs`, `results`, or `data` list.
    """

    def search(self, config: AppConfig) -> list[Job]:
        provider_config = config.http_json_provider
        if not provider_config.endpoint:
            raise ValueError("http_json_provider.endpoint is required when provider is http_json")

        api_key = _get_api_key(provider_config.api_key_env)
        headers = dict(provider_config.headers)
        if api_key:
            headers.setdefault("Authorization", f"Bearer {api_key}")

        jobs: list[Job] = []
        for keyword in config.search.keywords:
            for location in config.search.locations:
                params = dict(provider_config.query_params)
                params.update(
                    {
                        "q": keyword,
                        "query": keyword,
                        "location": location,
                        "limit": str(config.search.max_results),
                    }
                )
                url = provider_config.endpoint
                separator = "&" if "?" in url else "?"
                url = f"{url}{separator}{urllib.parse.urlencode(params)}"

                request = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(request, timeout=30) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                jobs.extend(_parse_jobs(payload, source="http_json"))

        return _dedupe_jobs(jobs)[: config.search.max_results]


class HimalayasProvider(JobProvider):
    def search(self, config: AppConfig) -> list[Job]:
        jobs: list[Job] = []
        per_query_limit = min(20, max(1, config.search.max_results))
        for keyword in config.search.keywords:
            params = {
                "q": keyword,
                "sort": "recent",
                "page": "1",
            }
            if _looks_us_focused(config.search.locations):
                params["country"] = "US"
            url = "https://himalayas.app/jobs/api/search?" + urllib.parse.urlencode(params)
            payload = _get_json(url)
            for row in payload.get("jobs", [])[:per_query_limit]:
                if not isinstance(row, dict):
                    continue
                location = _format_himalayas_location(row)
                salary = _format_himalayas_salary(row)
                description = _strip_html(
                    " ".join(
                        [
                            str(row.get("excerpt") or ""),
                            str(row.get("description") or ""),
                            " ".join(row.get("categories") or []),
                            " ".join(row.get("parentCategories") or []),
                        ]
                    )
                )
                jobs.append(
                    Job(
                        title=str(row.get("title") or ""),
                        company=str(row.get("companyName") or ""),
                        location=location,
                        url=str(row.get("applicationLink") or ""),
                        description=description,
                        source="himalayas",
                        posted_at=_format_timestamp(row.get("pubDate")),
                        salary=salary,
                    )
                )
        return _dedupe_jobs([job for job in jobs if job.title and job.company])[: config.search.max_results]


class ArbeitnowProvider(JobProvider):
    def search(self, config: AppConfig) -> list[Job]:
        payload = _get_json("https://arbeitnow.com/api/job-board-api")
        rows = payload.get("data", []) if isinstance(payload, dict) else payload
        jobs: list[Job] = []
        keywords = [keyword.lower() for keyword in config.search.keywords]
        for row in rows:
            if not isinstance(row, dict):
                continue
            title = str(row.get("title") or "")
            description = _strip_html(str(row.get("description") or ""))
            tags = " ".join(str(tag) for tag in row.get("tags") or [])
            haystack = " ".join([title, description, tags]).lower()
            if keywords and not any(keyword in haystack for keyword in keywords):
                continue
            remote = row.get("remote")
            if config.search.remote_only and not remote:
                continue
            location = str(row.get("location") or "Remote" if remote else "")
            jobs.append(
                Job(
                    title=title,
                    company=str(row.get("company_name") or row.get("company") or ""),
                    location=location,
                    url=str(row.get("url") or ""),
                    description=" ".join([description, tags]).strip(),
                    source="arbeitnow",
                    posted_at=_format_timestamp(row.get("created_at") or row.get("date")),
                    salary="",
                )
            )
        return _dedupe_jobs([job for job in jobs if job.title and job.company])[: config.search.max_results]


class HasDataIndeedProvider(JobProvider):
    def search(self, config: AppConfig) -> list[Job]:
        provider_config = config.hasdata_indeed_provider
        api_key = _get_api_key(provider_config.api_key_env)
        if not api_key:
            raise ValueError(f"{provider_config.api_key_env} is required for Indeed via HasData")

        jobs: list[Job] = []
        for keyword in config.search.keywords:
            for location in config.search.locations:
                params = {
                    "keyword": keyword,
                    "location": location,
                    "sort": "date",
                    "domain": "www.indeed.com",
                }
                url = "https://api.hasdata.com/scrape/indeed/listing?" + urllib.parse.urlencode(params)
                payload = _get_json(
                    url,
                    headers={
                        "Content-Type": "application/json",
                        "x-api-key": api_key,
                    },
                )
                jobs.extend(_parse_jobs(payload, source="indeed_hasdata"))
        return _dedupe_jobs(jobs)[: config.search.max_results]


class TheirStackProvider(JobProvider):
    def __init__(self, source_domains: list[str] | None = None, source_name: str = "theirstack") -> None:
        self.source_domains = source_domains or []
        self.source_name = source_name

    def search(self, config: AppConfig) -> list[Job]:
        provider_config = config.theirstack_provider
        api_key = _get_api_key(provider_config.api_key_env)
        if not api_key:
            raise ValueError(f"{provider_config.api_key_env} is required for {self.source_name}")

        payload: dict[str, Any] = {
            "job_title_or": config.search.keywords,
            "job_description_contains_or": config.matching.must_have_skills,
            "posted_at_max_age_days": config.search.posted_within_days,
            "limit": min(max(config.search.max_results, 1), 25),
            "page": 0,
            "blur_company_data": provider_config.preview_only,
        }
        country_codes = _country_codes_from_locations(config.search.locations)
        if country_codes:
            payload["job_country_code_or"] = country_codes
        if config.search.remote_only:
            payload["remote"] = True
        if self.source_domains:
            payload["url_domain_or"] = self.source_domains

        response = _post_json(
            "https://api.theirstack.com/v1/jobs/search",
            payload,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
        )
        rows = response.get("data", []) if isinstance(response, dict) else []
        jobs: list[Job] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            jobs.append(
                Job(
                    title=str(row.get("job_title") or row.get("title") or row.get("normalized_title") or ""),
                    company=str(row.get("company") or ""),
                    location=str(row.get("short_location") or row.get("long_location") or row.get("country") or ""),
                    url=str(row.get("url") or row.get("source_url") or ""),
                    description=_strip_html(str(row.get("description") or "")),
                    source=self.source_name,
                    posted_at=str(row.get("date_posted") or row.get("date_reposted") or ""),
                    salary=str(row.get("salary_string") or _format_theirstack_salary(row)),
                )
            )
        return _dedupe_jobs([job for job in jobs if job.title and job.company])[: config.search.max_results]


class RealJobsProvider(JobProvider):
    def search(self, config: AppConfig) -> list[Job]:
        providers: list[JobProvider] = [HimalayasProvider(), ArbeitnowProvider()]
        if config.hasdata_indeed_provider.enabled:
            providers.append(HasDataIndeedProvider())
        if config.theirstack_provider.enabled:
            providers.append(TheirStackProvider())
        jobs: list[Job] = []
        errors: list[str] = []
        for provider in providers:
            try:
                jobs.extend(provider.search(config))
            except Exception as exc:
                errors.append(f"{provider.__class__.__name__}: {exc}")
        if not jobs and errors:
            raise RuntimeError("All real job providers failed: " + "; ".join(errors))
        return _dedupe_jobs(jobs)[: config.search.max_results]


class CombinedProvider(JobProvider):
    def __init__(self, providers: list[JobProvider]) -> None:
        self.providers = providers

    def search(self, config: AppConfig) -> list[Job]:
        jobs: list[Job] = []
        errors: list[str] = []
        for provider in self.providers:
            try:
                jobs.extend(provider.search(config))
            except Exception as exc:
                errors.append(f"{provider.__class__.__name__}: {exc}")
        if not jobs and errors:
            raise RuntimeError("All configured providers failed: " + "; ".join(errors))
        if errors:
            print("Provider warnings: " + "; ".join(errors))
        return _dedupe_jobs(jobs)[: config.search.max_results]


def get_provider(name: str | list[str]) -> JobProvider:
    if isinstance(name, list):
        return CombinedProvider([get_provider(item) for item in name])

    normalized = name.lower().strip()
    if normalized == "sample":
        return SampleProvider()
    if normalized == "http_json":
        return HttpJsonProvider()
    if normalized == "himalayas":
        return HimalayasProvider()
    if normalized == "arbeitnow":
        return ArbeitnowProvider()
    if normalized == "real":
        return RealJobsProvider()
    if normalized == "indeed":
        return HasDataIndeedProvider()
    if normalized == "naukri":
        return TheirStackProvider(source_domains=["naukri.com"], source_name="naukri_theirstack")
    if normalized == "theirstack":
        return TheirStackProvider()
    raise ValueError(f"Unknown provider: {name}")


def _parse_jobs(payload: Any, source: str) -> list[Job]:
    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict):
        rows = (
            payload.get("jobs")
            or payload.get("results")
            or payload.get("data")
            or payload.get("items")
            or []
        )
    else:
        rows = []

    jobs = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        title = str(row.get("title") or row.get("job_title") or row.get("name") or row.get("position") or "")
        company = str(row.get("company") or row.get("company_name") or row.get("employer") or "")
        location = str(row.get("location") or row.get("job_location") or row.get("city") or "")
        url = str(row.get("url") or row.get("job_url") or row.get("apply_url") or row.get("link") or "")
        description = str(row.get("description") or row.get("job_description") or row.get("snippet") or row.get("summary") or "")
        if not title or not company:
            continue
        jobs.append(
            Job(
                title=title,
                company=company,
                location=location,
                url=url,
                description=description,
                source=source,
                posted_at=str(row.get("posted_at") or row.get("date_posted") or ""),
                salary=str(row.get("salary") or row.get("salary_range") or row.get("salary_string") or ""),
            )
        )
    return jobs


def _dedupe_jobs(jobs: list[Job]) -> list[Job]:
    seen = set()
    deduped = []
    for job in jobs:
        key = (job.title.lower(), job.company.lower(), job.location.lower(), job.url.lower())
        if key in seen:
            continue
        seen.add(key)
        deduped.append(job)
    return deduped


def _get_json(url: str, headers: dict[str, str] | None = None) -> Any:
    request_headers = {
        "Accept": "application/json",
        "User-Agent": "PersonalJobAgent/0.1 (+local job search assistant)",
    }
    request_headers.update(headers or {})
    request = urllib.request.Request(
        url,
        headers=request_headers,
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def _get_api_key(env_name: str) -> str:
    value = os.environ.get(env_name, "").strip()
    if not value or value.lower().startswith("put_your_") or value.lower().startswith("your_"):
        return ""
    return value


def _post_json(url: str, payload: dict[str, Any], headers: dict[str, str]) -> Any:
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} from API: {detail[:500]}") from exc


def _strip_html(value: str) -> str:
    without_tags = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", without_tags).strip()


def _format_timestamp(value: Any) -> str:
    if value is None or value == "":
        return ""
    if isinstance(value, (int, float)):
        seconds = value / 1000 if value > 10_000_000_000 else value
        return datetime.fromtimestamp(seconds, tz=timezone.utc).strftime("%Y-%m-%d")
    return str(value)


def _format_himalayas_location(row: dict[str, Any]) -> str:
    restrictions = row.get("locationRestrictions") or []
    if not restrictions:
        return "Remote - Worldwide"
    names = [str(item.get("name") or item.get("alpha2") or "") for item in restrictions if isinstance(item, dict)]
    visible_names = [name for name in names if name]
    if not visible_names:
        return "Remote - Worldwide"
    return "Remote - " + ", ".join(visible_names)


def _format_himalayas_salary(row: dict[str, Any]) -> str:
    min_salary = row.get("minSalary")
    max_salary = row.get("maxSalary")
    currency = row.get("currency") or ""
    if min_salary and max_salary:
        return f"{currency} {int(min_salary):,} - {int(max_salary):,}".strip()
    if min_salary:
        return f"{currency} {int(min_salary):,}+".strip()
    if max_salary:
        return f"Up to {currency} {int(max_salary):,}".strip()
    return ""


def _looks_us_focused(locations: list[str]) -> bool:
    text = " ".join(locations).lower()
    return any(term in text for term in ["united states", "usa", "u.s.", "us"])


def _country_codes_from_locations(locations: list[str]) -> list[str]:
    text = " ".join(locations).lower()
    codes = []
    if any(term in text for term in ["india", "noida", "delhi", "gurgaon", "gurugram", "bangalore", "bengaluru", "mumbai", "pune", "hyderabad"]):
        codes.append("IN")
    if any(term in text for term in ["united states", "usa", "u.s.", "new york", "california", "texas"]):
        codes.append("US")
    return codes


def _format_theirstack_salary(row: dict[str, Any]) -> str:
    min_salary = row.get("min_annual_salary_usd")
    max_salary = row.get("max_annual_salary_usd")
    if min_salary and max_salary:
        return f"USD {int(min_salary):,} - {int(max_salary):,}"
    if min_salary:
        return f"USD {int(min_salary):,}+"
    if max_salary:
        return f"Up to USD {int(max_salary):,}"
    return ""
