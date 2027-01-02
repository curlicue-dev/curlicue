"""Connectors: tools of other services and programs that a model may use in Chat, through MCP (modelcontextprotocol.io).

A connector is an address on the web, or a program on this computer. The user adds each one, switches it on in the Tools
menu of a chat, and is asked before a tool runs, until they say "always" for that tool. Keys and sign-ins are locked with
Windows (DPAPI), so that only this user on this computer can read them. They never sync.
"""
import base64
import ctypes
import hashlib
import html
import http.server
import ipaddress
import json
import os
import queue
import re
import secrets
import shlex
import shutil
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from ctypes import wintypes
from urllib.parse import parse_qs, urlencode, urlsplit

import config
from harness import trust
from harness.files import UNREAD, CommandError, keep as keep_file, own
from harness.sandbox import NO_WINDOW, Job

VERSION = "2025-06-18"
KEY = re.compile(r"mcp-[0-9a-f]{8}\Z")
SUGGESTED = config.PROJECT_DIR / "profiles" / "connectors.json"
MOST_BYTES, SECONDS = 8_000_000, 90
ANSWER_LETTERS = 12_000                                          # of what a tool answers, for the model


class SignIn(CommandError):
    """The service wants to know who asks."""

    def __init__(self, asked=""):
        super().__init__("This connector needs you to sign in, or a key.")
        self.asked = asked                                       # its WWW-Authenticate header


class Gone(CommandError):
    """The visit is over, a new one has to begin."""


# ------------------------------------------------------------ secrets
class _Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]


def _windows(name, data):
    source, result = ctypes.create_string_buffer(data, len(data)), _Blob()
    given = _Blob(len(data), ctypes.cast(source, ctypes.POINTER(ctypes.c_char)))
    if not getattr(ctypes.windll.crypt32, name)(ctypes.byref(given), None, None, None, None, 1, ctypes.byref(result)):
        raise OSError("Windows could not lock or open the key.")
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(result.data, ctypes.c_void_p))


def lock(secret):
    return base64.b64encode(_windows("CryptProtectData", json.dumps(secret).encode())).decode()


def unlock(text):
    try:
        return json.loads(_windows("CryptUnprotectData", base64.b64decode(text))) if text else {}
    except (OSError, ValueError):
        return {}                                                # from another computer or user: sign in again


# ------------------------------------------------------------ the web
def _at_home(host):
    """Is it this computer or something in the user's own network?"""
    try:
        return all((ip := ipaddress.ip_address(row[4][0].split("%")[0])).is_loopback or ip.is_private for row in socket.getaddrinfo(host, None))
    except (OSError, ValueError, UnicodeError):
        return False


def check_address(address):
    address = str(address).strip()
    if address and "://" not in address:                         # as people write it: example.com/mcp
        address = ("http://" if _at_home(urlsplit(f"//{address}").hostname or "") else "https://") + address
    parts = urlsplit(address)
    if parts.username or not parts.hostname or parts.scheme not in ("https", "http") or len(address) > 2000:
        raise CommandError("Type the whole address of the connector, such as https://example.com/mcp")
    if parts.scheme == "http" and not _at_home(parts.hostname):
        raise CommandError("An address on the internet has to begin with https://, or others could read along.")
    return address


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, answer, code, message, headers, new):
        return None                                              # a key must never be handed on to another address


_open = urllib.request.build_opener(_Stay, trust.Checked()).open


def _get(address):
    """JSON from an address that a service named, or None."""
    try:
        with _open(urllib.request.Request(check_address(address), headers={"User-Agent": "curlicue", "Accept": "application/json"}), timeout=15) as answer:
            found = json.loads(answer.read(1_000_000))
            return found if isinstance(found, dict) else None
    except (CommandError, OSError, ValueError):
        return None


class Web:
    """A connector with an address (Streamable HTTP)."""

    def __init__(self, address, headers):
        self.address, self.headers, self.visit, self.number = address, headers, None, 0      # headers(): the key, as it is now

    def _post(self, body):
        headers = {"User-Agent": "curlicue", "Content-Type": "application/json", "Accept": "application/json, text/event-stream", "MCP-Protocol-Version": VERSION, **self.headers()}
        if self.visit:
            headers["Mcp-Session-Id"] = self.visit
        try:
            return _open(urllib.request.Request(self.address, data=json.dumps(body).encode(), headers=headers), timeout=SECONDS)
        except urllib.error.HTTPError as error:
            with error:
                if error.code == 401:
                    raise SignIn(error.headers.get("WWW-Authenticate", "")) from None
                if error.code == 404 and self.visit:
                    self.visit = None
                    raise Gone("The visit is over.") from None
                if error.code in (301, 302, 307, 308):
                    raise CommandError(f"This connector has moved to {error.headers.get('Location', 'another address')[:200]}. Add it with that address.") from None
                told = " ".join(re.sub(r"<[^>]+>", " ", error.read(2000).decode("utf-8", "replace")).split())[:200]
                raise CommandError({403: "It does not allow this. The key may lack a right.", 404: "There is no connector at that address.", 405: "There is no connector at that address.", 429: "It asks to slow down. Try again in a minute."}.get(error.code, f"It answered with error {error.code}. {told}")) from None
        except (OSError, ValueError) as error:
            raise CommandError(f"The connector cannot be reached. {trust.plain(error)}") from None

    def ask(self, method, params=None, stop=None):
        self.number += 1
        number = self.number
        with self._post({"jsonrpc": "2.0", "id": number, "method": method, **({"params": params} if params is not None else {})}) as answer:
            if answer.headers.get("Mcp-Session-Id"):
                self.visit = answer.headers["Mcp-Session-Id"]
            try:
                if "event-stream" not in answer.headers.get("Content-Type", ""):
                    return _result(json.loads(answer.read(MOST_BYTES)))
                lines, size, end = [], 0, time.monotonic() + 10 * SECONDS
                while line := answer.readline(MOST_BYTES):       # it may tell how far it is before the answer comes
                    size += len(line)
                    if stop and stop.is_set() or size > MOST_BYTES or time.monotonic() > end:
                        break
                    line = line.decode("utf-8", "replace").rstrip("\r\n")
                    if line.startswith("data:"):
                        lines.append(line[5:].removeprefix(" "))
                    elif not line and lines:
                        message, lines = json.loads("\n".join(lines) or "{}"), []
                        if isinstance(message, dict) and message.get("id") == number and "method" not in message:
                            return _result(message)
                if lines and (message := json.loads("\n".join(lines))).get("id") == number:
                    return _result(message)
            except (OSError, ValueError) as error:
                raise CommandError(f"The connector broke off in the middle. {trust.plain(error)}") from None
        raise CommandError("The connector gave no answer.")

    def tell(self, method):
        self._post({"jsonrpc": "2.0", "method": method}).close()

    def close(self):
        pass


class Program:
    """A connector that is a program on this computer. It talks over its own input and output."""

    def __init__(self, command, env):
        words = [w[1:-1] if len(w) > 1 and w[0] == w[-1] == '"' else w for w in shlex.split(command, posix=False)]
        found = shutil.which(words[0]) if words else None
        if not found:
            raise CommandError(f"The program {words[0] if words else ''} is not on this computer.")
        self.answers, self.number, self.said, self.job, self.turn = queue.Queue(), 0, [], Job(), threading.Lock()
        try:
            self.process = self.job.popen([found, *words[1:]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env={**os.environ, **env}, creationflags=NO_WINDOW)
        except OSError as error:
            self.job.close()
            raise CommandError(f"The program could not start. {trust.plain(error)}") from None
        threading.Thread(target=self._listen, daemon=True).start()
        threading.Thread(target=self._mutter, daemon=True).start()

    def _listen(self):
        for line in self.process.stdout:
            try:
                message = json.loads(line)
            except ValueError:
                continue                                         # some print a greeting
            if isinstance(message, dict):
                self.answers.put(message)
        self.answers.put(None)

    def _mutter(self):
        for line in self.process.stderr:
            self.said = [*self.said, line.decode("utf-8", "replace").strip()][-6:]

    def _write(self, message):
        try:
            self.process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}).encode() + b"\n")
            self.process.stdin.flush()
        except (OSError, ValueError):
            raise Gone("The program has ended. " + " ".join(self.said)[-300:]) from None

    def ask(self, method, params=None, stop=None):
        with self.turn:
            return self._one(method, params, stop)

    def _one(self, method, params, stop):
        self.number += 1
        self._write({"id": self.number, "method": method, **({"params": params} if params is not None else {})})
        end = time.monotonic() + SECONDS * 2                     # the first start may download something
        while time.monotonic() < end and not (stop and stop.is_set()):
            try:
                message = self.answers.get(timeout=0.25)
            except queue.Empty:
                continue
            if message is None:
                raise Gone("The program has ended. " + " ".join(self.said)[-300:])
            if "method" in message and "id" in message:          # it asks something of us, and we offer nothing
                self._write({"id": message["id"], **({"result": {}} if message["method"] == "ping" else {"error": {"code": -32601, "message": "not offered"}})})
            elif message.get("id") == self.number:
                return _result(message)
        raise CommandError("The connector gave no answer.")

    def tell(self, method):
        self._write({"method": method})

    def close(self):
        self.job.kill()
        self.process.wait()
        self.job.close()
        for pipe in (self.process.stdin, self.process.stdout, self.process.stderr):
            try:
                pipe.close()
            except OSError:                                      # something was still on its way
                pass


def _result(message):
    if not isinstance(message, dict):
        raise CommandError("The connector sent something that could not be read.")
    if message.get("error"):
        raise CommandError(f"The connector says: {str(message['error'].get('message', message['error']) if isinstance(message['error'], dict) else message['error'])[:300]}")
    return message.get("result") or {}


# ------------------------------------------------------------ signing in with the browser (OAuth 2.1 with PKCE)
PAGE = "<!doctype html><meta charset=utf-8><title>Curlicue</title><body style='font:17px Segoe UI,sans-serif;background:#1f1e1c;color:#f0eee9;display:grid;place-items:center;height:90vh'><p>%s</p>"


def _discover(address, asked):
    """Where to sign in for this connector, and what for."""
    parts, named = urlsplit(address), re.search(r'resource_metadata="?([^",\s]+)', asked)
    home, path = f"{parts.scheme}://{parts.netloc}", parts.path.rstrip("/")
    about = next(filter(None, map(_get, dict.fromkeys(filter(None, (named and named[1], f"{home}/.well-known/oauth-protected-resource{path}", f"{home}/.well-known/oauth-protected-resource"))))), {})
    server = urlsplit(str((about.get("authorization_servers") or [home])[0]))
    base, way = f"{server.scheme}://{server.netloc}", server.path.rstrip("/")
    known = next((m for m in map(_get, dict.fromkeys((f"{base}/.well-known/oauth-authorization-server{way}", f"{base}/.well-known/openid-configuration{way}", f"{base}{way}/.well-known/openid-configuration", f"{base}/.well-known/oauth-authorization-server")))
                  if m and m.get("authorization_endpoint") and m.get("token_endpoint")), None)
    if not known:
        raise CommandError("This connector does not say how to sign in. If it gives you a key, add it with that.")
    scope = re.search(r'scope="([^"]+)"', asked)
    return known, scope[1] if scope else " ".join(about.get("scopes_supported") or []), str(about.get("resource") or address)


def _form(address, values):
    request = urllib.request.Request(check_address(address), data=urlencode(values).encode(), headers={"User-Agent": "curlicue", "Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with _open(request, timeout=30) as answer:
            found = json.loads(answer.read(1_000_000))
    except urllib.error.HTTPError as error:
        with error:
            raise CommandError(f"Signing in did not work: {error.read(300).decode('utf-8', 'replace')}") from None
    except (OSError, ValueError) as error:
        raise CommandError(f"Signing in did not work. {trust.plain(error)}") from None
    if not isinstance(found, dict) or not found.get("access_token"):
        raise CommandError("Signing in did not work: the service sent no key.")
    return found


def sign_in(address, asked, stop, open_browser=webbrowser.open):
    """Lets the user sign in with their browser. Answers what to keep."""
    known, scope, resource = _discover(address, asked)
    came, state, proof = queue.Queue(), secrets.token_urlsafe(24), secrets.token_urlsafe(48)

    class Back(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            parts = urlsplit(self.path)
            said = {k: v[0] for k, v in parse_qs(parts.query).items()}
            good = parts.path == "/back" and secrets.compare_digest(said.get("state", "").encode(), state.encode())
            body = (PAGE % ("You are signed in. You can close this page and go back to Curlicue." if good and said.get("code") else html.escape("That did not work. " + said.get("error_description", "")[:200]))).encode()
            self.send_response(200 if good else 400)
            for name, value in (("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(body))), ("Connection", "close")):
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)
            if good:
                came.put(said)

        def log_message(self, *_):
            pass

    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Back) as door:
        threading.Thread(target=door.serve_forever, args=(0.2,), daemon=True).start()
        try:
            back = f"http://127.0.0.1:{door.server_address[1]}/back"
            if not known.get("registration_endpoint"):
                raise CommandError("This connector does not let new apps sign in by themselves. If it gives you a key, add it with that.")
            request = urllib.request.Request(check_address(known["registration_endpoint"]), headers={"User-Agent": "curlicue", "Content-Type": "application/json", "Accept": "application/json"}, data=json.dumps(
                {"client_name": "Curlicue", "redirect_uris": [back], "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"], "token_endpoint_auth_method": "none", **({"scope": scope} if scope else {})}).encode())
            try:
                with _open(request, timeout=30) as answer:
                    app = json.loads(answer.read(1_000_000))
                client = {"client_id": app["client_id"], **({"client_secret": app["client_secret"]} if app.get("client_secret") else {})}
            except (OSError, ValueError, KeyError, TypeError) as error:
                raise CommandError("This service does not let Curlicue sign in by itself. If it gives out keys, paste one under Key instead.") from None
            challenge = base64.urlsafe_b64encode(hashlib.sha256(proof.encode()).digest()).rstrip(b"=").decode()
            page = check_address(known["authorization_endpoint"])
            open_browser(page + ("&" if "?" in page else "?") + urlencode({"response_type": "code", "client_id": client["client_id"], "redirect_uri": back, "state": state, "code_challenge": challenge,
                                                                          "code_challenge_method": "S256", "resource": resource, **({"scope": scope} if scope else {})}))
            end = time.monotonic() + 300
            while time.monotonic() < end and not stop.is_set():
                try:
                    said = came.get(timeout=0.3)
                    break
                except queue.Empty:
                    continue
            else:
                raise CommandError("Signing in was not finished.")
        finally:
            door.shutdown()
    if not said.get("code"):
        raise CommandError(f"The service said no: {said.get('error_description') or said.get('error', '')}"[:300])
    got = _form(known["token_endpoint"], {"grant_type": "authorization_code", "code": said["code"], "redirect_uri": back, "code_verifier": proof, "resource": resource, **client})
    return {**client, "token_endpoint": known["token_endpoint"], "resource": resource, **_fresh(got)}


def _fresh(got):
    return {"access": got["access_token"], **({"refresh": got["refresh_token"]} if got.get("refresh_token") else {}), "until": time.time() + float(got.get("expires_in") or 10**9)}


# ------------------------------------------------------------ all of them
class Connectors:
    def __init__(self, tell=lambda message: None, folder=None):
        self.tell, self.file = tell, (folder or config.DATA_DIR) / "connectors.json"
        self.lock, self.lines, self.signing = threading.RLock(), {}, {}
        self.unread = False                                      # it is there, and another program had it: then nothing may be written over it
        try:
            self.rows = [r for r in own(self.file, [], lambda rows: all(isinstance(r["key"], str) and isinstance(r["name"], str) for r in rows)) if KEY.match(r["key"]) and r["name"]]
        except CommandError:
            self.rows, self.unread = [], True

    def _save(self):
        if self.unread:
            raise CommandError(UNREAD)
        self.file.parent.mkdir(parents=True, exist_ok=True)
        keep_file(self.file, json.dumps(self.rows, indent=1, ensure_ascii=False))
        self.tell({"type": "connectors", "changed": True})

    def row(self, key):
        found = next((r for r in self.rows if r["key"] == key), None)
        if not found:
            raise CommandError("That connector is not here any more.")
        return found

    # ---------------------------------------- for the window
    def view(self):
        """Never with a key in it."""
        have = {r.get("address") for r in self.rows}
        return {"connectors": [{**{k: r.get(k, "") for k in ("key", "name", "address", "command", "state", "problem")}, "signing": r["key"] in self.signing, "secret": bool(r.get("secret")), "cost": self.cost(r),
                                "tools": [{"name": t["name"], "title": t.get("title") or t["name"], "about": t.get("description", "")[:300], "on": t["name"] not in r.get("off", []), "always": t["name"] in r.get("always", [])} for t in r.get("tools", [])]} for r in self.rows],
                "suggested": [s for s in json.loads(SUGGESTED.read_text("utf-8")) if s["address"] not in have]}

    def choices(self):
        """For the Tools menu of a chat."""
        return [{"key": r["key"], "name": r["name"], "about": ", ".join(t.get("title") or t["name"] for t in self._used(r))[:90] or "No tools", "cost": self.cost(r), "sign": "plug"} for r in self.rows if r.get("state") == "ready"]

    @staticmethod
    def _used(row):
        return [t for t in row.get("tools", []) if t["name"] not in row.get("off", [])]

    def cost(self, row):
        return round(sum(len(json.dumps(self._function(row, t))) for t in self._used(row)) / 4, -1)

    # ---------------------------------------- adding and changing
    def add(self, name="", address="", command="", token="", header="", env=()):
        """header: the name of the header that carries the key. Without one it is Authorization: Bearer."""
        address, command, token = str(address or "").strip(), str(command or "").strip(), str(token or "").strip()
        if bool(address) == bool(command):
            raise CommandError("Give the address of the connector, or a program that starts it.")
        if address:
            address = check_address(address)
        if header and not re.fullmatch(r"[A-Za-z0-9-]{1,60}", str(header)) or re.search(r"[\r\n]", token):
            raise CommandError("That key or header cannot be used.")
        name = " ".join(str(name).split())[:40] or (urlsplit(address).hostname if address else command.split()[0])
        secret = {**({"token": token, "header": str(header or "")} if token else {}), **({"env": {str(k): str(v) for k, v in dict(env).items()}} if env else {})}
        row = {"key": f"mcp-{secrets.token_hex(4)}", "name": name, "address": address, "command": command, "secret": lock(secret) if secret else "", "tools": [], "off": [], "always": [], "state": "new", "problem": ""}
        with self.lock:
            self.rows.append(row)
            try:
                self._save()
            except (OSError, CommandError):                      # a full drive: what was refused is not there either
                self.rows.remove(row)
                raise
        self.check(row["key"])
        return {"key": row["key"]}

    def remove(self, key):
        with self.lock:
            row = self.row(key)
            if key in self.signing:
                self.signing.pop(key).set()
            self.hang_up(key)
            self.rows.remove(row)
            self._save()

    def set_tool(self, key, tool, on=None, always=None):
        with self.lock:
            row = self.row(key)
            for name, wanted in (("off", None if on is None else not on), ("always", always)):
                if wanted is not None:
                    row[name] = sorted({*row.get(name, []), tool} if wanted else {*row.get(name, [])} - {tool})
            self._save()

    def check(self, key):
        """Connects, and asks which tools there are."""
        row = self.row(key)
        self.hang_up(key)
        try:
            tools, more = [], {}
            for _ in range(20):
                found = self._ask(row, "tools/list", more)
                tools += [{k: t[k] for k in ("name", "title", "description", "inputSchema", "annotations") if k in t} for t in found.get("tools", []) if isinstance(t, dict) and isinstance(t.get("name"), str)]
                if not found.get("nextCursor"):
                    break
                more = {"cursor": found["nextCursor"]}
            state, problem = "ready", "" if tools else "It has no tools."
        except SignIn as error:
            state, problem, tools, row["asked"] = "sign-in", str(error), row.get("tools", []), error.asked[:1000]
        except CommandError as error:
            state, problem, tools = "problem", str(error), row.get("tools", [])
        with self.lock:
            row.update(state=state, problem=problem, tools=tools)
            if row in self.rows:
                self._save()
        return {"state": state, "problem": problem}

    def sign_in(self, key):
        """Opens the browser and waits in the background."""
        row, stop = self.row(key), threading.Event()
        if not row.get("address"):
            raise CommandError("A program on this computer needs no sign-in.")
        with self.lock:
            if key in self.signing:
                self.signing[key].set()
            self.signing[key] = stop

        def run():
            problem = ""
            try:
                got = sign_in(row["address"], row.get("asked", ""), stop)
                with self.lock:
                    row["secret"] = lock({**{k: v for k, v in unlock(row.get("secret")).items() if k not in ("token", "header")}, "oauth": got})
            except CommandError as error:
                problem = str(error)
            except Exception as error:                           # noqa: BLE001  (whatever a strange service sends, the window has to hear of it)
                problem = f"Signing in did not work. {trust.plain(error)}"
            if self.signing.get(key) is not stop:
                return
            self.signing.pop(key, None)
            if problem:
                with self.lock:
                    row.update(state="sign-in", problem=problem)
                    self._save()
            else:
                self.check(key)
        threading.Thread(target=run, daemon=True).start()
        self.tell({"type": "connectors", "changed": True})

    # ---------------------------------------- talking to them
    def _headers(self, row):
        secret = unlock(row.get("secret"))
        if oauth := secret.get("oauth"):
            with self.lock:
                if oauth["until"] - time.time() < 60 and oauth.get("refresh"):
                    try:
                        got = _form(oauth["token_endpoint"], {"grant_type": "refresh_token", "refresh_token": oauth["refresh"], "client_id": oauth["client_id"], "resource": oauth["resource"], **({"client_secret": oauth["client_secret"]} if oauth.get("client_secret") else {})})
                    except CommandError:
                        raise SignIn() from None
                    oauth.update(_fresh(got))
                    row["secret"] = lock({**secret, "oauth": oauth})
                    self._save()
            return {"Authorization": f"Bearer {oauth['access']}"}
        if secret.get("token"):
            return {secret["header"]: secret["token"]} if secret.get("header") else {"Authorization": f"Bearer {secret['token']}"}
        return {}

    def _line(self, row):
        with self.lock:
            if row["key"] not in self.lines:
                line = Web(row["address"], lambda: self._headers(row)) if row.get("address") else Program(row["command"], unlock(row.get("secret")).get("env", {}))
                try:
                    line.ask("initialize", {"protocolVersion": VERSION, "capabilities": {}, "clientInfo": {"name": "Curlicue", "version": config.VERSION}})
                    line.tell("notifications/initialized")
                except BaseException:
                    line.close()
                    raise
                self.lines[row["key"]] = line
            return self.lines[row["key"]]

    def _ask(self, row, method, params, stop=None):
        for turn in range(2):
            try:
                return self._line(row).ask(method, params, stop)
            except Gone:
                self.hang_up(row["key"])
                if turn:
                    raise

    def hang_up(self, key=None):
        with self.lock:
            for one in [key] if key else list(self.lines):
                if line := self.lines.pop(one, None):
                    line.close()

    # ---------------------------------------- for the model
    @staticmethod
    def _function(row, tool):
        plain = lambda text: re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
        schema = tool.get("inputSchema")
        schema = {k: v for k, v in schema.items() if k != "$schema"} if isinstance(schema, dict) else {}
        return {"type": "function", "function": {"name": f"{plain(row['name'])[:20] or 'tool'}_{row['key'][4:7]}__{re.sub(r'[^A-Za-z0-9_-]', '_', tool['name'])[:36]}", "description": str(tool.get("description", ""))[:1500],
                                                 "parameters": {"type": "object", "properties": {}, **schema}}}

    def functions(self, keys):
        """What the model is told: (the list for the server, {name: (row, tool)})."""
        listed, known = [], {}
        for row in self.rows:
            if row["key"] in keys and row.get("state") == "ready":
                for tool in self._used(row):
                    one = self._function(row, tool)
                    if one["function"]["name"] not in known:
                        listed.append(one)
                        known[one["function"]["name"]] = (row, tool)
        return listed, known

    @staticmethod
    def allowed(row, tool):
        return tool["name"] in row.get("always", [])

    def call(self, row, tool, values, stop=None):
        """Uses a tool. Answers (text for the model, did it work)."""
        try:
            got = self._ask(row, "tools/call", {"name": tool["name"], "arguments": values}, stop)
        except SignIn as error:
            with self.lock:
                row.update(state="sign-in", problem=str(error), asked=error.asked[:1000])
                self._save()
            return "The user has to sign in to this connector again, in Connectors.", False
        except CommandError as error:
            return str(error), False
        parts = []
        for part in got.get("content") or []:
            if isinstance(part, dict):
                inside = part.get("resource") if isinstance(part.get("resource"), dict) else {}
                parts.append(str(part.get("text") or inside.get("text") or part.get("uri") or f"({part.get('type', 'something')} that cannot be shown)"))
        text = "\n".join(parts) or (json.dumps(got["structuredContent"], ensure_ascii=False) if got.get("structuredContent") else "(It answered with nothing.)")
        return text, not got.get("isError")
