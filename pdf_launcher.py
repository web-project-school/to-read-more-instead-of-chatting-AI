"""Launch, reuse, and detect the active PDF reader window (inspired by trackerV3/V4)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

try:
    import psutil
    import pygetwindow as gw
    import win32process

    HAS_WIN_WINDOW_DETECT = True
except ImportError:
    psutil = None  # type: ignore[assignment]
    gw = None  # type: ignore[assignment]
    win32process = None  # type: ignore[assignment]
    HAS_WIN_WINDOW_DETECT = False


def _reader_image_name(reader_cmd: str) -> str:
    """Extract the executable image name for process matching."""
    name = Path(reader_cmd).name.strip()
    if not name:
        return ""
    if os.name == "nt" and not name.lower().endswith(".exe"):
        return f"{name}.exe"
    return name


class PdfReaderLauncher:
    """Open/reuse a PDF reader at a page and detect whether it is running or active."""

    def build_args(
        self,
        reader_cmd: str,
        file_path: str | Path,
        page: int,
    ) -> list[str]:
        path_str = str(file_path)
        lower_cmd = reader_cmd.lower()

        if "okular" in lower_cmd:
            return [reader_cmd, "--unique", "-p", str(page), path_str]
        if "sumatrapdf" in lower_cmd:
            return [reader_cmd, "-reuse-instance", "-page", str(page), path_str]
        if "evince" in lower_cmd:
            return [reader_cmd, f"--page-index={page}", path_str]
        return [reader_cmd, path_str]

    def is_reader_active_and_visible(self, target_processes: list[str]) -> bool:
        """Return True if the foreground window belongs to one of target_processes."""
        if not HAS_WIN_WINDOW_DETECT or not target_processes:
            return False
        try:
            active_win = gw.getActiveWindow()
            if not active_win or not getattr(active_win, "_hWnd", None):
                return False
            _, pid = win32process.GetWindowThreadProcessId(active_win._hWnd)
            process_name = psutil.Process(pid).name().lower()
            normalized = {p.lower() for p in target_processes}
            return process_name in normalized
        except Exception:
            return False

    def is_running(self, reader_cmd: str) -> bool:
        """Return True if the configured PDF reader process is currently running."""
        image_name = _reader_image_name(reader_cmd)
        if not image_name:
            return False

        if os.name == "nt":
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            result = subprocess.run(
                ["tasklist", "/FI", f"IMAGENAME eq {image_name}", "/NH"],
                capture_output=True,
                text=True,
                check=False,
                creationflags=creationflags,
            )
            return image_name.lower() in (result.stdout or "").lower()

        result = subprocess.run(
            ["pgrep", "-fi", image_name],
            capture_output=True,
            text=True,
            check=False,
        )
        return result.returncode == 0

    def open_at_page(
        self,
        reader_cmd: str,
        file_path: str | Path,
        page: int,
    ) -> subprocess.Popen[bytes]:
        """Open a PDF at the requested page without blocking or binding stdio."""
        args = self.build_args(reader_cmd, file_path, page)
        kwargs: dict[str, object] = {
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
        }
        if os.name == "nt":
            kwargs["creationflags"] = (
                getattr(subprocess, "DETACHED_PROCESS", 0)
                | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            )
        else:
            kwargs["start_new_session"] = True

        return subprocess.Popen(args, **kwargs)  # type: ignore[arg-type]
