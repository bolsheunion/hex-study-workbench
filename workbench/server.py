"""Single-user loopback transport. The launch secret never appears in an HTTP URL."""
from __future__ import annotations

import hmac
import json
import secrets
import sqlite3
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .tasks import Tasks
from .model import MAX_BODY, ROOT, InputError, pack

STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/logo.svg": ("logo.svg", "image/svg+xml"),
    **{"/" + name + ".js": (name + ".js", "text/javascript; charset=utf-8")
       for name in ("app", "map", "library", "practice", "shared", "workspace")},
}


class Server(ThreadingHTTPServer):
    allow_reuse_address = False

    def __init__(self, service, port=0):
        super().__init__(("127.0.0.1", port), Handler)
        self.service = service
        self.tasks = Tasks(service)
        self.token = secrets.token_urlsafe(32)
        self.host = "127.0.0.1:" + str(self.server_port)
        self.origin = "http://" + self.host
        self.url = self.origin + "/#" + self.token

    def server_close(self):
        if hasattr(self, "service"):
            self.tasks.stop()
        super().server_close()


class Handler(BaseHTTPRequestHandler):
    server_version = "HexStudy"
    sys_version = ""
    timeout = 30

    def log_message(self, *args):
        pass

    def respond(self, status, content, mime="application/json; charset=utf-8"):
        raw = content if isinstance(content, bytes) else pack(content).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; script-src 'self'; style-src 'self'; "
                         "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; "
                         "object-src 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        try:
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def do_GET(self):
        if self.headers.get("Host") != self.server.host:
            return self.respond(403, {"error": "主机不匹配。"})
        if self.path == "/echoes.md":
            return self.respond(200, (ROOT / "examples/echoes.md").read_bytes(),
                                "text/plain; charset=utf-8")
        if self.path not in STATIC:
            return self.respond(404, {"error": "页面不存在。"})
        name, mime = STATIC[self.path]
        self.respond(200, (ROOT / "web" / name).read_bytes(), mime)

    def do_POST(self):
        if (self.headers.get("Host") != self.server.host
                or self.headers.get("Origin") != self.server.origin
                or not hmac.compare_digest(self.headers.get("X-Hex-Key", "").encode(),
                                           self.server.token.encode())):
            return self.respond(403, {"error": "当前页面未授权，请从工作台启动窗口重新进入。"})
        if (not self.path.startswith("/api/") or self.headers.get_content_type() != "application/json"
                or "Transfer-Encoding" in self.headers):
            return self.respond(400, {"error": "请求格式不支持。"})
        action = self.path[5:]
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 1 <= size <= MAX_BODY:
                return self.respond(413, {"error": "请求过大，请分批导入。"})
            data = json.loads(self.rfile.read(size).decode("utf-8"))
            if action == "quit":
                self.respond(200, {"ok": True})
                self.server.shutdown()
                return
            self.respond(200, self.server.tasks.dispatch(action, data))
        except InputError as exc:
            self.respond(400, {"error": str(exc)})
        except (ValueError, TypeError, RecursionError, OverflowError):
            self.respond(400, {"error": "数据格式有误，无法保存。"})
        except sqlite3.Error:
            self.respond(500, {"error": "本机存档读写失败，请检查磁盘、权限和数据库占用。"})
        except Exception as exc:
            print("Request error:", type(exc).__name__, file=sys.stderr)
            self.respond(500, {"error": "操作未完成，请检查输入后重试。"})
