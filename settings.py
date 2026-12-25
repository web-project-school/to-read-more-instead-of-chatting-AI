"""Single source of truth for all configurable backend settings."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any


@dataclass
class Settings:
    ai_domains: list[str] = field(
        default_factory=lambda: [
            "chatgpt.com",
            "claude.ai",
            "deepseek.com",
            "gemini.google.com",
        ]
    )
    daily_goal_minutes: float = 10.0
    grace_interval_minutes: float = 2.0
    max_chances: int = 3
    reminder_interval_min_minutes: int = 2
    reminder_interval_max_minutes: int = 5
    default_reminder_interval_minutes: int = 3
    reward_reminder_interval_minutes: int = 5
    honesty_tolerance_minutes: float = 0.5
    missing_response_claimed_minutes: float = 0.0
    excel_export_interval_minutes: int = 60
    pdf_reader_command: str = "Okular"
    target_processes: list[str] = field(default_factory=lambda: ["okular.exe"])
    excel_export_path: str = "./reading_progress.xlsx"
    database_path: str = "./reading_progress.db"
    reading_virtual_desktop_id: str | None = None
    reading_virtual_desktop_number: int | None = 1
    hide_popups_on_other_desktops: bool = True
    check_notification_interval_seconds: int = 10
    tracker_tick_interval_seconds: int = 1
    snooze_duration_seconds: int = 20
    daily_target_pages: int = 10
    total_reminder_variants: int = 6
    bridge_host: str = "127.0.0.1"
    bridge_port: int = 18765
    launch_at_startup: bool = False
    start_minimized: bool = True

    def extension_subset(self) -> dict[str, Any]:
        """Return only the settings needed by the browser extension."""
        return {
            "ai_domains": list(self.ai_domains),
            "default_reminder_interval_minutes": self.default_reminder_interval_minutes,
            "reward_reminder_interval_minutes": self.reward_reminder_interval_minutes,
            "reminder_interval_min_minutes": self.reminder_interval_min_minutes,
            "reminder_interval_max_minutes": self.reminder_interval_max_minutes,
            "missing_response_claimed_minutes": self.missing_response_claimed_minutes,
            "max_chances": self.max_chances,
            "daily_goal_minutes": self.daily_goal_minutes,
            "total_reminder_variants": self.total_reminder_variants,
        }

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class SettingsStore:
    """Load, update, and validate settings persisted as JSON."""

    def __init__(self, path: str | Path = "settings.json") -> None:
        self.path = Path(path)

    def load(self) -> Settings:
        if not self.path.exists():
            settings = Settings()
            self.validate_intervals(settings)
            self._write(settings)
            return settings

        raw = json.loads(self.path.read_text(encoding="utf-8"))
        valid_names = {f.name for f in fields(Settings)}
        filtered = {k: v for k, v in raw.items() if k in valid_names}
        settings = Settings(**filtered)
        self.validate_intervals(settings)
        return settings

    def update(self, key: str, value: Any) -> Settings:
        valid_names = {f.name for f in fields(Settings)}
        if key not in valid_names:
            raise KeyError(f"Unknown setting key: {key!r}")

        settings = self.load()
        setattr(settings, key, value)
        self.validate_intervals(settings)
        self._write(settings)
        return settings

    @staticmethod
    def validate_intervals(settings: Settings) -> None:
        if settings.reminder_interval_min_minutes <= 0:
            raise ValueError("reminder_interval_min_minutes must be > 0")
        if settings.reminder_interval_max_minutes < settings.reminder_interval_min_minutes:
            raise ValueError(
                "reminder_interval_max_minutes must be >= reminder_interval_min_minutes"
            )
        if not (
            settings.reminder_interval_min_minutes
            <= settings.default_reminder_interval_minutes
            <= settings.reminder_interval_max_minutes
        ):
            raise ValueError(
                "default_reminder_interval_minutes must be between min and max reminder intervals"
            )
        if settings.reward_reminder_interval_minutes <= 0:
            raise ValueError("reward_reminder_interval_minutes must be > 0")
        if settings.grace_interval_minutes <= 0:
            raise ValueError("grace_interval_minutes must be > 0")
        if settings.daily_goal_minutes <= 0:
            raise ValueError("daily_goal_minutes must be > 0")
        if settings.max_chances <= 0:
            raise ValueError("max_chances must be > 0")
        if settings.honesty_tolerance_minutes < 0:
            raise ValueError("honesty_tolerance_minutes must be >= 0")
        if settings.excel_export_interval_minutes <= 0:
            raise ValueError("excel_export_interval_minutes must be > 0")
        if settings.total_reminder_variants < 1:
            raise ValueError("total_reminder_variants must be >= 1")

    def _write(self, settings: Settings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(settings.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
