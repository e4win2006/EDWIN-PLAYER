"""EMP Media Server: Optional Authenticated LAN HTTP Range-Streaming Server."""

from __future__ import annotations

import json
import secrets
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from emp.core.library_db import LibraryDatabase


class EmpMediaServer:
    """Serves authorized local library items over HTTP with token auth & range seeking."""

    def __init__(self, library: LibraryDatabase, host: str = "127.0.0.1", port: int = 0) -> None:
        self.library = library
        self.host = host
        self.port = port
        self.auth_token: str = secrets.token_urlsafe(16)
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def is_running(self) -> bool:
        return self._server is not None

    @property
    def base_url(self) -> str:
        if not self._server:
            return ""
        h, p = self._server.server_address
        return f"http://{h}:{p}"

    def start(self) -> str:
        if self._server is not None:
            return self.base_url

        server_ref = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                return  # Suppress noisy stdout logging

            def _is_authorized(self) -> bool:
                parsed = urlparse(self.path)
                qs = parse_qs(parsed.query)
                hdr = self.headers.get("Authorization", "")
                if hdr == f"Bearer {server_ref.auth_token}":
                    return True
                if qs.get("token", [""])[0] == server_ref.auth_token:
                    return True
                return False

            def do_GET(self) -> None:
                if not self._is_authorized():
                    self.send_error(HTTPStatus.UNAUTHORIZED, "Valid EMP token required")
                    return

                parsed = urlparse(self.path)
                if parsed.path == "/api/library":
                    items = [
                        {
                            "id": i.id,
                            "title": i.title,
                            "mediaType": i.media_type,
                            "extension": i.extension,
                            "streamUrl": f"{server_ref.base_url}/stream/{i.id}?token={server_ref.auth_token}",
                        }
                        for i in server_ref.library.list_media()
                    ]
                    payload = json.dumps({"items": items}).encode("utf-8")
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                    return

                if parsed.path.startswith("/stream/"):
                    try:
                        media_id = int(parsed.path.split("/stream/", 1)[1])
                    except ValueError:
                        self.send_error(HTTPStatus.BAD_REQUEST, "Invalid media ID")
                        return
                    matches = [i for i in server_ref.library.list_media() if i.id == media_id]
                    if not matches:
                        self.send_error(HTTPStatus.NOT_FOUND, "Media not found")
                        return
                    fp = Path(matches[0].path)
                    if not fp.exists():
                        self.send_error(HTTPStatus.NOT_FOUND, "File missing on disk")
                        return

                    file_size = fp.stat().st_size
                    range_hdr = self.headers.get("Range")
                    start = 0
                    end = file_size - 1
                    status = HTTPStatus.OK

                    if range_hdr and range_hdr.startswith("bytes="):
                        spec = range_hdr[6:].split(",")[0].strip()
                        parts = spec.split("-")
                        if parts[0]:
                            start = int(parts[0])
                        if len(parts) > 1 and parts[1]:
                            end = min(int(parts[1]), file_size - 1)
                        status = HTTPStatus.PARTIAL_CONTENT

                    length = max(0, end - start + 1)
                    self.send_response(status)
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Length", str(length))
                    if status == HTTPStatus.PARTIAL_CONTENT:
                        self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
                    self.end_headers()

                    with fp.open("rb") as f:
                        f.seek(start)
                        remaining = length
                        while remaining > 0:
                            chunk = f.read(min(65536, remaining))
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                            remaining -= len(chunk)
                    return

                self.send_error(HTTPStatus.NOT_FOUND, "Unknown endpoint")

        self._server = ThreadingHTTPServer((self.host, self.port), Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self.base_url

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
            self._thread = None
