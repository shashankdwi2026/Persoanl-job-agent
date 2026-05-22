from __future__ import annotations

import sys
from pathlib import Path

from job_agent.cli import run


PROJECT_DIR = Path(r"C:\Users\HP\Documents\Codex\2026-05-22\hey-i-want-to-build-a")


def main() -> None:
    no_pause = "--no-pause" in sys.argv
    print("Personal Job Agent")
    print("Searching jobs and creating today's reports...")
    run(PROJECT_DIR / "config.json", PROJECT_DIR / "reports")
    print("")
    print("Done. Reports are saved in:")
    print(PROJECT_DIR / "reports")
    if not no_pause:
        input("Press Enter to close this window.")


if __name__ == "__main__":
    main()
