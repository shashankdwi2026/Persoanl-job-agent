from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class CandidateConfig:
    name: str
    location: str
    resume_path: Path
    target_titles: list[str]
    skills: list[str]
    work_authorization: str = ""
    salary_min: int = 0


@dataclass(frozen=True)
class SearchConfig:
    provider: str | list[str]
    keywords: list[str]
    locations: list[str]
    remote_only: bool = False
    max_results: int = 50
    posted_within_days: int = 7


@dataclass(frozen=True)
class MatchingConfig:
    must_have_skills: list[str] = field(default_factory=list)
    nice_to_have_skills: list[str] = field(default_factory=list)
    negative_keywords: list[str] = field(default_factory=list)
    minimum_score: int = 55


@dataclass(frozen=True)
class AutomationConfig:
    run_time: str = "09:00"
    timezone: str = "local"
    task_name: str = "PersonalJobAgentDaily"


@dataclass(frozen=True)
class HttpJsonProviderConfig:
    endpoint: str = ""
    api_key_env: str = "JOB_API_KEY"
    headers: dict[str, str] = field(default_factory=dict)
    query_params: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ApiProviderConfig:
    api_key_env: str
    enabled: bool = False
    preview_only: bool = False


@dataclass(frozen=True)
class AppConfig:
    path: Path
    candidate: CandidateConfig
    search: SearchConfig
    matching: MatchingConfig
    automation: AutomationConfig
    http_json_provider: HttpJsonProviderConfig
    hasdata_indeed_provider: ApiProviderConfig
    theirstack_provider: ApiProviderConfig


def _require_list(data: dict[str, Any], key: str) -> list[str]:
    value = data.get(key, [])
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"{key} must be a list of strings")
    return value


def load_config(path: str | Path) -> AppConfig:
    config_path = Path(path).resolve()
    with config_path.open("r", encoding="utf-8") as file:
        raw = json.load(file)

    candidate_raw = raw.get("candidate", {})
    search_raw = raw.get("search", {})
    matching_raw = raw.get("matching", {})
    automation_raw = raw.get("automation", {})
    http_raw = raw.get("http_json_provider", {})
    hasdata_indeed_raw = raw.get("hasdata_indeed_provider", {})
    theirstack_raw = raw.get("theirstack_provider", {})

    resume_path = Path(candidate_raw.get("resume_path", "data/resume.txt"))
    if not resume_path.is_absolute():
        resume_path = (config_path.parent / resume_path).resolve()

    candidate = CandidateConfig(
        name=str(candidate_raw.get("name", "")),
        location=str(candidate_raw.get("location", "")),
        resume_path=resume_path,
        target_titles=_require_list(candidate_raw, "target_titles"),
        skills=_require_list(candidate_raw, "skills"),
        work_authorization=str(candidate_raw.get("work_authorization", "")),
        salary_min=int(candidate_raw.get("salary_min", 0)),
    )
    provider_value = search_raw.get("provider", "sample")
    if isinstance(provider_value, list):
        provider: str | list[str] = [str(item) for item in provider_value]
    else:
        provider = str(provider_value)

    search = SearchConfig(
        provider=provider,
        keywords=_require_list(search_raw, "keywords"),
        locations=_require_list(search_raw, "locations"),
        remote_only=bool(search_raw.get("remote_only", False)),
        max_results=int(search_raw.get("max_results", 50)),
        posted_within_days=int(search_raw.get("posted_within_days", 7)),
    )
    matching = MatchingConfig(
        must_have_skills=_require_list(matching_raw, "must_have_skills"),
        nice_to_have_skills=_require_list(matching_raw, "nice_to_have_skills"),
        negative_keywords=_require_list(matching_raw, "negative_keywords"),
        minimum_score=int(matching_raw.get("minimum_score", 55)),
    )
    automation = AutomationConfig(
        run_time=str(automation_raw.get("run_time", "09:00")),
        timezone=str(automation_raw.get("timezone", "local")),
        task_name=str(automation_raw.get("task_name", "PersonalJobAgentDaily")),
    )
    http_provider = HttpJsonProviderConfig(
        endpoint=str(http_raw.get("endpoint", "")),
        api_key_env=str(http_raw.get("api_key_env", "JOB_API_KEY")),
        headers=dict(http_raw.get("headers", {})),
        query_params=dict(http_raw.get("query_params", {})),
    )
    hasdata_indeed_provider = ApiProviderConfig(
        enabled=bool(hasdata_indeed_raw.get("enabled", False)),
        api_key_env=str(hasdata_indeed_raw.get("api_key_env", "HASDATA_API_KEY")),
    )
    theirstack_provider = ApiProviderConfig(
        enabled=bool(theirstack_raw.get("enabled", False)),
        api_key_env=str(theirstack_raw.get("api_key_env", "THEIRSTACK_API_KEY")),
        preview_only=bool(theirstack_raw.get("preview_only", False)),
    )

    return AppConfig(
        path=config_path,
        candidate=candidate,
        search=search,
        matching=matching,
        automation=automation,
        http_json_provider=http_provider,
        hasdata_indeed_provider=hasdata_indeed_provider,
        theirstack_provider=theirstack_provider,
    )
