"""Domain data structures for reading sessions, daily progress, and policy decisions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from backend.protocol import DecisionType


@dataclass
class ReadingSession:
    id: str
    start_time: datetime
    end_time: datetime | None
    start_page: int
    end_page: int | None
    is_active: bool
    file_path: str = ""
    focused_seconds: float | None = None

    @property
    def date_str(self) -> str:
        return self.start_time.strftime("%Y-%m-%d")

    @property
    def pages_read(self) -> int:
        if self.end_page is None:
            return 0
        return max(0, (self.end_page - self.start_page) + 1)


@dataclass
class DailyProgress:
    date: str
    verified_minutes: float = 0.0
    goal_reached: bool = False
    chances_used: int = 0
    last_reminder_variant: int = 0


@dataclass(frozen=True)
class DecisionEnvelope:
    decision: DecisionType
    next_interval_minutes: int
    next_chances_used: int
    goal_reached: bool
    reward_minutes: float = 0.0
    reason: str = ""
