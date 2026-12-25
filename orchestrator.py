"""Python orchestration layer wiring repository, timer, policy, exporter, and desktop guard."""

from __future__ import annotations

import logging
import threading
from datetime import datetime
from typing import Any

from backend.desktop_guard import DesktopVisibilityGuard
from backend.excel_exporter import ExcelExporter
from backend.honesty_verifier import HonestyVerifier
from backend.models import DailyProgress, ReadingSession
from backend.pdf_launcher import PdfReaderLauncher
from backend.policy_engine import TabPolicyEngine
from backend.protocol import (
    ConfigRequested,
    ConfigSynced,
    EnforceDecision,
    IncomingMessage,
    ReminderSubmitted,
    TabClosedByUser,
)
from backend.reading_timer import ReadingTimer
from backend.repository import ReadingRepository
from backend.settings import Settings, SettingsStore
from backend.variant_picker import ReminderVariantPicker

logger = logging.getLogger(__name__)


def today_str(now: datetime | None = None) -> str:
    return (now or datetime.now()).strftime("%Y-%m-%d")


class AppOrchestrator:
    """Coordinates bridge messages, reading sessions, policy enforcement, and Excel exports."""

    def __init__(
        self,
        settings_store: SettingsStore | None = None,
        repo: ReadingRepository | None = None,
        timer: ReadingTimer | None = None,
        verifier: HonestyVerifier | None = None,
        policy: TabPolicyEngine | None = None,
        exporter: ExcelExporter | None = None,
        variant_picker: ReminderVariantPicker | None = None,
        pdf_launcher: PdfReaderLauncher | None = None,
        desktop_guard: DesktopVisibilityGuard | None = None,
    ) -> None:
        self.settings_store = settings_store or SettingsStore()
        self.settings: Settings = self.settings_store.load()
        self.repo = repo or ReadingRepository(self.settings.database_path)
        self.timer = timer or ReadingTimer()
        self.verifier = verifier or HonestyVerifier()
        self.policy = policy or TabPolicyEngine(self.verifier)
        self.exporter = exporter or ExcelExporter()
        self.variant_picker = variant_picker or ReminderVariantPicker()
        self.pdf_launcher = pdf_launcher or PdfReaderLauncher()
        self.desktop_guard = desktop_guard or DesktopVisibilityGuard()
        self._lock = threading.RLock()
        self._active_session: ReadingSession | None = self.repo.get_active_session()
        self._stop_event = threading.Event()
        self._export_thread: threading.Thread | None = None

    def reload_settings(self) -> Settings:
        with self._lock:
            self.settings = self.settings_store.load()
            return self.settings

    def update_setting(self, key: str, value: Any) -> Settings:
        with self._lock:
            self.settings = self.settings_store.update(key, value)
            return self.settings

    def compute_verified_minutes(
        self,
        date_str: str,
        now: datetime | None = None,
    ) -> float:
        ts = now or datetime.now()
        with self._lock:
            sessions = self.repo.list_sessions_by_date(date_str)
            saved = sum(
                self.timer.elapsed_minutes(s, s.end_time or ts)
                for s in sessions
                if not s.is_active
            )
            active = (
                self.timer.elapsed_minutes(self._active_session, ts)
                if self._active_session is not None
                and self._active_session.is_active
                and self._active_session.date_str == date_str
                else 0.0
            )
            return saved + active

    def handle_message(
        self,
        msg: IncomingMessage,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        if isinstance(msg, ReminderSubmitted):
            return self.on_reminder_submitted(msg, now=now).to_dict()
        if isinstance(msg, TabClosedByUser):
            logger.info("Tab %s closed by user.", msg.tab_id)
            return {"ok": True, "type": "Ack", "tab_id": msg.tab_id}
        if isinstance(msg, ConfigRequested):
            return ConfigSynced(self.settings.extension_subset()).to_dict()
        raise ValueError(f"Unsupported message: {msg!r}")

    def on_reminder_submitted(
        self,
        msg: ReminderSubmitted,
        now: datetime | None = None,
    ) -> EnforceDecision:
        ts = now or datetime.now()
        with self._lock:
            progress = self.repo.load_daily_progress(msg.date)
            actual = self.compute_verified_minutes(msg.date, now=ts)
            envelope = self.policy.decide(msg.claimed_minutes, actual, progress, self.settings)

            next_variant = self.variant_picker.next_variant(
                msg.variant_shown or progress.last_reminder_variant,
                self.settings.total_reminder_variants,
            )

            progress.verified_minutes = actual
            progress.chances_used = envelope.next_chances_used
            progress.goal_reached = envelope.goal_reached
            progress.last_reminder_variant = next_variant
            self.repo.save_daily_progress(progress)

            return EnforceDecision(
                tab_id=msg.tab_id,
                decision=envelope.decision,
                interval_minutes=envelope.next_interval_minutes,
                reward_minutes=envelope.reward_minutes,
                chances_used=envelope.next_chances_used,
                max_chances=self.settings.max_chances,
                next_variant=next_variant,
                verified_minutes=actual,
                goal_reached=envelope.goal_reached,
                reason=envelope.reason,
            )

    def start_reading(
        self,
        start_page: int,
        file_path: str = "",
        open_pdf: bool = False,
        now: datetime | None = None,
    ) -> ReadingSession:
        ts = now or datetime.now()
        with self._lock:
            if self._active_session is not None and self._active_session.is_active:
                raise RuntimeError("A reading session is already active.")
            session = self.timer.start(start_page=start_page, now=ts, file_path=file_path)
            self._active_session = session
            self.repo.save_session(session)

        if open_pdf and file_path:
            try:
                self.pdf_launcher.open_at_page(
                    self.settings.pdf_reader_command,
                    file_path,
                    start_page,
                )
            except OSError as exc:
                logger.warning("Could not launch PDF reader: %s", exc)

        return session

    def update_active_focused_seconds(self, focused_seconds: float) -> None:
        with self._lock:
            if self._active_session is not None and self._active_session.is_active:
                self._active_session.focused_seconds = max(0.0, float(focused_seconds))

    def finish_reading(
        self,
        end_page: int,
        now: datetime | None = None,
        focused_seconds: float | None = None,
        auto_export: bool = True,
    ) -> ReadingSession:
        ts = now or datetime.now()
        with self._lock:
            if self._active_session is None or not self._active_session.is_active:
                raise RuntimeError("No active reading session to finish.")
            effective_focused = (
                focused_seconds
                if focused_seconds is not None
                else self._active_session.focused_seconds
            )
            finished = self.timer.finish(
                self._active_session,
                end_page=end_page,
                now=ts,
                focused_seconds=effective_focused,
            )
            self._active_session = None
            self.repo.save_session(finished)

            actual = self.compute_verified_minutes(finished.date_str, now=ts)
            progress = self.repo.load_daily_progress(finished.date_str)
            progress.verified_minutes = actual
            progress.goal_reached = actual >= self.settings.daily_goal_minutes
            self.repo.save_daily_progress(progress)

        if auto_export:
            try:
                self.export_excel_now()
            except Exception:
                logger.exception("Auto Excel export after finishing session failed.")
        return finished

    def get_today_pages(self, now: datetime | None = None) -> int:
        date_str = today_str(now)
        with self._lock:
            sessions = self.repo.list_sessions_by_date(date_str)
            return sum(s.pages_read for s in sessions if not s.is_active)

    def get_status(self, now: datetime | None = None) -> dict[str, Any]:
        ts = now or datetime.now()
        date_str = today_str(ts)
        with self._lock:
            progress: DailyProgress = self.repo.load_daily_progress(date_str)
            verified = self.compute_verified_minutes(date_str, now=ts)
            active = self._active_session
            reader_cmd = self.settings.pdf_reader_command
            try:
                reader_running = self.pdf_launcher.is_running(reader_cmd)
            except OSError:
                reader_running = False
            return {
                "date": date_str,
                "verified_minutes": round(verified, 2),
                "daily_goal_minutes": self.settings.daily_goal_minutes,
                "goal_reached": verified >= self.settings.daily_goal_minutes,
                "chances_used": progress.chances_used,
                "max_chances": self.settings.max_chances,
                "last_reminder_variant": progress.last_reminder_variant,
                "pdf_reader_command": reader_cmd,
                "pdf_reader_running": reader_running,
                "active_session": (
                    {
                        "id": active.id,
                        "start_time": active.start_time.isoformat(),
                        "start_page": active.start_page,
                        "file_path": active.file_path,
                        "elapsed_minutes": round(
                            self.timer.elapsed_minutes(active, ts), 2
                        ),
                    }
                    if active is not None and active.is_active
                    else None
                ),
            }

    def export_excel_now(self) -> str:
        with self._lock:
            rows = self.repo.list_all_sessions_for_export()
            path = self.exporter.export(rows, self.settings.excel_export_path)
            logger.info("Exported %d rows to %s", len(rows), path)
            return str(path)

    def start_excel_export_loop(self) -> None:
        if self._export_thread is not None and self._export_thread.is_alive():
            return
        self._stop_event.clear()
        self._export_thread = threading.Thread(
            target=self._excel_export_loop,
            name="excel-export-loop",
            daemon=True,
        )
        self._export_thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._export_thread is not None:
            self._export_thread.join(timeout=2.0)
        self.repo.close()

    def _excel_export_loop(self) -> None:
        while not self._stop_event.is_set():
            interval_seconds = max(1, self.settings.excel_export_interval_minutes * 60)
            if self._stop_event.wait(timeout=interval_seconds):
                break
            try:
                self.export_excel_now()
            except Exception:
                logger.exception("Periodic Excel export failed.")
