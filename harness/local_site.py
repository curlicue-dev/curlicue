"""A small web server for this computer only, shared by the control centre and the picture maker.

Checks on every request: the Host header, the Origin header, a cookie, and for changes also a token header.
Without these, any website open in a browser could send commands.
"""
import http.server
import json
import mimetypes
import secrets
import sqlite3
import sys
import time
from urllib.parse import parse_qs, unquote, urlsplit

import config
from harness import report, trust
from harness.files import CommandError, Refused, inside, real
from harness.models import ModelError
from harness.snapshots import SnapshotError

POLICY = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; media-src 'self'; connect-src 'self'; "
          "font-src 'self'; frame-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


class LocalSite(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False
    first_page = "index.html"

    def __init__(self, handler, port):
        super().__init__((config.HOST, port), handler)
        self.token = secrets.token_urlsafe(32)               # sent with every change
        self.cookie = secrets.token_urlsafe(32)              # proves this is our own window
        self.launch_codes = {}                               # one-time codes that hand out the cookie
        self.address = f"{config.HOST}:{self.server_address[1]}"

    def handle_error(self, request, client_address):
        """A window that closes in the middle of a request is normal, not an error."""
        if not isinstance(sys.exception(), OSError):
            super().handle_error(request, client_address)

    def launch_address(self):
        code = secrets.token_urlsafe(24)
        self.launch_codes[code] = time.monotonic() + 60
        return f"http://{self.address}/open?code={code}"

    def use_code(self, code):
        return self.launch_codes.pop(code, 0) > time.monotonic()


def _plain(error):
    """For everybody, whatever went wrong."""
    if isinstance(error, MemoryError):
        return "The computer has run out of memory. Close other apps, then try again."
    if isinstance(error, sqlite3.Error):
        said = str(error).lower()
        return "The drive is full, so nothing can be saved. Make some room, then try again." if "full" in said else "Another program is holding on to the files of Curlicue. Try it again in a moment." if "locked" in said else "Something in Curlicue broke. Try it again, and if it stays, open Curlicue again."
    if isinstance(error, OSError):
        return trust.plain(error)
    return "Something in Curlicue broke. Try it again, and if it stays, open Curlicue again."


class LocalHandler(http.server.BaseHTTPRequestHandler):
    """GET /api/x-y runs get_x_y(query), POST /api/x-y runs post_x_y(data). Everything else is a file from the ui folder."""
    server: LocalSite
    big = {}                                                 # paths that may send more than 1 MB: {path: bytes}
    special = {}                                             # paths that send something other than JSON
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    # ------------------------------------------------------------ the checks
    def _allowed(self, changing):
        if self.headers.get("Host") != self.server.address:
            return False
        origin = self.headers.get("Origin")
        if origin is not None and origin != f"http://{self.server.address}":
            return False
        if self.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none"):
            return False
        cookies = dict(part.strip().split("=", 1) for part in self.headers.get("Cookie", "").split(";") if "=" in part)
        if not secrets.compare_digest(cookies.get("harness", "").encode(), self.server.cookie.encode()):
            return False
        return not changing or secrets.compare_digest(self.headers.get("X-Token", "").encode(), self.server.token.encode())

    def _send(self, status, body=b"", kind="application/json", headers=(), policy=POLICY):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(status)
        for name, value in (("Content-Type", kind), ("Content-Length", str(len(body))), ("Content-Security-Policy", policy),
                            ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"),
                            ("Cross-Origin-Resource-Policy", "same-origin"), ("Cache-Control", "no-store"), *headers):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _answer(self, action):
        try:
            result = action()
            self._send(200, {"ok": True, **(result if isinstance(result, dict) else {})})
        except (CommandError, Refused, ModelError, SnapshotError) as error:
            self._send(400, {"ok": False, "error": str(error)})
        except (KeyError, TypeError, ValueError) as error:
            self._slip(error)
            self._send(400, {"ok": False, "error": f"That request was not understood: {error!r}", "slip": True})
        except Exception as error:                               # FOUND by throwing nonsense at it: what nobody expected, such as a database on a full drive, got no answer at all
            self._slip(error)
            self._send(500, {"ok": False, "error": _plain(error), "slip": True})

    def _slip(self, error):
        """Nobody should ever see such an error, so a report has it."""
        where = urlsplit(self.path).path.removeprefix("/api/")
        if "private" not in where:
            report.remember(where, repr(error))

    def do_GET(self):
        parts = urlsplit(self.path)
        path, query = unquote(parts.path), {k: v[0] for k, v in parse_qs(parts.query).items()}
        if path == "/open" and self.headers.get("Host") == self.server.address and self.server.use_code(query.get("code", "")):
            return self._send(303, headers=(("Location", "/"), ("Set-Cookie", f"harness={self.server.cookie}; HttpOnly; SameSite=Strict; Path=/")))
        if not self._allowed(changing=False):
            return self._send(403, b"Open the control centre by running main.py.", "text/plain")
        if path in self.special:
            return getattr(self, self.special[path])(query)
        if path.startswith("/api/"):
            action = getattr(self, "get_" + path[5:].replace("-", "_"), None)
            return self._answer(lambda: action(query)) if action else self._send(404, {"ok": False, "error": "unknown"})
        file = real(config.UI_DIR / (path.lstrip("/") or self.server.first_page))
        if ":" in path or not inside(file, real(config.UI_DIR)) or not file.is_file():
            return self._send(404, b"not found", "text/plain")
        kind = "text/javascript" if file.suffix == ".js" else mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        self._send(200, file.read_bytes(), kind + "; charset=utf-8" if kind.startswith("text/") else kind)


    def do_POST(self):
        size = self.headers.get("Content-Length") or "0"
        length = int(size) if size.isdecimal() else -1
        ours, most = self._allowed(changing=True), self.big.get(self.path, 1_000_000)
        if not ours or not 0 <= length <= most:
            left = length if 0 < length <= (200_000_000 if ours else 1_000_000) else 0
            self.connection.settimeout(3)                        # some say that more comes than they send
            try:
                while left > 0 and (piece := self.rfile.read(min(left, 2**20))):      # or Windows drops the connection before the answer arrives
                    left -= len(piece)
            except OSError:
                pass
            self.close_connection = True
            return self._send(413, {"ok": False, "error": "That is too big to send."}) if ours and length > most else self._send(403, {"ok": False, "error": "Not allowed."})
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            data = None
        if not isinstance(data, dict):
            return self._send(400, {"ok": False, "error": "That was not JSON."})
        action = getattr(self, "post_" + self.path.removeprefix("/api/").replace("-", "_"), None) if self.path.startswith("/api/") else None
        self._answer(lambda: action(data)) if action else self._send(404, {"ok": False, "error": "unknown"})
