"""Run with python app.py on the owner's workstation."""
import argparse
import json
import mimetypes
import os
import re
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from hub import Hub, Problem

STATIC = Path(__file__).parent / "static"
DEFAULT_ROOT = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local/share")) / "OC11MarketingHub"


def server(root, port=0):
    hub = Hub(root)

    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, content, mime):
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(content)

        def local(self):
            return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

        def do_GET(self):
            if not self.local():
                return self.send_error(403)
            paths = {"/": STATIC / "index.html", "/style.css": STATIC / "style.css", "/ui.js": STATIC / "ui.js"}
            path = paths.get(self.path)
            if re.fullmatch(r"/images/[0-9a-f]{32}\.(jpg|png|webp)", self.path):
                path = hub.root / self.path[1:]
            if not path or not path.is_file():
                return self.send_error(404)
            self.reply(200, path.read_bytes(), mimetypes.guess_type(path)[0] or "application/octet-stream")

        def do_POST(self):
            if (not self.local() or self.headers.get("Origin") != "http://" + self.headers["Host"]
                    or self.headers.get_content_type() != "application/json"):
                return self.send_error(403)
            if not re.fullmatch(r"/api/[a-z]+", self.path):
                return self.send_error(404)
            try:
                length = int(self.headers.get("Content-Length", 0))
                if not 0 < length <= 30_000_000:
                    raise Problem("Ảnh quá lớn. Hãy dùng tệp dưới 21 MB.")
                data = hub.run(self.path[5:], json.loads(self.rfile.read(length)))
                status = 200
            except (Problem, ValueError, TypeError, KeyError) as exc:
                data, status = {"error": str(exc)}, 409
            except (OSError, RuntimeError) as exc:
                self.log_error("%s", exc)
                data, status = {"error": "Không thể đọc hoặc lưu dữ liệu trên máy."}, 500
            self.reply(status, json.dumps(data, ensure_ascii=False).encode(), "application/json")

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    with server(args.data) as app:
        url = f"http://127.0.0.1:{app.server_port}"
        print("OC11 Marketing Hub", url, flush=True)
        if not args.no_browser:
            threading.Timer(0.3, webbrowser.open, args=(url,)).start()
        try:
            app.serve_forever()
        except KeyboardInterrupt:
            pass
