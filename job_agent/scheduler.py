from __future__ import annotations

import sys
from pathlib import Path

from job_agent.config import AppConfig


def windows_schtasks_command(config: AppConfig) -> str:
    python_exe = Path(sys.executable).resolve()
    project_dir = config.path.parent.resolve()
    argument = f'-m job_agent run --config "{config.path}"'
    return "\n".join(
        [
            f'$action = New-ScheduledTaskAction -Execute "{python_exe}" -Argument \'{argument}\' -WorkingDirectory "{project_dir}"',
            f'$trigger = New-ScheduledTaskTrigger -Daily -At {config.automation.run_time}',
            f'Register-ScheduledTask -TaskName "{config.automation.task_name}" -Action $action -Trigger $trigger -Description "Daily personal job agent run" -Force',
        ]
    )
