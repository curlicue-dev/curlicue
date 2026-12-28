"""A live connection to a server (WebSocket), as a client: only what phone.py needs of RFC 6455."""
import base64
import hashlib
import os
import socket
import struct
import threading
from urllib.parse import urlsplit

from harness import trust

MOST = 4_000_000


class Refused(OSError):
    """The server answered, but does not want this connection. code: its number."""
    def __init__(self, code):
        super().__init__(f"The server refused the connection ({code}).")
        self.code = code


class Wire:
    def __init__(self, address, passes, timeout=20):
        """address: http(s)://…; passes: the words for Sec-WebSocket-Protocol, the first is the name of what we speak."""
        at = urlsplit(address)
        safe = at.scheme == "https"
        raw = socket.create_connection((at.hostname, at.port or (443 if safe else 80)), timeout)
        try:
            raw = self.socket = trust.context().wrap_socket(raw, server_hostname=at.hostname) if safe else raw
            self.sending, self.rest, self.closed = threading.Lock(), b"", False
            key = base64.b64encode(os.urandom(16)).decode()
            self.socket.sendall((f"GET {at.path or '/'} HTTP/1.1\r\nHost: {at.netloc}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
                                 f"Sec-WebSocket-Version: 13\r\nSec-WebSocket-Protocol: {', '.join(passes)}\r\nUser-Agent: Curlicue\r\n\r\n").encode())
            head = b""
            while b"\r\n\r\n" not in head:
                more = self.socket.recv(4096)
                if not more or len(head) > 20_000:
                    raise OSError("The server hung up.")
                head += more
            head, self.rest = head.split(b"\r\n\r\n", 1)
            first, *lines = head.decode("latin-1").split("\r\n")
            code = int(first.split(" ")[1]) if first.startswith("HTTP/1.1 ") else 0
            if code != 101:
                raise Refused(code)
            told = {k.strip().lower(): v.strip() for k, _, v in (line.partition(":") for line in lines)}
            if told.get("sec-websocket-accept") != base64.b64encode(hashlib.sha1(f"{key}258EAFA5-E914-47DA-95CA-C5AB0DC85B11".encode()).digest()).decode():
                raise OSError("That is not a live connection.")
        except BaseException:
            raw.close()
            raise

    def send(self, data):
        """bytes go as they are, a text as text."""
        self._frame(1 if isinstance(data, str) else 2, data.encode() if isinstance(data, str) else data)

    def _frame(self, kind, data):
        size, mask = len(data), os.urandom(4)
        head = bytes([0x80 | kind]) + (bytes([0x80 | size]) if size < 126 else b"\xfe" + struct.pack(">H", size) if size < 65536 else b"\xff" + struct.pack(">Q", size))
        long = (mask * (size // 4 + 1))[:size]
        body = (int.from_bytes(data, "little") ^ int.from_bytes(long, "little")).to_bytes(size, "little") if size else b""
        with self.sending:
            self.socket.sendall(head + mask + body)

    def _take(self, size):
        while len(self.rest) < size:
            more = self.socket.recv(65536)
            if not more:
                raise OSError("The connection ended.")
            self.rest += more
        out, self.rest = self.rest[:size], self.rest[size:]
        return out

    def read(self, seconds):
        """The next message: bytes or a text. Raises TimeoutError when nothing comes for so long, OSError when it is over."""
        whole, first = b"", 0
        while True:
            self.socket.settimeout(seconds if not whole and not self.rest else 20)
            start = self._take(1)[0]
            self.socket.settimeout(20)
            size = self._take(1)[0] & 0x7F
            if size > 125:
                size = struct.unpack(">H", self._take(2))[0] if size == 126 else struct.unpack(">Q", self._take(8))[0]
            if size + len(whole) > MOST:
                raise OSError("Too big.")
            kind, data = start & 15, self._take(size)
            if kind == 8:
                raise Refused(struct.unpack(">H", data[:2])[0] if len(data) > 1 else 1005)
            if kind == 9:
                self._frame(10, data)
            elif kind < 3:
                whole, first = whole + data, first or kind
                if start & 0x80:
                    return whole.decode("utf-8", "replace") if first == 1 else whole

    def close(self):
        if not self.closed:
            self.closed = True
            try:
                self.socket.settimeout(2)
                self._frame(8, struct.pack(">H", 1000))
            except OSError:
                pass
            try:
                self.socket.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.socket.close()
