"""Start the local OC11 editor on a Windows workstation."""
import argparse
import json
import mimetypes
import os
import re
import shutil
import sqlite3
import tempfile
import threading
import uuid
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from hub import Hub
from profiles import FOLDER
from media import Problem, poster, probe

STATIC = Path(__file__).parent / "static"
DEFAULT_ROOT = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local/share")) / "OC11MarketingHub"
UPLOADS = {".mp4": "video", ".mov": "video", ".webm": "video", ".mp3": "audio",
           ".wav": "audio", ".m4a": "audio", ".aac": "audio"}


def server(root, port=0):
    hub = Hub(root)

    class Handler(BaseHTTPRequestHandler):
        def headers_for(self, status, size, mime, filename=None):
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(size))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            if filename:
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')

        def reply(self, status, content, mime, filename=None):
            self.headers_for(status, len(content), mime, filename)
            self.end_headers()
            self.wfile.write(content)

        def local(self):
            return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

        def stream(self, path, filename=None):
            size = path.stat().st_size
            start, end = 0, size-1
            requested = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", "")) if not filename else None
            if requested:
                start = int(requested[1])
                end = min(int(requested[2] or end), end)
                if start > end:
                    return self.send_error(416)
            mime = mimetypes.guess_type(path)[0] or "application/octet-stream"
            with path.open("rb") as stream:
                self.headers_for(206 if requested else 200, end-start+1, mime, filename)
                self.send_header("Accept-Ranges", "bytes")
                if requested:
                    self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.end_headers()
                stream.seek(start)
                remaining = end-start+1
                while remaining:
                    block = stream.read(min(remaining, 256*1024))
                    if not block:
                        break
                    self.wfile.write(block)
                    remaining -= len(block)

        def do_GET(self):
            if not self.local():
                return self.send_error(403)
            paths = {"/": STATIC / "index.html", "/style.css": STATIC / "style.css", "/ui.js": STATIC / "ui.js"}
            path = paths.get(self.path)
            if re.fullmatch(r"/(images|renders)/[0-9a-f]{32}\.(jpg|png|webp|mp4|mov|webm|aac|mp3|wav|m4a)", self.path):
                path = hub.root / self.path[1:]
            if not path or not path.is_file():
                return self.send_error(404)
            try:
                self.stream(path)
            except ConnectionError:
                pass  # A video seek cancels the previous request.

        def upload(self, size):
            if not 0 < size <= 1024**3:
                raise Problem("Chọn video hoặc nhạc tối đa 1 GB.")
            meta = json.loads(unquote(self.headers["X-Media"]))
            suffix = meta["suffix"].lower()
            if suffix not in UPLOADS:
                raise Problem("Định dạng tư liệu chưa hỗ trợ.")
            name = f"images/{uuid.uuid4().hex}{suffix}"
            path = hub.root / name
            kind = UPLOADS[suffix]
            try:
                with path.open("xb") as output:
                    while size:
                        chunk = self.rfile.read(min(size, 1024**2))
                        if not chunk:
                            raise Problem("Tải tệp bị gián đoạn.")
                        output.write(chunk)
                        size -= len(chunk)
                duration, audio = probe(path, kind)
                if kind == "video":
                    poster(path)
                return hub.run("asset", dict(meta, file=name, kind=kind, duration=duration, has_audio=audio))
            except Exception:
                path.unlink(missing_ok=True)
                path.with_suffix(".jpg").unlink(missing_ok=True)
                raise

        def download(self, key, result):
            prefix = f"oc11-bai-{key}"
            files = result["files"]
            if result["legacy"]:
                return self.reply(200, result["legacy"], "image/jpeg", prefix+".jpg")
            if len(files) == 1:
                path = hub.root / files[0]
                return self.stream(path, prefix + path.suffix)
            with tempfile.TemporaryFile() as tmp:
                with zipfile.ZipFile(tmp, "w") as album:
                    for i, name in enumerate(files, 1):
                        album.write(hub.root / name, f"{i:03d}-{prefix}.jpg")
                self.headers_for(200, tmp.tell(), "application/zip", prefix+".zip")
                self.end_headers()
                tmp.seek(0)
                shutil.copyfileobj(tmp, self.wfile)

        def do_POST(self):
            if not self.local() or self.headers.get("Origin") != "http://" + self.headers["Host"]:
                return self.send_error(403)
            if not re.fullmatch(r"/api/[a-z]+", self.path):
                return self.send_error(404)
            action = self.path[5:]
            try:
                length = int(self.headers.get("Content-Length", 0))
                if action == "upload" and self.headers.get("X-Media"):
                    data = self.upload(length)
                else:
                    if self.headers.get_content_type() != "application/json":
                        return self.send_error(403)
                    if not 0 < length <= 30_000_000:
                        raise Problem("Hãy chọn ảnh dưới 21 MB.")
                    payload = json.loads(self.rfile.read(length))
                    if not isinstance(payload, dict):
                        raise Problem("Dữ liệu không hợp lệ.")
                    if action == "profiles":
                        with tempfile.TemporaryFile() as tmp:
                            hub.export_profiles(tmp)
                            self.headers_for(200, tmp.tell(), "application/zip", "OC11-HoSo.zip")
                            self.end_headers()
                            tmp.seek(0)
                            return shutil.copyfileobj(tmp, self.wfile)
                    if action == "openfolder":
                        if os.name != "nt":
                            raise Problem("Mở đường dẫn hồ sơ trong trình quản lý tệp.")
                        os.startfile(hub.root / FOLDER)
                        return self.reply(200, b"true", "application/json")
                    if action == "asset":
                        for field in ("file", "duration", "kind", "has_audio"):
                            payload.pop(field, None)
                    data = hub.run(action, payload)
                    if action == "download":
                        return self.download(int(payload["id"]), data)
                status = 200
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                data, status = {"error": str(exc)}, 409
            except ConnectionError:
                return
            except (OSError, RuntimeError, sqlite3.Error) as exc:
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
