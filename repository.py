"""SQLite repository for reading sessions and daily progress."""

from __future__ import annotations

import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from backend.models import DailyProgress, ReadingSession


class ReadingRepository:
    """Thread-safe SQL operations for reading sessions and daily state."""

    def __init__(self, db_path: str | Path = "reading_progress.db") -> None:
        self.db_path = Path(db_path)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS reading_sessions (
                    id TEXT PRIMARY KEY,
                    session_date TEXT NOT NULL,
                    start_time TEXT NOT NULL,
                    end_time TEXT,
                    start_page INTEGER NOT NULL,
                    end_page INTEGER,
                    is_active INTEGER NOT NULL,
                    file_path TEXT NOT NULL DEFAULT '',
                    focused_seconds REAL
                )
                """
            )
            # Lightweight migration for pre-existing DBs without focused_seconds
            cols = {
                row["name"]
                for row in self._conn.execute("PRAGMA table_info(reading_sessions)").fetchall()
            }
            if "focused_seconds" not in cols:
                self._conn.execute(
                    "ALTER TABLE reading_sessions ADD COLUMN focused_seconds REAL"
                )

            self._conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_sessions_date
                ON reading_sessions(session_date)
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS daily_progress (
                    date TEXT PRIMARY KEY,
                    verified_minutes REAL NOT NULL DEFAULT 0.0,
                    goal_reached INTEGER NOT NULL DEFAULT 0,
                    chances_used INTEGER NOT NULL DEFAULT 0,
                    last_reminder_variant INTEGER NOT NULL DEFAULT 0
                )
                """
            )

    def save_session(self, session: ReadingSession) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO reading_sessions (
                    id, session_date, start_time, end_time,
                    start_page, end_page, is_active, file_path, focused_seconds
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    session_date = excluded.session_date,
                    start_time = excluded.start_time,
                    end_time = excluded.end_time,
                    start_page = excluded.start_page,
                    end_page = excluded.end_page,
                    is_active = excluded.is_active,
                    file_path = excluded.file_path,
                    focused_seconds = excluded.focused_seconds
                """,
                (
                    session.id,
                    session.date_str,
                    session.start_time.isoformat(),
                    session.end_time.isoformat() if session.end_time else None,
                    session.start_page,
                    session.end_page,
                    1 if session.is_active else 0,
                    session.file_path,
                    session.focused_seconds,
                ),
            )

    def list_sessions_by_date(self, date_str: str) -> list[ReadingSession]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT * FROM reading_sessions
                WHERE session_date = ?
                ORDER BY start_time ASC
                """,
                (date_str,),
            ).fetchall()
        return [self._row_to_session(row) for row in rows]

    def list_all_sessions_for_export(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT
                    id, session_date, start_time, end_time,
                    start_page, end_page, is_active, file_path, focused_seconds
                FROM reading_sessions
                ORDER BY session_date DESC, start_time ASC
                """
            ).fetchall()
        records: list[dict[str, Any]] = []
        for row in rows:
            start = datetime.fromisoformat(row["start_time"])
            end = datetime.fromisoformat(row["end_time"]) if row["end_time"] else None
            focused = row["focused_seconds"]
            if focused is not None:
                duration = float(focused) / 60.0
            elif end is not None:
                duration = (end - start).total_seconds() / 60.0
            else:
                duration = 0.0
            pages = (
                max(0, (row["end_page"] - row["start_page"]) + 1)
                if row["end_page"] is not None
                else 0
            )
            records.append(
                {
                    "id": row["id"],
                    "date": row["session_date"],
                    "start_time": row["start_time"],
                    "end_time": row["end_time"] or "",
                    "duration_minutes": round(duration, 2),
                    "start_page": row["start_page"],
                    "end_page": row["end_page"] if row["end_page"] is not None else "",
                    "pages_read": pages,
                    "is_active": bool(row["is_active"]),
                    "file_path": row["file_path"],
                }
            )
        return records

    def load_daily_progress(self, date_str: str) -> DailyProgress:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM daily_progress WHERE date = ?",
                (date_str,),
            ).fetchone()
        if row is None:
            return DailyProgress(date=date_str)
        return DailyProgress(
            date=row["date"],
            verified_minutes=float(row["verified_minutes"]),
            goal_reached=bool(row["goal_reached"]),
            chances_used=int(row["chances_used"]),
            last_reminder_variant=int(row["last_reminder_variant"]),
        )

    def save_daily_progress(self, progress: DailyProgress) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO daily_progress (
                    date, verified_minutes, goal_reached, chances_used, last_reminder_variant
                ) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(date) DO UPDATE SET
                    verified_minutes = excluded.verified_minutes,
                    goal_reached = excluded.goal_reached,
                    chances_used = excluded.chances_used,
                    last_reminder_variant = excluded.last_reminder_variant
                """,
                (
                    progress.date,
                    progress.verified_minutes,
                    1 if progress.goal_reached else 0,
                    progress.chances_used,
                    progress.last_reminder_variant,
                ),
            )

    def get_active_session(self) -> ReadingSession | None:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT * FROM reading_sessions
                WHERE is_active = 1
                ORDER BY start_time DESC
                LIMIT 1
                """
            ).fetchone()
        return self._row_to_session(row) if row else None

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    @staticmethod
    def _row_to_session(row: sqlite3.Row) -> ReadingSession:
        return ReadingSession(
            id=row["id"],
            start_time=datetime.fromisoformat(row["start_time"]),
            end_time=datetime.fromisoformat(row["end_time"]) if row["end_time"] else None,
            start_page=int(row["start_page"]),
            end_page=int(row["end_page"]) if row["end_page"] is not None else None,
            is_active=bool(row["is_active"]),
            file_path=row["file_path"] or "",
            focused_seconds=float(row["focused_seconds"])
            if row["focused_seconds"] is not None
            else None,
        )
