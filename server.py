"""Localhost HTTP IPC bridge server for the Chrome/Edge extension."""

from __future__ import annotations

import json
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from backend.orchestrator import AppOrchestrator
from backend.protocol import parse_incoming_message

logger = logging.getLogger(__name__)


def make_handler(orchestrator: AppOrchestrator) -> type[BaseHTTPRequestHandler]:
    class BridgeRequestHandler(BaseHTTPRequestHandler):
        def _send_json(self, status_code: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict[str, Any]:
            content_length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(content_length) if content_length > 0 else b"{}"
            return json.loads(raw.decode("utf-8"))

        def do_OPTIONS(self) -> None:  # noqa: N802
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()

        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/health":
                self._send_json(200, {"ok": True})
            elif self.path == "/config":
                self._send_json(
                    200,
                    {
                        "type": "ConfigSynced",
                        "settings": orchestrator.settings.extension_subset(),
                    },
                )
            elif self.path == "/status":
                self._send_json(200, orchestrator.get_status())
            else:
                self._send_json(404, {"error": f"Unknown endpoint: {self.path}"})

        def do_POST(self) -> None:  # noqa: N802
            try:
                data = self._read_json()
                if self.path == "/message":
                    msg = parse_incoming_message(data)
                    response = orchestrator.handle_message(msg)
                    self._send_json(200, response)
                elif self.path == "/reading/start":
                    session = orchestrator.start_reading(
                        start_page=int(data["start_page"]),
                        file_path=str(data.get("file_path", "")),
                        open_pdf=bool(data.get("open_pdf", False)),
                    )
                    self._send_json(
                        200,
                        {
                            "ok": True,
                            "session_id": session.id,
                            "start_page": session.start_page,
                            "start_time": session.start_time.isoformat(),
                        },
                    )
                elif self.path == "/reading/finish":
                    session = orchestrator.finish_reading(
                        end_page=int(data["end_page"])
                    )
                    self._send_json(
                        200,
                        {
                            "ok": True,
                            "session_id": session.id,
                            "start_page": session.start_page,
                            "end_page": session.end_page,
                            "pages_read": session.pages_read,
                        },
                    )
                elif self.path == "/export":
                    output_path = orchestrator.export_excel_now()
                    self._send_json(200, {"ok": True, "path": output_path})
                elif self.path == "/settings":
                    settings = orchestrator.update_setting(
                        str(data["key"]), data["value"]
                    )
                    self._send_json(200, {"ok": True, "settings": settings.to_dict()})
                else:
                    self._send_json(404, {"error": f"Unknown endpoint: {self.path}"})
            except (KeyError, ValueError, TypeError, RuntimeError) as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            except Exception as exc:  # pragma: no cover - defensive logging
                logger.exception("Unhandled error on %s", self.path)
                self._send_json(500, {"ok": False, "error": str(exc)})

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            logger.debug("%s - %s", self.address_string(), format % args)

    return BridgeRequestHandler


def create_server(
    orchestrator: AppOrchestrator,
    host: str | None = None,
    port: int | None = None,
) -> ThreadingHTTPServer:
    bind_host = host or orchestrator.settings.bridge_host
    bind_port = port if port is not None else orchestrator.settings.bridge_port
    handler_cls = make_handler(orchestrator)
    return ThreadingHTTPServer((bind_host, bind_port), handler_cls)
