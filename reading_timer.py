"""Reading session timer calculations."""

from __future__ import annotations

import uuid
from datetime import datetime

from backend.models import ReadingSession


class ReadingTimer:
    """Start, finish, and measure reading sessions."""

    def start(
        self,
        start_page: int,
        now: datetime | None = None,
        file_path: str = "",
    ) -> ReadingSession:
        ts = now or datetime.now()
        return ReadingSession(
            id=str(uuid.uuid4()),
            start_time=ts,
            end_time=None,
            start_page=int(start_page),
            end_page=None,
            is_active=True,
            file_path=file_path,
        )

    def finish(
        self,
        session: ReadingSession,
        end_page: int,
        now: datetime | None = None,
        focused_seconds: float | None = None,
    ) -> ReadingSession:
        ts = now or datetime.now()
        return ReadingSession(
            id=session.id,
            start_time=session.start_time,
            end_time=ts,
            start_page=session.start_page,
            end_page=int(end_page),
            is_active=False,
            file_path=session.file_path,
            focused_seconds=focused_seconds,
        )

    def elapsed_minutes(
        self,
        session: ReadingSession,
        now: datetime | None = None,
    ) -> float:
        if session.focused_seconds is not None:
            return max(0.0, session.focused_seconds / 60.0)
        end = now or session.end_time or datetime.now()
        delta_seconds = (end - session.start_time).total_seconds()
        return max(0.0, delta_seconds / 60.0)
