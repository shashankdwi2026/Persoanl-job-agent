from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from job_agent.config import load_config
from job_agent.env import load_env_file
from job_agent.matching import rank_jobs
from job_agent.providers import get_provider
from job_agent.reporting import write_reports
from job_agent.resume import load_resume_text
from job_agent.scheduler import windows_schtasks_command


def main() -> None:
    parser = argparse.ArgumentParser(prog="job_agent")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Search, rank, and report matching jobs")
    run_parser.add_argument("--config", default="config.json")
    run_parser.add_argument("--reports-dir", default="reports")

    init_parser = subparsers.add_parser("init-config", help="Create config.json from the example")
    init_parser.add_argument("--target", default="config.json")

    schedule_parser = subparsers.add_parser(
        "schedule-windows", help="Print a Windows Task Scheduler command"
    )
    schedule_parser.add_argument("--config", default="config.json")

    args = parser.parse_args()

    if args.command == "init-config":
        init_config(Path(args.target))
        return
    if args.command == "run":
        run(Path(args.config), Path(args.reports_dir))
        return
    if args.command == "schedule-windows":
        config = load_config(args.config)
        print(windows_schtasks_command(config))
        return


def init_config(target: Path) -> None:
    source = Path("config.example.json")
    if target.exists():
        raise FileExistsError(f"{target} already exists")
    shutil.copyfile(source, target)
    print(f"Created {target}. Edit it with your details before running the agent.")


def run(config_path: Path, reports_dir: Path) -> None:
    resolved_config_path = config_path.resolve()
    load_env_file(resolved_config_path.parent / ".env")
    config = load_config(resolved_config_path)
    resume_text = load_resume_text(config.candidate.resume_path)
    provider = get_provider(config.search.provider)
    jobs = provider.search(config)
    results = rank_jobs(jobs, resume_text, config)
    markdown_path, csv_path = write_reports(results, reports_dir)
    print(f"Scanned jobs: {len(jobs)}")
    print(f"Recommended jobs: {len(results)}")
    print(f"Markdown report: {markdown_path}")
    print(f"CSV report: {csv_path}")


if __name__ == "__main__":
    main()
