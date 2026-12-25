"""Entry point for the Read Instead of Chatting AI Python backend."""

from __future__ import annotations

import argparse
import logging
import os
import threading

from backend.orchestrator import AppOrchestrator
from backend.server import create_server
from backend.settings import SettingsStore
from backend.startup_manager import StartupTaskManager, get_app_base_dir
from backend.tracker_ui import ReadingTrackerApp


def main() -> None:
    parser = argparse.ArgumentParser(description="Read Instead of Chatting AI backend")
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run only the HTTP IPC bridge without opening the Tkinter tracker.",
    )
    parser.add_argument(
        "--minimized",
        action="store_true",
        help="Start the status window minimized in the taskbar.",
    )
    parser.add_argument(
        "--no-minimize",
        action="store_true",
        help="Show the status window restored on launch.",
    )
    parser.add_argument(
        "--enable-startup",
        action="store_true",
        help="Register automatic startup in Windows Task Scheduler and exit.",
    )
    parser.add_argument(
        "--disable-startup",
        action="store_true",
        help="Remove automatic startup from Windows Task Scheduler and exit.",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    base_dir = get_app_base_dir()
    os.chdir(base_dir)

    settings_store = SettingsStore(base_dir / "settings.json")
    startup_manager = StartupTaskManager()

    if args.enable_startup:
        startup_manager.enable(minimized=True)
        settings_store.update("launch_at_startup", True)
        logging.info("Enabled automatic startup in Windows Task Scheduler.")
        return
    if args.disable_startup:
        startup_manager.disable()
        settings_store.update("launch_at_startup", False)
        logging.info("Disabled automatic startup in Windows Task Scheduler.")
        return

    orchestrator = AppOrchestrator(settings_store=settings_store)
    orchestrator.start_excel_export_loop()
    server = create_server(orchestrator)
    host, port = server.server_address
    logging.info("IPC bridge listening on http://%s:%s", host, port)

    if args.headless:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
            orchestrator.stop()
    else:
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        should_minimize = (
            True
            if args.minimized
            else False
            if args.no_minimize
            else orchestrator.settings.start_minimized
        )
        try:
            app = ReadingTrackerApp(
                orchestrator=orchestrator,
                start_minimized=should_minimize,
                startup_manager=startup_manager,
            )
            app.run()
        finally:
            server.shutdown()
            server.server_close()
            orchestrator.stop()


if __name__ == "__main__":
    main()
