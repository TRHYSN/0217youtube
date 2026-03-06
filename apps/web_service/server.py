#!/usr/bin/env python
"""Minimal local web UI server for download_videos.py."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


APP_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = APP_DIR.parents[1]
HTML_FILE = APP_DIR / "web_ui.html"
SCRIPT_FILE = PROJECT_ROOT / "download_videos.py"


class DownloadManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._process: subprocess.Popen[str] | None = None
        self._logs: list[tuple[int, str]] = []
        self._cursor = 0

    def _append_log(self, line: str) -> None:
        text = line.rstrip("\n")
        with self._lock:
            self._cursor += 1
            self._logs.append((self._cursor, text))
            if len(self._logs) > 4000:
                self._logs = self._logs[-4000:]

    def _build_command(self, payload: dict) -> list[str]:
        if not SCRIPT_FILE.exists():
            raise FileNotFoundError(f"missing script: {SCRIPT_FILE}")

        cmd = [sys.executable, str(SCRIPT_FILE)]

        urls = payload.get("urls") or []
        if not isinstance(urls, list):
            raise ValueError("urls must be a list")
        for url in urls:
            s = str(url).strip()
            if s:
                cmd.append(s)

        def add_value(flag: str, key: str) -> None:
            value = payload.get(key)
            if value is None:
                return
            s = str(value).strip()
            if s:
                cmd.extend([flag, s])

        def add_bool(flag: str, key: str) -> None:
            if bool(payload.get(key)):
                cmd.append(flag)

        add_value("-i", "input_file")
        add_value("-o", "outdir")
        add_value("--mode", "mode")
        add_value("--max-height", "max_height")
        add_value("--sub-langs", "sub_langs")
        add_value("--cookies", "cookies")
        add_value("--cookies-from-browser", "cookies_from_browser")
        add_value("--impersonate", "impersonate")
        add_value("--sleep-requests", "sleep_requests")
        add_value("--sleep-subtitles", "sleep_subtitles")
        add_value("--retries", "retries")
        add_value("--retry-sleep", "retry_sleep")
        add_value("--proxy", "proxy")

        add_bool("--playlist", "playlist")
        add_bool("--audio-only", "audio_only")
        add_bool("--subs", "subs")
        add_bool("--no-auto-subs", "no_auto_subs")
        add_bool("--metadata", "metadata")
        add_bool("--skip-download", "skip_download")
        add_bool("--overwrite", "overwrite")
        add_bool("--overwrite-if-better", "overwrite_if_better")

        return cmd

    def _reader(self, process: subprocess.Popen[str]) -> None:
        if process.stdout is not None:
            for line in process.stdout:
                self._append_log(line)
        code = process.wait()
        self._append_log(f"[info] process exited with code {code}")
        with self._lock:
            if self._process is process:
                self._process = None

    def start(self, payload: dict) -> tuple[bool, str]:
        with self._lock:
            if self._process is not None and self._process.poll() is None:
                return False, "a download task is already running"

        cmd = self._build_command(payload)
        if len(cmd) <= 2:
            return False, "provide at least one URL or input file"

        try:
            process = subprocess.Popen(
                cmd,
                cwd=str(PROJECT_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
        except Exception as exc:
            return False, f"failed to start process: {exc}"

        with self._lock:
            self._process = process
        self._append_log("[info] running: " + " ".join(cmd))
        threading.Thread(target=self._reader, args=(process,), daemon=True).start()
        return True, "started"

    def stop(self) -> tuple[bool, str]:
        with self._lock:
            process = self._process
        if process is None or process.poll() is not None:
            return False, "no running task"
        process.terminate()
        self._append_log("[warn] stop requested")
        return True, "stopping"

    def clear_logs(self) -> None:
        with self._lock:
            self._logs.clear()
            self._cursor = 0

    def status(self) -> dict:
        with self._lock:
            running = self._process is not None and self._process.poll() is None
            pid = self._process.pid if running and self._process else None
            cursor = self._cursor
        return {"running": running, "pid": pid, "cursor": cursor}

    def logs(self, after: int) -> dict:
        with self._lock:
            lines = [{"id": i, "text": t} for i, t in self._logs if i > after]
            cursor = self._cursor
        return {"lines": lines, "cursor": cursor}


MANAGER = DownloadManager()


class Handler(BaseHTTPRequestHandler):
    server_version = "VideoUI/1.0"

    def log_message(self, format: str, *args) -> None:
        # Keep console output quiet; logs are shown in the web UI.
        return

    def _send_cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _send_json(self, data: dict, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b"{}"
        try:
            return json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            return {}

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self._send_cors_headers()
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            if not HTML_FILE.exists():
                self.send_error(HTTPStatus.NOT_FOUND, "missing web_ui.html")
                return
            body = HTML_FILE.read_bytes()
            self.send_response(HTTPStatus.OK)
            self._send_cors_headers()
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/api/status":
            self._send_json(MANAGER.status())
            return

        if parsed.path == "/api/logs":
            query = parse_qs(parsed.query)
            after = 0
            try:
                after = int((query.get("after") or ["0"])[0])
            except ValueError:
                after = 0
            self._send_json(MANAGER.logs(after))
            return

        self.send_error(HTTPStatus.NOT_FOUND, "not found")

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        payload = self._read_json()

        if parsed.path == "/api/start":
            ok, msg = MANAGER.start(payload)
            status = HTTPStatus.OK if ok else HTTPStatus.CONFLICT
            self._send_json({"ok": ok, "message": msg}, status=status)
            return

        if parsed.path == "/api/stop":
            ok, msg = MANAGER.stop()
            status = HTTPStatus.OK if ok else HTTPStatus.CONFLICT
            self._send_json({"ok": ok, "message": msg}, status=status)
            return

        if parsed.path == "/api/clear_logs":
            MANAGER.clear_logs()
            self._send_json({"ok": True})
            return

        self.send_error(HTTPStatus.NOT_FOUND, "not found")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run local HTML UI for download_videos.py")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"[info] web ui: http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
