from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Job:
    title: str
    company: str
    location: str
    url: str
    description: str
    source: str
    posted_at: str = ""
    salary: str = ""
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class MatchResult:
    job: Job
    score: int
    matched_skills: list[str]
    missing_must_haves: list[str]
    reasons: list[str]
    cautions: list[str]

