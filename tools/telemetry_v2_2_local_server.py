"""Local-only static server and fixed-path evidence receiver for telemetry v2.2."""
from __future__ import annotations

import argparse
import base64
import http.server
import json
import pathlib
import threading

PROJECT_DIR = pathlib.Path(__file__).resolve().parents[2]
PACKAGE_DIR = PROJECT_DIR / "Art" / "2026-08-05 - Arena Blockout Package"
SESSION_DIR = PROJECT_DIR / "Art" / "2026-08-05 - Implementation Session 2"

RESULT_PATHS = {
    "baseline": PACKAGE_DIR / "A26-telemetry-v2.2-repaired-baseline.json",
    "staged": PACKAGE_DIR / "A27-telemetry-v2.2-repaired-staged.json",
    "replay": SESSION_DIR / "measurement-repair-seeds-22-25-replay.json",
}
SCREENSHOT_PATHS = {
    "baseline": SESSION_DIR / "measurement-repair-baseline-liveness.png",
    "staged": SESSION_DIR / "measurement-repair-staged-liveness.png",
}


class TelemetryHandler(http.server.SimpleHTTPRequestHandler):
    server_version = "BrawlSeekTelemetryV22/1.0"
    status_lock = threading.Lock()
    status: dict = {"state": "server-ready"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PROJECT_DIR), **kwargs)

    def log_message(self, format, *args):
        print(format % args, flush=True)

    def send_json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/__telemetry_status__":
            with self.status_lock:
                snapshot = dict(self.status)
            self.send_json(200, snapshot)
            return
        super().do_GET()

    def do_POST(self):
        if self.path not in ("/__telemetry_progress__", "/__telemetry_save__"):
            self.send_json(404, {"ok": False, "error": "unknown endpoint"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as exc:  # pragma: no cover - defensive receiver boundary
            self.send_json(400, {"ok": False, "error": str(exc)})
            return

        if self.path == "/__telemetry_progress__":
            with self.status_lock:
                self.status = payload
            self.send_json(200, {"ok": True})
            return

        kind = payload.get("kind")
        key = payload.get("key")
        try:
            if kind == "result" and key in RESULT_PATHS:
                path = RESULT_PATHS[key]
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(payload["data"], indent=2), encoding="utf-8")
            elif kind == "screenshot" and key in SCREENSHOT_PATHS:
                path = SCREENSHOT_PATHS[key]
                prefix = "data:image/png;base64,"
                data_url = payload["data_url"]
                if not data_url.startswith(prefix):
                    raise ValueError("liveness image is not a PNG data URL")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(base64.b64decode(data_url[len(prefix):]))
            else:
                raise ValueError("unrecognised fixed evidence target")
        except Exception as exc:  # pragma: no cover - defensive receiver boundary
            self.send_json(400, {"ok": False, "error": str(exc)})
            return

        with self.status_lock:
            self.status = {"state": "saved", "kind": kind, "key": key, "path": str(path)}
        self.send_json(200, {"ok": True, "path": str(path.relative_to(PROJECT_DIR)).replace("\\", "/")})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    PACKAGE_DIR.mkdir(parents=True, exist_ok=True)
    SESSION_DIR.mkdir(parents=True, exist_ok=True)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), TelemetryHandler)
    print(f"telemetry v2.2 server: http://127.0.0.1:{args.port}/", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
