"""System-tray background tracker in Arabic, inspired by trackerV3.pyw (like IDM / Telegram)."""

from __future__ import annotations

import ctypes
import os
import threading
import time
import tkinter as tk
from tkinter import Button, Label, Toplevel, messagebox, simpledialog

import pystray
from PIL import Image, ImageDraw

from backend.arabic_fmt import format_arabic_pages, format_arabic_time
from backend.orchestrator import AppOrchestrator
from backend.startup_manager import StartupTaskManager

# Windows extended style flags so floating pop-ups never steal focus from Okular.
GWL_EXSTYLE = -20
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080

APP_TITLE_AR = "اقرأ بدلاً من محادثة الذكاء الاصطناعي"


def _make_tray_icon_image() -> Image.Image:
    """Draw a simple crisp book icon for the Windows notification area."""
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([4, 4, 60, 60], radius=12, fill="#1F4E79")
    draw.polygon([(14, 20), (31, 24), (31, 48), (14, 44)], fill="#FFFFFF")
    draw.polygon([(50, 20), (33, 24), (33, 48), (50, 44)], fill="#E2E8F0")
    draw.line([(32, 24), (32, 49)], fill="#4FC3F7", width=2)
    return img


def _apply_no_activate(win: Toplevel) -> None:
    """Prevent a floating Tk Toplevel from stealing focus or appearing in the taskbar."""
    if os.name != "nt":
        return
    try:
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
        style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        ctypes.windll.user32.SetWindowLongW(
            hwnd,
            GWL_EXSTYLE,
            style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW,
        )
    except Exception:
        pass


class PromptNotification:
    """Small bottom-right transparent Arabic toast asking whether to track the active PDF reader."""

    def __init__(
        self,
        master: tk.Tk,
        reader_name: str,
        on_accept: object,
        on_reject: object,
    ) -> None:
        self.on_accept = on_accept
        self.on_reject = on_reject
        self.is_hidden = False

        self.win = Toplevel(master)
        self.win.title(f"تتبع {reader_name}")
        self.win.configure(bg="#2d2d2d")
        self.win.attributes("-topmost", True)
        self.win.attributes("-alpha", 0.92)
        self.win.overrideredirect(True)

        screen_w = self.win.winfo_screenwidth()
        screen_h = self.win.winfo_screenheight()
        self.win.geometry(f"270x110+{screen_w - 290}+{screen_h - 160}")

        Label(
            self.win,
            text=f"📖 هل ترغب في تتبع قراءة {reader_name}؟",
            font=("Segoe UI", 9, "bold"),
            fg="#FFFFFF",
            bg="#2d2d2d",
            wraplength=250,
            justify="center",
        ).pack(pady=(12, 10))

        btn_frame = tk.Frame(self.win, bg="#2d2d2d")
        btn_frame.pack(fill=tk.X, padx=16)

        Button(
            btn_frame,
            text="موافق",
            font=("Segoe UI", 9, "bold"),
            fg="white",
            bg="#2e7d32",
            activebackground="#1b5e20",
            relief=tk.FLAT,
            cursor="hand2",
            width=10,
            takefocus=0,
            command=self._accept,
        ).pack(side=tk.LEFT, padx=4)

        Button(
            btn_frame,
            text="رفض",
            font=("Segoe UI", 9),
            fg="white",
            bg="#c62828",
            activebackground="#8e0000",
            relief=tk.FLAT,
            cursor="hand2",
            width=10,
            takefocus=0,
            command=self._reject,
        ).pack(side=tk.RIGHT, padx=4)

        _apply_no_activate(self.win)

    def check_desktop(self, on_target_desktop: bool) -> None:
        try:
            if not on_target_desktop and not self.is_hidden:
                self.win.withdraw()
                self.is_hidden = True
            elif on_target_desktop and self.is_hidden:
                self.win.deiconify()
                self.win.attributes("-topmost", True)
                _apply_no_activate(self.win)
                self.is_hidden = False
        except tk.TclError:
            pass

    def close(self) -> None:
        try:
            self.win.destroy()
        except tk.TclError:
            pass

    def _accept(self) -> None:
        self.close()
        if callable(self.on_accept):
            self.on_accept()

    def _reject(self) -> None:
        self.close()
        if callable(self.on_reject):
            self.on_reject()


class ReadingOverlay:
    """Compact top-right transparent Arabic timer that pauses & hides when leaving the PDF reader."""

    def __init__(
        self,
        master: tk.Tk,
        start_page: int,
        on_finish_callback: object,
    ) -> None:
        self.start_page = start_page
        self.on_finish = on_finish_callback
        self.elapsed_seconds = 0.0
        self.is_paused = False
        self.last_tick = time.time()

        self.win = Toplevel(master)
        self.win.title("تتبع القراءة")
        self.win.configure(bg="#1e1e1e")
        self.win.attributes("-topmost", True)
        self.win.attributes("-alpha", 0.90)
        self.win.overrideredirect(True)

        screen_w = self.win.winfo_screenwidth()
        self.win.geometry(f"210x92+{screen_w - 230}+30")

        Label(
            self.win,
            text=f"📖 بدأت من صفحة: {start_page}",
            font=("Segoe UI", 9, "bold"),
            fg="#4FC3F7",
            bg="#1e1e1e",
        ).pack(pady=(8, 2))

        self.time_var = tk.StringVar(value="00:00:00")
        Label(
            self.win,
            textvariable=self.time_var,
            font=("Segoe UI", 11, "bold"),
            fg="white",
            bg="#1e1e1e",
        ).pack(pady=2)

        Button(
            self.win,
            text="انتهيت من القراءة",
            font=("Segoe UI", 8, "bold"),
            fg="white",
            bg="#2e7d32",
            activebackground="#1b5e20",
            relief=tk.FLAT,
            cursor="hand2",
            takefocus=0,
            command=self._finish,
        ).pack(pady=(2, 6), fill=tk.X, padx=14)

        _apply_no_activate(self.win)

    def tick(self, should_count: bool) -> float:
        now = time.time()
        delta = max(0.0, now - self.last_tick)
        self.last_tick = now

        if should_count:
            if self.is_paused:
                self.win.deiconify()
                self.win.attributes("-topmost", True)
                _apply_no_activate(self.win)
                self.is_paused = False
            self.elapsed_seconds += delta
        else:
            if not self.is_paused:
                self.win.withdraw()
                self.is_paused = True

        total_sec = int(self.elapsed_seconds)
        hrs = total_sec // 3600
        mins = (total_sec % 3600) // 60
        secs = total_sec % 60
        self.time_var.set(f"{hrs:02d}:{mins:02d}:{secs:02d}")
        return self.elapsed_seconds

    def get_elapsed(self) -> float:
        return self.elapsed_seconds

    def close(self) -> None:
        try:
            self.win.destroy()
        except tk.TclError:
            pass

    def _finish(self) -> None:
        if callable(self.on_finish):
            self.on_finish()


class ReadingTrackerApp:
    """Runs silently in the system tray like IDM/Telegram; checks the PDF reader every 10 seconds."""

    def __init__(
        self,
        orchestrator: AppOrchestrator,
        start_minimized: bool = True,  # kept for API compatibility
        startup_manager: StartupTaskManager | None = None,
    ) -> None:
        self.orchestrator = orchestrator
        self.startup_manager = startup_manager or StartupTaskManager()

        self.root = tk.Tk()
        self.root.withdraw()

        self.overlay: ReadingOverlay | None = None
        self.prompt: PromptNotification | None = None
        self.is_tracking = False
        self.is_prompt_active = False
        self.snooze_until = 0.0
        self.start_page: int | None = None

        self._tray_icon: pystray.Icon | None = None
        self._tray_thread: threading.Thread | None = None

        self._start_tray_icon()
        self._check_notification_loop()
        self._tracker_tick_loop()

    def run(self) -> None:
        try:
            self.root.mainloop()
        finally:
            self._stop_tray_icon()

    def _status_summary(self, _item: pystray.MenuItem | None = None) -> str:
        st = self.orchestrator.get_status()
        pages_today = self.orchestrator.get_today_pages()
        state = "قيد التتبع" if self.is_tracking else "في الانتظار"
        return (
            f"{state} | {st['verified_minutes']}/{st['daily_goal_minutes']} دقيقة | "
            f"{format_arabic_pages(pages_today)}"
        )

    def _is_startup_checked(self, _item: pystray.MenuItem | None = None) -> bool:
        try:
            return self.startup_manager.is_enabled()
        except OSError:
            return self.orchestrator.settings.launch_at_startup

    def _start_tray_icon(self) -> None:
        menu = pystray.Menu(
            pystray.MenuItem(self._status_summary, None, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "تصدير ملف Excel الآن",
                lambda _icon, _item: self.root.after(0, self._on_export),
            ),
            pystray.MenuItem(
                "التشغيل التلقائي مع بدء Windows",
                lambda _icon, _item: self.root.after(0, self._on_toggle_startup),
                checked=self._is_startup_checked,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "إنهاء البرنامج",
                lambda _icon, _item: self.root.after(0, self._quit_app),
            ),
        )
        self._tray_icon = pystray.Icon(
            "ReadInsteadOfChattingAI",
            _make_tray_icon_image(),
            APP_TITLE_AR,
            menu,
        )
        self._tray_thread = threading.Thread(
            target=self._tray_icon.run,
            name="system-tray",
            daemon=True,
        )
        self._tray_thread.start()

    def _stop_tray_icon(self) -> None:
        if self._tray_icon is not None:
            try:
                self._tray_icon.stop()
            except Exception:
                pass
            self._tray_icon = None

    def _quit_app(self) -> None:
        if self.prompt is not None:
            self.prompt.close()
            self.prompt = None
        if self.overlay is not None:
            self.overlay.close()
            self.overlay = None
        self._stop_tray_icon()
        self.root.quit()
        self.root.destroy()

    def _is_reader_condition_met(self) -> tuple[bool, bool]:
        settings = self.orchestrator.settings
        on_desktop = self.orchestrator.desktop_guard.is_target_desktop_active(settings)
        reader_active = self.orchestrator.pdf_launcher.is_reader_active_and_visible(
            settings.target_processes
        )
        return on_desktop, on_desktop and reader_active

    def _check_notification_loop(self) -> None:
        """Every 10 seconds (like trackerV3): prompt if the preferred PDF reader is active."""
        now = time.time()
        _, valid = self._is_reader_condition_met()
        if (
            valid
            and not self.is_tracking
            and not self.is_prompt_active
            and now >= self.snooze_until
        ):
            self._show_prompt()

        interval_ms = max(
            1000, int(self.orchestrator.settings.check_notification_interval_seconds * 1000)
        )
        self.root.after(interval_ms, self._check_notification_loop)

    def _tracker_tick_loop(self) -> None:
        on_desktop, valid = self._is_reader_condition_met()

        if self.is_prompt_active and self.prompt is not None:
            self.prompt.check_desktop(on_desktop)

        if self.is_tracking and self.overlay is not None:
            focused_secs = self.overlay.tick(valid)
            self.orchestrator.update_active_focused_seconds(focused_secs)

        tick_ms = max(
            250, int(self.orchestrator.settings.tracker_tick_interval_seconds * 1000)
        )
        self.root.after(tick_ms, self._tracker_tick_loop)

    def _show_prompt(self) -> None:
        self.is_prompt_active = True
        reader_name = self.orchestrator.settings.pdf_reader_command
        self.prompt = PromptNotification(
            self.root,
            reader_name=reader_name,
            on_accept=self._on_accept_prompt,
            on_reject=self._on_reject_prompt,
        )

    def _on_accept_prompt(self) -> None:
        self.is_prompt_active = False
        self.prompt = None
        if not self.orchestrator.desktop_guard.is_target_desktop_active(
            self.orchestrator.settings
        ):
            return

        anchor = self._create_dialog_anchor()
        try:
            page = simpledialog.askinteger(
                "بدء القراءة",
                "أدخل رقم الصفحة التي تبدأ منها:",
                parent=anchor,
                minvalue=1,
            )
        finally:
            anchor.destroy()

        if page is not None:
            self.start_page = int(page)
            self.orchestrator.start_reading(start_page=self.start_page)
            self.is_tracking = True
            self.overlay = ReadingOverlay(
                self.root,
                start_page=self.start_page,
                on_finish_callback=self._end_session_prompt,
            )

    def _on_reject_prompt(self) -> None:
        self.is_prompt_active = False
        self.prompt = None
        self.snooze_until = time.time() + self.orchestrator.settings.snooze_duration_seconds

    def _end_session_prompt(self) -> None:
        if not self.is_tracking or self.start_page is None:
            return

        focused_secs = self.overlay.get_elapsed() if self.overlay else 0.0
        if self.overlay is not None:
            self.overlay.close()
            self.overlay = None

        anchor = self._create_dialog_anchor()
        try:
            end_page = simpledialog.askinteger(
                "إنهاء الجلسة",
                f"بدأت من الصفحة ({self.start_page}).\nأدخل رقم الصفحة التي وصلت إليها الآن:",
                parent=anchor,
                minvalue=self.start_page,
            )
        finally:
            anchor.destroy()

        if end_page is not None and end_page >= self.start_page:
            session = self.orchestrator.finish_reading(
                end_page=int(end_page),
                focused_seconds=focused_secs,
                auto_export=True,
            )
            pages_today = self.orchestrator.get_today_pages()
            st = self.orchestrator.get_status()
            start_str = session.start_time.strftime("%I:%M %p")
            end_str = (session.end_time or session.start_time).strftime("%I:%M %p")
            ppm = (
                round((session.pages_read / focused_secs) * 60.0, 2)
                if focused_secs > 0
                else 0.0
            )
            remaining = max(0, self.orchestrator.settings.daily_target_pages - pages_today)
            target_line = (
                "🎯 حققت الهدف اليومي!"
                if pages_today >= self.orchestrator.settings.daily_target_pages
                else f"📌 المتبقي للهدف اليومي: {format_arabic_pages(remaining)}"
            )
            messagebox.showinfo(
                "🏆 إنجاز رائع!",
                f"تم تسجيل الجلسة في SQLite و Excel بنجاح:\n\n"
                f"📖 من: {start_str} إلى: {end_str}\n"
                f"📄 الصفحات: {format_arabic_pages(session.pages_read)}\n"
                f"⏱️ مدة التركيز: {format_arabic_time(focused_secs)}\n"
                f"⚡ المعدل: {ppm} صفحة/دقيقة\n\n"
                f"📊 إجمالي اليوم: {format_arabic_pages(pages_today)} "
                f"({st['verified_minutes']}/{st['daily_goal_minutes']} دقيقة)\n"
                f"{target_line}",
            )
            self.is_tracking = False
            self.start_page = None
        else:
            self.overlay = ReadingOverlay(
                self.root,
                start_page=self.start_page,
                on_finish_callback=self._end_session_prompt,
            )
            self.overlay.elapsed_seconds = focused_secs

    def _create_dialog_anchor(self) -> Toplevel:
        anchor = Toplevel(self.root)
        anchor.withdraw()
        anchor.attributes("-topmost", True)
        return anchor

    def _on_export(self) -> None:
        try:
            out = self.orchestrator.export_excel_now()
            messagebox.showinfo("تم التصدير", f"تم حفظ تقرير Excel في:\n{out}")
        except Exception as exc:
            messagebox.showerror("خطأ", str(exc))

    def _on_toggle_startup(self) -> None:
        current = self._is_startup_checked()
        desired = not current
        try:
            self.startup_manager.set_enabled(desired, minimized=True)
            self.orchestrator.update_setting("launch_at_startup", desired)
        except Exception as exc:
            messagebox.showerror("خطأ في جدولة بدء التشغيل", str(exc))
