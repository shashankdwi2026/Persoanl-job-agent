from __future__ import annotations

from pathlib import Path


def load_resume_text(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(
            f"Resume file not found: {path}. Create it from data/resume.example.txt."
        )
    if path.suffix.lower() not in {".txt", ".md"}:
        raise ValueError(
            "This starter version reads .txt or .md resumes. Export your resume text to data/resume.txt."
        )
    return path.read_text(encoding="utf-8")

