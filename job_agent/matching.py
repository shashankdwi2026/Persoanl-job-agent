from __future__ import annotations

import re

from job_agent.config import AppConfig
from job_agent.models import Job, MatchResult


def normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9+#. ]+", " ", text.lower())


def contains_term(haystack: str, term: str) -> bool:
    normalized_term = normalize(term).strip()
    if not normalized_term:
        return False
    if len(normalized_term) <= 3:
        return normalized_term in haystack.split()
    return normalized_term in haystack


def score_job(job: Job, resume_text: str, config: AppConfig) -> MatchResult:
    text = normalize(" ".join([job.title, job.company, job.location, job.description]))
    resume = normalize(resume_text)

    matched_skills = [skill for skill in config.candidate.skills if contains_term(text, skill)]
    resume_skills = [skill for skill in matched_skills if contains_term(resume, skill)]
    must_have_missing = [
        skill for skill in config.matching.must_have_skills if not contains_term(text, skill)
    ]
    nice_matches = [
        skill for skill in config.matching.nice_to_have_skills if contains_term(text, skill)
    ]
    title_matches = [
        title for title in config.candidate.target_titles if contains_term(normalize(job.title), title)
    ]
    negative_hits = [
        keyword for keyword in config.matching.negative_keywords if contains_term(text, keyword)
    ]

    score = 35
    score += min(len(matched_skills) * 5, 30)
    score += min(len(resume_skills) * 2, 10)
    score += len(nice_matches) * 4
    score += 15 if title_matches else 0
    score += 8 if "remote" in text and ("remote" in normalize(" ".join(config.search.locations)) or config.search.remote_only) else 0
    score -= len(must_have_missing) * 12
    score -= len(negative_hits) * 20
    score = max(0, min(100, score))

    reasons = []
    if title_matches:
        reasons.append(f"Title match: {', '.join(title_matches)}")
    if matched_skills:
        reasons.append(f"Skill overlap: {', '.join(matched_skills[:8])}")
    if nice_matches:
        reasons.append(f"Nice-to-have match: {', '.join(nice_matches)}")
    if not reasons:
        reasons.append("Limited keyword overlap; review manually before applying.")

    cautions = []
    if must_have_missing:
        cautions.append(f"Missing must-have keywords in posting: {', '.join(must_have_missing)}")
    if negative_hits:
        cautions.append(f"Negative keyword hit: {', '.join(negative_hits)}")

    return MatchResult(
        job=job,
        score=score,
        matched_skills=matched_skills,
        missing_must_haves=must_have_missing,
        reasons=reasons,
        cautions=cautions,
    )


def rank_jobs(jobs: list[Job], resume_text: str, config: AppConfig) -> list[MatchResult]:
    results = [score_job(job, resume_text, config) for job in jobs]
    filtered = [result for result in results if result.score >= config.matching.minimum_score]
    return sorted(filtered, key=lambda result: result.score, reverse=True)
