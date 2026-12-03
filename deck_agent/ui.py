"""Local-only prompt UI for live Deep Agent PowerPoint generation."""

from __future__ import annotations

import argparse
import json
import mimetypes
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from .providers import DEFAULT_MODELS
from .renderer import PROJECT_ROOT
from .service import generate_from_prompt

UI_DIR = PROJECT_ROOT / "ui"
MAX_BODY_BYTES = 40_000
FILENAME_RE = re.compile(r"^presentation_[a-f0-9]{10}\.pptx$")


def make_handler(project_root: Path = PROJECT_ROOT):
    class Handler(BaseHTTPRequestHandler):
        server_version = "PowerPointStudio/1.0"

        def log_message(self, format_string, *args):
            # Keep request bodies, prompt text, and API credentials out of logs.
            super().log_message(format_string, *args)

        def _send(self, status: int, body: bytes, content_type: str, extra_headers=None):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            for name, value in (extra_headers or {}).items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, status: int, data: dict):
            payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self._send(status, payload, "application/json; charset=utf-8")

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path == "/":
                self._send(
                    200,
                    (UI_DIR / "index.html").read_bytes(),
                    "text/html; charset=utf-8",
                )
                return
            if parsed.path == "/api/status":
                self._send_json(
                    200,
                    {
                        "ready": True,
                        "providers": [
                            {"id": key, "default_model": value}
                            for key, value in DEFAULT_MODELS.items()
                        ],
                    },
                )
                return
            if parsed.path.startswith("/output/"):
                filename = unquote(parsed.path.removeprefix("/output/"))
                if not FILENAME_RE.fullmatch(filename):
                    self._send_json(404, {"error": "Presentation not found."})
                    return
                target = (project_root / "output" / filename).resolve()
                if not target.is_relative_to((project_root / "output").resolve()) or not target.is_file():
                    self._send_json(404, {"error": "Presentation not found."})
                    return
                mime = mimetypes.guess_type(filename)[0] or "application/octet-stream"
                self._send(
                    200,
                    target.read_bytes(),
                    mime,
                    {"Content-Disposition": f'attachment; filename="{filename}"'},
                )
                return
            self._send_json(404, {"error": "Not found."})

        def do_POST(self):
            if urlparse(self.path).path != "/api/generate":
                self._send_json(404, {"error": "Not found."})
                return
            raw_length = self.headers.get("Content-Length", "0")
            try:
                content_length = int(raw_length)
            except ValueError:
                self._send_json(400, {"error": "Invalid request size."})
                return
            if content_length < 1 or content_length > MAX_BODY_BYTES:
                self._send_json(413, {"error": "Request must be under 40 KB."})
                return
            try:
                payload = json.loads(self.rfile.read(content_length))
                if not isinstance(payload, dict):
                    raise ValueError("Request must be a JSON object.")
                result = generate_from_prompt(
                    prompt=str(payload.get("prompt", "")),
                    provider=str(payload.get("provider", "google")),
                    model_name=str(payload.get("model", DEFAULT_MODELS["google"])),
                    api_key=str(payload.get("api_key", "")),
                    project_root=project_root,
                )
                self._send_json(200, {"ok": True, **result})
            except json.JSONDecodeError:
                self._send_json(400, {"error": "Request body must be valid JSON."})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            except Exception as exc:
                # Provider errors are returned without ever echoing the submitted credential.
                key = str(payload.get("api_key", "")) if "payload" in locals() else ""
                message = str(exc).replace(key, "[redacted API key]") if key else str(exc)
                self._send_json(502, {"error": message or "Generation failed."})

    return Handler


def serve(host: str = "127.0.0.1", port: int = 8765):
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise SystemExit("The UI binds to localhost only so API keys are not exposed over the network.")
    server = ThreadingHTTPServer((host, port), make_handler())
    print(f"PowerPoint Studio is running at http://{host}:{server.server_port}")
    print("API keys are handled per request and are not written to disk.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main():
    parser = argparse.ArgumentParser(description="Start the local PowerPoint prompt interface.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    serve(args.host, args.port)


if __name__ == "__main__":
    main()
