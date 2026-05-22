from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

from job_agent.models import MatchResult


def write_reports(results: list[MatchResult], output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    markdown_path = output_dir / f"job_report_{stamp}.md"
    csv_path = output_dir / f"job_report_{stamp}.csv"

    markdown_path.write_text(_render_markdown(results), encoding="utf-8")
    _write_csv(results, csv_path)
    return markdown_path, csv_path


def _render_markdown(results: list[MatchResult]) -> str:
    lines = [
        "# Daily Job Report",
        "",
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        f"Recommended jobs: {len(results)}",
        "",
    ]

    if not results:
        lines.append("No jobs met the configured minimum score today.")
        return "\n".join(lines) + "\n"

    for index, result in enumerate(results, start=1):
        job = result.job
        lines.extend(
            [
                f"## {index}. {job.title} - {job.company}",
                "",
                f"- Score: {result.score}/100",
                f"- Location: {job.location or 'Not listed'}",
                f"- Salary: {job.salary or 'Not listed'}",
                f"- Posted: {job.posted_at or 'Not listed'}",
                f"- Source: {job.source}",
                f"- URL: {job.url or 'Not listed'}",
                f"- Why: {'; '.join(result.reasons)}",
            ]
        )
        if result.cautions:
            lines.append(f"- Cautions: {'; '.join(result.cautions)}")
        lines.append("")
    return "\n".join(lines)


def _write_csv(results: list[MatchResult], path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "score",
                "title",
                "company",
                "location",
                "salary",
                "posted_at",
                "url",
                "source",
                "reasons",
                "cautions",
            ],
        )
        writer.writeheader()
        for result in results:
            job = result.job
            writer.writerow(
                {
                    "score": result.score,
                    "title": job.title,
                    "company": job.company,
                    "location": job.location,
                    "salary": job.salary,
                    "posted_at": job.posted_at,
                    "url": job.url,
                    "source": job.source,
                    "reasons": "; ".join(result.reasons),
                    "cautions": "; ".join(result.cautions),
                }
            )

