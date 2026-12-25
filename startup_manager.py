"""Manage automatic Windows startup via Task Scheduler (schtasks)."""

from __future__ import annotations

import logging
import subprocess
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

DEFAULT_TASK_NAME = "ReadInsteadOfChattingAI"


def get_app_base_dir() -> Path:
    """Return the folder containing the frozen exe, or the current working directory."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path.cwd().resolve()


def build_startup_command(minimized: bool = True) -> str:
    """Return the exact command line to register in Windows Task Scheduler."""
    flag = " --minimized" if minimized else ""
    python_exe = Path(sys.executable).resolve()
    pythonw = python_exe.with_name("pythonw.exe")
    runner = pythonw if pythonw.exists() else python_exe
    return f'"{runner}" -m backend.main{flag}'


class StartupTaskManager:
    """Register, unregister, and query a Windows Task Scheduler ONLOGON task."""

    def __init__(self, task_name: str = DEFAULT_TASK_NAME) -> None:
        self.task_name = task_name

    def is_enabled(self) -> bool:
        """Return True if the Task Scheduler entry currently exists."""
        result = subprocess.run(
            ["schtasks", "/Query", "/TN", self.task_name],
            capture_output=True,
            text=True,
            check=False,
        )
        return result.returncode == 0

    def enable(self, minimized: bool = True) -> None:
        """Create or update the ONLOGON scheduled task for the current user."""
        command = build_startup_command(minimized=minimized)
        result = subprocess.run(
            [
                "schtasks",
                "/Create",
                "/TN",
                self.task_name,
                "/TR",
                command,
                "/SC",
                "ONLOGON",
                "/RL",
                "LIMITED",
                "/F",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            err = (result.stderr or result.stdout or "Unknown schtasks error").strip()
            raise RuntimeError(f"Failed to register startup task: {err}")
        logger.info("Registered startup task %r -> %s", self.task_name, command)

    def disable(self) -> None:
        """Delete the scheduled task if it exists."""
        if not self.is_enabled():
            return
        result = subprocess.run(
            ["schtasks", "/Delete", "/TN", self.task_name, "/F"],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            err = (result.stderr or result.stdout or "Unknown schtasks error").strip()
            raise RuntimeError(f"Failed to remove startup task: {err}")
        logger.info("Removed startup task %r", self.task_name)

    def set_enabled(self, enabled: bool, minimized: bool = True) -> None:
        if enabled:
            self.enable(minimized=minimized)
        else:
            self.disable()
