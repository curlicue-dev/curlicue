"""open_page: loads a project's web page in a throwaway Edge and reports what happened.

Edge is not inside the AppContainer, so the page is boxed in differently:
* a temporary profile, deleted afterwards
* every address except the page's own local port goes to a dead proxy
* a Content-Security-Policy header that also forbids other addresses
* control goes through private pipes, so there is no debugging port for a page to find
"""
import base64
import functools
import http.server
import json
import mimetypes
import msvcrt
import os
import posixpath
import re
import secrets
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote, urlsplit

import config
from harness import library, monitor, survey
from harness.commands import brackets
from harness.files import CommandError, Refused, Workspace
from harness.models import LowMemory
from harness.sandbox import Job, Unseen, away

TOOLS = Path(__file__).parent / "page_tools"
PLAYER = TOOLS / "player.js"
FILLER = PLAYER.with_name("filler.js")
POLICY = ("default-src 'self' 'unsafe-inline' 'unsafe-eval' data: blob:; frame-ancestors 'self'; "
          "form-action 'self'; webrtc 'block'")
KEYS = {
    "enter": ("Enter", "Enter", 13, "\r"), "space": (" ", "Space", 32, " "), "escape": ("Escape", "Escape", 27, ""),
    "tab": ("Tab", "Tab", 9, ""), "backspace": ("Backspace", "Backspace", 8, ""),
    "up": ("ArrowUp", "ArrowUp", 38, ""), "down": ("ArrowDown", "ArrowDown", 40, ""),
    "left": ("ArrowLeft", "ArrowLeft", 37, ""), "right": ("ArrowRight", "ArrowRight", 39, ""),
}


@dataclass
class PageResult:
    title: str = ""
    errors: list = field(default_factory=list)
    console: list = field(default_factory=list)
    text: str = ""
    screenshots: list = field(default_factory=list)
    tests: list = field(default_factory=list)            # [{"name", "ok", "error"}]
    froze: bool = False
    info: dict = field(default_factory=dict)
    boxes: str = ""                                        # what is where, measured: see BOXES
    phone: str = ""                     # a picture at the width of a phone, and what was measured there
    phone_boxes: str = ""
    unclear: list = field(default_factory=list)            # what a visitor cannot understand, measured: see UNCLEAR
    played: list = field(default_factory=list)             # what broke when the app played the game: see page_tools/player.js
    did: str = ""                                          # what was clicked and pressed before the second screenshot

    def summary(self):
        lines = [f"Page title: {self.title or '(none)'}"]
        if self.froze:
            lines.append("THE PAGE FROZE. Look for an endless loop.")
        lines.append("Errors:\n" + "\n".join(f"- {e}" for e in self.errors[:15]) if self.errors else "No errors.")
        if self.console:
            lines.append("Console:\n" + "\n".join(f"- {c}" for c in self.console[:15]))
        if self.info:
            lines.append("On the page: " + ", ".join(f"{k} {v}" for k, v in self.info.items()))
        if self.text:
            lines.append(f"Visible text: {self.text[:700]}")
        return "\n".join(lines)


CONTAINS = re.compile(r"^(\s*)assert\((?!!)([^;&|]+?)\.includes\(([^;&|]+?)\)(\s*,\s*[^;]+)?\);\s*$", re.M)
EQUALS = re.compile(r"""^(\s*)assert\((?!!)([^;&|=<>]+?)\s*===\s*(["'`][^"'`;]*["'`]|-?[\d.]+|true|false|null)(\s*,\s*[^;]+)?\);\s*$""", re.M)


def clearer(code):
    """"expected something true, got false" helps nobody. The same check with the real values in its message, on the same line."""
    code = CONTAINS.sub(lambda m: f"{m[1]}assertContains({m[2]}, {m[3]}{m[4] or ''});", code)
    return EQUALS.sub(lambda m: f"{m[1]}assertEqual({m[2]}, {m[3]}{m[4] or ''});", code)


REOPEN = re.compile(r"(?:(?:const|let|var)\s+)?(?:\w+\s*=\s*)?await\s+reopen\(\)[ \t]*(?:;|(?=\n))")
NAMES = re.compile(r"\b(?:const|let|var|function|class)\s+(?:([A-Za-z_$][\w$]*)|[{\[]([^}\]=]*)[}\]])")


def in_the_new_page(code):
    """After "const page = await reopen();" every bare name means the new page: whoever closes a page and opens it again has only that one.

    MEASURED: 16 of 20 tests filled in the new page and then called sync() of the old one. Writer, checker and judge all missed it, and the
    coder looked for the mistake in right code until the step failed. The lines keep their numbers."""
    found = list(REOPEN.finditer(code)) if '"use strict"' not in code and "'use strict'" not in code else []
    if not found:
        return code
    ends, problem = brackets(code)
    if problem:
        return code
    for m in reversed(found):
        around = max((a for a, b in ends.items() if code[a] == "{" and a < m.start() < b), default=None)
        if around is None:
            continue
        top = min((a for a, b in ends.items() if a < m.start() < b), default=0)
        own = sorted({n for d in NAMES.finditer(code, top, m.end()) for n in (d[1] or "").split() + re.findall(r"[\w$]+", d[2] or "")})
        end = ends[around]
        code = f"{code[:m.end()]} with (__harness.inside({json.dumps(own)})) {{{code[m.end():end]}}}{code[end:]}"
        ends = brackets(code)[0]
    return code


# ---------------------------------------------------------------- the page's own little web server
# Ports above 1023 that Chromium never opens
REFUSED = {1719, 1720, 1723, 2049, 3659, 4045, 4190, 5060, 5061, 6000, 6566, *range(6665, 6670), 6679, 6697, 10080}


class _Site(http.server.ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        """The browser is closed as soon as a check is done, often in the middle of a request."""

    daemon_threads = True

    def __init__(self, workspace: Workspace, tests: dict | None = None):
        for _ in range(20):                                      # FOUND: Windows gave port 4045, and Edge said "can't reach this page"
            super().__init__((config.HOST, 0), _SiteHandler)
            if self.server_address[1] not in REFUSED:
                break
            self.server_close()
        self.workspace, self.tests = workspace, tests or {}
        self.missing = []
        threading.Thread(target=self.serve_forever, args=(0.05,), daemon=True).start()

    @property
    def origin(self):
        return f"http://{config.HOST}:{self.server_address[1]}"


class _SiteHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        if self.headers.get("Host") != self.server.origin.removeprefix("http://"):
            return self._send(403, "text/plain", b"wrong host")
        path = unquote(urlsplit(self.path).path).lstrip("/")
        if path == "__harness__/framework.js":
            return self._send(200, "text/javascript", (TOOLS / "framework.js").read_bytes())
        if path.startswith("__harness__/tests/"):
            code = self.server.tests.get(path.rsplit("/", 1)[1])
            return self._send(200 if code else 404, "text/javascript", in_the_new_page(clearer(code or "")).encode())
        if path.startswith("__harness__/run/"):
            return self._runner(path.rsplit("/", 1)[1])
        if path == "favicon.ico":
            return self._send(204, "image/x-icon", b"")
        try:
            file = self.server.workspace.resolve(path or "index.html")
            if file.is_dir():
                file = file / "index.html"
            if not file.is_file():
                raise CommandError("missing")
            kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
            if file.suffix in (".js", ".mjs"):
                kind = "text/javascript"
            self._send(200, kind + ("; charset=utf-8" if kind.startswith("text/") else ""), file.read_bytes())
        except (Refused, CommandError, OSError):
            self.server.missing.append(path)
            self._send(404, "text/plain", b"not found")

    def _runner(self, name):
        """The project's page (or a blank one) with the test framework and one test file added."""
        code = self.server.tests.get(name, "")
        page = re.search(r"^\s*//\s*page:\s*(\S+)", code, re.M)
        loads = [f for line in re.findall(r"^\s*//\s*load:\s*(.+)$", code, re.M) for f in re.split(r"[,\s]+", line.strip()) if f]
        framework = '<script src="/__harness__/framework.js"></script>'
        space, modules = self.server.workspace, []
        for file in list(loads):                                 # a module cannot be loaded as a plain script
            if survey.is_module(space, file):
                loads.remove(file)
                modules += survey.modules_from(space, file)
        if not page:
            loads = library.needed_by(space, [f.lstrip("/") for f in loads]) + loads      # MEASURED: "Play is not defined" in all 9 tests of a game, which no coder can fix
        extra = "".join(f'<script src="/{f.lstrip("/")}"></script>' for f in loads)
        extra += f'<script src="/__harness__/tests/{name}"></script>'
        html = "<!doctype html><html><head><meta charset='utf-8'></head><body></body></html>"
        if page:
            try:
                html = self.server.workspace.read_text(page[1])
            except (Refused, CommandError):
                html = ("<!doctype html><html><head></head><body><script>"
                        f"addEventListener('load', () => __harness.loadErrors.push('there is no page {page[1]}'));"
                        "</script></body></html>")
            folder = page[1].replace("\\", "/").rpartition("/")[0]
            framework = f'<base href="/{folder + "/" if folder else ""}">' + framework + f"<script>__harness.page = {json.dumps('/' + page[1].lstrip('/'))};</script>"
            for tag in re.findall(r"<script\b[^>]*>", html, re.I):
                source = re.search(r"""\bsrc\s*=\s*["']([^"':]+)["']""", tag, re.I)
                if source and re.search(r"""\btype\s*=\s*["']module""", tag, re.I):
                    modules += survey.modules_from(space, posixpath.normpath(posixpath.join("" if source[1].startswith("/") else folder, source[1].lstrip("/"))))
        extra += f"<script>addEventListener('load', async () => {{ await __harness.reach({json.dumps(['/' + m for m in dict.fromkeys(modules)])}); setTimeout(() => __harness.run(), 50); }});</script>"
        head = re.search(r"<head[^>]*>", html, re.I)
        html = html[:head.end()] + framework + html[head.end():] if head else framework + html
        end = html.lower().rfind("</body>")
        html = html[:end] + extra + html[end:] if end >= 0 else html + extra
        self._send(200, "text/html; charset=utf-8", html.encode())

    def _send(self, status, kind, body):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Security-Policy", POLICY)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            pass


# ---------------------------------------------------------------- driving Edge
class Froze(Exception):
    pass


class _Browser:
    """Talks to Edge over two private pipes (Chrome DevTools Protocol)."""

    def __init__(self, origin, size=(1100, 760), online=False):
        """online: the port of origin is a door to the internet (harness/surf.py), and not a page of ours."""
        self.profile = config.SANDBOX_DIR / f"page-{secrets.token_hex(6)}"
        self.job = Job(memory_mb=3000, processes=40, below_normal=True)
        self.waiting, self.events, self.counter = {}, [], 0
        self.starved = False
        self.lock, self.closed, self.online, self.own = threading.Condition(), False, online, set()
        theirs_in, ours_out = os.pipe()
        ours_in, theirs_out = os.pipe()
        handles = [msvcrt.get_osfhandle(theirs_in), msvcrt.get_osfhandle(theirs_out)]
        for handle in handles:
            os.set_handle_inheritable(handle, True)
        port = origin.rsplit(":", 1)[1]
        try:
            self.process = Unseen([
                str(config.EDGE), "--headless=new", f"--user-data-dir={self.profile}",
                "--remote-debugging-pipe", f"--remote-debugging-io-pipes={handles[0]},{handles[1]}",
                f"--window-size={size[0]},{size[1]}", "--hide-scrollbars", "--mute-audio",
                *([f"--proxy-server=http://127.0.0.1:{port}", "--proxy-bypass-list=<-loopback>"] if online else ["--proxy-server=http://127.0.0.1:9", f"--proxy-bypass-list=<-loopback>;127.0.0.1:{port}"]),
                "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
                "--webrtc-ip-handling-policy=disable_non_proxied_udp",
                "--force-webrtc-ip-handling-policy=disable_non_proxied_udp", "--disable-quic",
                "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-sync",
                "--disable-background-networking", "--disable-component-update", "--disable-default-apps",
                "--disable-client-side-phishing-detection", "--disable-domain-reliability", "--no-pings",
                "--disable-gpu", "--autoplay-policy=no-user-gesture-required", "--disable-features=msEdgeSidebarV2,Translate,OptimizationHints,MediaRouter",
                "about:blank",
            ], handles, self.job)
        except BaseException:
            os.close(ours_out), os.close(ours_in), self.job.close()
            raise
        finally:
            os.close(theirs_in), os.close(theirs_out)
        self.output, self.input = ours_out, ours_in
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        try:
            self._listen()
        except MemoryError:                                      # MEASURED: 16 GB were free, but Windows had promised all it has. The thread ended, and a sound page counted as frozen
            self.starved = True
        with self.lock:
            self.closed = True
            self.lock.notify_all()

    def _listen(self):
        buffer = b""
        while True:
            try:
                data = os.read(self.input, 1 << 16)
            except OSError:
                data = b""
            if not data:
                break
            buffer += data
            if b"\0" not in data:
                continue
            *messages, buffer = buffer.split(b"\0")
            with self.lock:
                for raw in messages:
                    message = json.loads(raw)
                    if message.get("id") in self.own:
                        self.own.discard(message["id"])
                    elif "id" in message:
                        self.waiting[message["id"]] = message
                    else:
                        self.events.append(message)
                        if message.get("method") == "Page.javascriptDialogOpening":
                            self._answer(message)
                self.lock.notify_all()

    def _answer(self, message):
        """A pop-up box is answered at once, in the thread that hears of it. MEASURED: the click that opens one waits for its end, so a page with one alert() counted as frozen,
        and 20 minutes went into a page that was right. On a page of somebody else nothing is agreed to."""
        box = message.get("params", {})
        agree = not self.online or box.get("type") in ("alert", "beforeunload")
        self.counter += 1
        self.own.add(self.counter)
        try:
            os.write(self.output, json.dumps({"id": self.counter, "method": "Page.handleJavaScriptDialog", "sessionId": message.get("sessionId"),
                                              "params": {"accept": agree, **({"promptText": box.get("defaultPrompt") or "Example"} if box.get("type") == "prompt" and agree else {})}}).encode() + b"\0")
        except OSError:                                          # the browser is being closed
            pass

    def call(self, method, session=None, timeout=20, **params):
        with self.lock:
            self.counter += 1
            number = self.counter
            message = {"id": number, "method": method, "params": params}
            if session:
                message["sessionId"] = session
            os.write(self.output, json.dumps(message).encode() + b"\0")
            if not self.lock.wait_for(lambda: number in self.waiting or self.closed, timeout):
                raise Froze(method)
            if number not in self.waiting and self.starved:
                raise LowMemory("Windows has given away nearly all its memory, so the page could not be tried. Close other apps, then press Resume. If it happens often, let Windows choose the size of its page file.")
            if number not in self.waiting:
                raise BrowserGone(f"The test browser closed unexpectedly (exit code {self.process.poll()}, {self.job.peak_memory() // 1_000_000} MB at most).")
            reply = self.waiting.pop(number)
        if "error" in reply:
            raise CommandError(f"The test browser refused {method}: {reply['error'].get('message')}")
        return reply.get("result", {})

    def take_events(self):
        with self.lock:
            events, self.events = self.events, []
        return events

    def close(self):
        self.job.kill()
        self.job.close()
        for handle in (self.output, self.input):
            try:
                os.close(handle)
            except OSError:
                pass
        away(self.profile)


class _Tab:
    def __init__(self, browser: _Browser, result: PageResult, site: _Site):
        self.browser, self.result, self.site = browser, result, site
        target = browser.call("Target.createTarget", timeout=60, url="about:blank")["targetId"]
        self.session = browser.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        for domain in ("Page", "Runtime", "Log", "Network"):
            self.call(f"{domain}.enable")
        browser.call("Browser.setDownloadBehavior", behavior="deny")
        self.requests = {}

    def call(self, method, timeout=20, **params):
        return self.browser.call(method, self.session, timeout, **params)

    def evaluate(self, code, timeout=10):
        reply = self.call("Runtime.evaluate", timeout, expression=code, returnByValue=True, awaitPromise=True)
        return reply.get("result", {}).get("value")

    def pump(self, seconds=0.0):
        """Collects errors and console lines, and closes pop-up boxes that would block the page."""
        end = time.monotonic() + seconds
        while True:
            for event in self.browser.take_events():
                self._event(event.get("method"), event.get("params", {}))
            if time.monotonic() >= end:
                return
            time.sleep(0.05)

    def _event(self, method, data):
        clean = lambda text: str(text).replace(self.site.origin + "/", "").replace("__harness__/", "")
        errors, console = self.result.errors, self.result.console
        if method == "Runtime.exceptionThrown":
            details = data["exceptionDetails"]
            text = (details.get("exception") or {}).get("description") or details.get("text", "error")
            where = f" ({details['url'].rsplit('/', 1)[-1]} line {details.get('lineNumber', 0) + 1})" if details.get("url") else ""
            self._add(errors, clean(text.split("\n")[0]) + where)
        elif method == "Runtime.consoleAPICalled":
            text = " ".join(str(a.get("value", a.get("description", ""))) for a in data.get("args", []))
            self._add(errors if data.get("type") == "error" else console, clean(text)[:400])
        elif method == "Network.requestWillBeSent":
            self.requests[data["requestId"]] = data["request"]["url"]
        elif method == "Network.loadingFailed" and not data.get("canceled"):
            url = self.requests.get(data["requestId"], "")
            if url and not url.startswith((self.site.origin, "data:", "blob:")):
                self._add(errors, f"Blocked: {url[:150]} is on the internet. The page must work offline, "
                                  "so put everything in the project.")
        elif method == "Network.responseReceived" and data["response"]["status"] == 404:
            self._add(errors, f"Missing file: {clean(data['response']['url'])}")
        elif method == "Log.entryAdded" and "Content Security Policy" in data["entry"].get("text", ""):
            address = re.search(r"'((?:https?|wss?)://[^']+)'", data["entry"]["text"])
            self._add(errors, f"Blocked: {address[1][:150] if address else 'an outside address'} is on the internet. "
                              "The page must work offline, so put everything in the project.")
        elif method == "Emulation.virtualTimeBudgetExpired":
            self.expired = True
        elif method == "Page.javascriptDialogOpening":
            self._add(console, f"Pop-up box: {data.get('message', '')[:200]}")      # _Browser._answer has closed it already

    @staticmethod
    def _add(rows, text):
        if text and text not in rows and len(rows) < 60:
            rows.append(text)

    def open(self, address, timeout=15):
        self.call("Page.navigate", timeout, url=address)
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            self.pump(0.05)
            if self.evaluate("document.readyState") == "complete":
                return
        self.result.errors.append("The page did not finish loading.")

    def press(self, name):
        key, code, number, text = KEYS.get(name.lower()) or (name, f"Key{name.upper()}", ord(name[0].upper()), name[0])
        common = dict(key=key, code=code, windowsVirtualKeyCode=number)
        self.call("Input.dispatchKeyEvent", type="keyDown", **({"text": text} if text else {}), **common)
        self.pump(0.04)
        self.call("Input.dispatchKeyEvent", type="keyUp", **common)

    def click_start(self, any_button=False):
        """Presses a visible Start or Play button, or else the first button if that is wanted. Returns its text."""
        spot = self.evaluate("""((any) => { const all = [...document.querySelectorAll('button, [role=button], a.button, input[type=button]')].filter((b) =>
              b.getBoundingClientRect().width && !b.disabled && getComputedStyle(b).visibility !== 'hidden');
            const name = (b) => (b.innerText || b.value || b.id || 'a button').trim();
            const b = all.find((b) => /^(start|play|new game|begin)/i.test(name(b))) || (any ? all[0] : null);
            if (!b) return null;
            b.scrollIntoView({ block: 'center', behavior: 'instant' });
            const r = b.getBoundingClientRect();
            const x = r.x + r.width / 2, y = r.y + r.height / 2, out = x < 0 || y < 0 || x > innerWidth || y > innerHeight;
            if (out) b.click();                                 // no mouse gets there, but the rest of the page is still worth a look
            return [x, y, name(b), out]; })(""" + ("true" if any_button else "false") + ")")
        if spot and not spot[3]:
            for kind in ("mousePressed", "mouseReleased"):
                self.call("Input.dispatchMouseEvent", type=kind, x=spot[0], y=spot[1], button="left", clickCount=1)
        return spot[2][:60] + (" (which is outside the window, where no mouse can reach it)" if spot[3] else "") if spot else ""

    def play_on(self, seconds=60, real=11.0):
        """Lets a game run on with the clock of the browser turned forward, with keys and clicks as in real play. Returns what broke: [sentence]. Many faults only come after a while."""
        found, end, passed = [], time.monotonic() + real, 0.0
        known = list(self.result.errors)
        keys = ("left", "space", "right", "up", "space", "left", "down", "right")
        try:
            for turn in range(seconds):
                if time.monotonic() > end:
                    break
                if turn % 9 == 0:                               # it may be over, or still wait for somebody
                    self.click_start()
                    self.press("enter")
                self.press(keys[turn % len(keys)])
                self.expired = False
                self.call("Emulation.setVirtualTimePolicy", policy="advance", budget=1000)
                stop = time.monotonic() + 2
                while not self.expired and time.monotonic() < stop:
                    self.pump(0.01)
                passed += 1
                new = [e for e in self.result.errors if e not in known]
                if new:
                    found.append(f"After about {passed:g} seconds of playing, the game reports an error: {new[0]}")
                    break
                odd = self.evaluate(r"(/[^\n]{0,30}\b(?:NaN|undefined|Infinity)\b[^\n]{0,20}/.exec(document.body?.innerText || '') || [''])[0]") if turn % 4 == 3 else ""
                if odd:
                    found.append(f"After about {passed:g} seconds of playing, the page shows “{odd.strip()}”.")
                    break
        finally:
            self.call("Emulation.setVirtualTimePolicy", policy="advance", budget=100_000)      # the rest of the visit runs on by itself
        self.result.errors[:] = known
        return found

    def screenshot(self, file, whole=False):
        options = {}
        if whole:                                                # what a click changed may be further down
            self.evaluate("window.scrollTo({ top: 0, behavior: 'instant' })")      # a bar that stays at the top would stand in the middle of the picture
            size = self.call("Page.getLayoutMetrics")["cssContentSize"]
            options = {"captureBeyondViewport": True, "clip": {"x": 0, "y": 0, "width": size["width"], "height": min(size["height"], 1600), "scale": 1}}
        data = self.call("Page.captureScreenshot", 25, format="png", **options)["data"]
        Path(file).parent.mkdir(parents=True, exist_ok=True)
        Path(file).write_bytes(base64.b64decode(data))
        self.result.screenshots.append(str(file))


DESCRIBE = """(() => { const c = document.querySelector('canvas'); const out = {};
  for (const t of ['button', 'img', 'canvas', 'input']) { const n = document.querySelectorAll(t).length; if (n) out[t + 's'] = n; }
  if (c) { const seen = c.getBoundingClientRect(); out['canvas size on the page'] = Math.round(seen.width) + 'x' + Math.round(seen.height);
    try { const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, s = new Set();
      for (let i = 0; i < d.length; i += 4 * 37) s.add(d[i] + ',' + d[i+1] + ',' + d[i+2] + ',' + d[i+3]);
      out['colours drawn on it'] = s.size; } catch {} }
  return out; })()"""


BOXES = """(() => [...document.body.querySelectorAll('*')].filter((e) => (e.id || e.className || /^(H[1-6]|BUTTON|IMG|CANVAS|FOOTER|HEADER|NAV)$/.test(e.tagName)) && !/^(SCRIPT|STYLE)$/.test(e.tagName)).slice(0, 40).map((e) => {
  const r = e.getBoundingClientRect(), s = getComputedStyle(e), t = (e.innerText || '').replace(/\\s+/g, ' ').trim();
  const shown = r.width && r.height && s.visibility !== 'hidden' && s.opacity !== '0' && s.display !== 'none';
  const name = e.tagName.toLowerCase() + (e.id ? '#' + e.id : typeof e.className === 'string' && e.className ? '.' + e.className.trim().split(/\\s+/)[0] : '');
  return `${name}: ${shown ? `x ${Math.round(r.x)}, y ${Math.round(r.y + scrollY)}, ${Math.round(r.width)} x ${Math.round(r.height)}, text ${s.color}, background ${s.backgroundColor}${s.borderRadius !== '0px' ? ', corners ' + s.borderRadius : ''}` : 'not visible'}${t ? `, says "${t.slice(0, 90)}"` : ''}`; }).join('\\n'))()"""


# MEASURED: the model read "1 1" and "@about The rules of the game" on a page, and found it fine
UNCLEAR = r"""(() => { const out = [], words = /\p{L}{2,}/u, text = document.body.innerText || '';
  const odd = text.match(/\[object \w+\]|\bundefined\b|\bNaN\b|\{\{\s*[\w.]+\s*\}\}|@(?:about|note)\b[^\n]{0,60}/);
  if (odd) out.push(`The page shows the text "${odd[0].trim()}", which is a leftover of the code and not meant for visitors.`);
  const drawn = (e) => ['::before', '::after'].some((w) => words.test((getComputedStyle(e, w).content || '').replace(/^(none|normal)$/, '')));
  const says = (n) => n && (n.nodeType === 3 ? words.test(n.data) : n.nodeType === 1 && !/^(BUTTON|SCRIPT|STYLE|CANVAS|A)$/.test(n.tagName) && (words.test(n.innerText || '') || drawn(n)));
  const beside = (e, way) => { let n = e[way]; while (n && ((n.nodeType === 3 && !n.data.trim()) || n.nodeType === 8)) n = n[way]; return n; };
  const named = (e) => drawn(e) || says(beside(e, 'previousSibling')) || says(beside(e, 'nextSibling')) || (e.parentElement !== document.body && e.parentElement.innerText.trim() === e.innerText.trim() && named(e.parentElement));
  const bare = [...document.body.querySelectorAll('[id],[class]')].filter((e) => !e.children.length && e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden'
    && /score|best|record|lives|level|timer|time|points|coins|count/i.test(e.id + ' ' + e.getAttribute('class')) && /^[-\d.,:%]+$/.test((e.innerText || '').trim()) && !named(e));
  if (bare.length > 1 && bare.length < 7) out.push(`These numbers have no word beside them, so a visitor cannot know what they mean: ${bare.map((e) => (e.id ? '#' + e.id : '.' + e.className) + ' says "' + e.innerText.trim() + '"').join(', ')}. `
    + 'Put the word in CSS, for example #best::before { content: "Best: "; }, so that the elements still hold only the number.');
  const aside = (e) => { for (let n = e; n && n !== document.body; n = n.parentElement) { const c = getComputedStyle(n);      // moved away or cut off on purpose, such as a menu that slides in
    if (/fixed|absolute/.test(c.position) || c.transform !== 'none' || c.translate !== 'none' || c.overflowY !== 'visible' || c.visibility === 'hidden' || c.opacity === '0') return true; } return false; };
  const lost = [...document.body.querySelectorAll('button,input,select,textarea,a[href],h1,h2,h3,p,div,span')].filter((e) => { const r = e.getBoundingClientRect();
    return r.width && r.height && (r.top + scrollY < -4 || r.left + scrollX < -4) && (/^(BUTTON|INPUT|SELECT|TEXTAREA)$/.test(e.tagName) || (!e.children.length && words.test(e.innerText || ''))) && !aside(e); });
  if (lost.length) out.unshift(`In a window of ${innerWidth} by ${innerHeight}, these stick out of the top or left edge of the page, where nobody can scroll to: ${lost.slice(0, 5).map((e) => e.id ? '#' + e.id : '"' + (e.innerText || e.tagName).trim().slice(0, 40) + '"').join(', ')}. `
    + 'This happens when content that is bigger than the window is centred in a box of a fixed height. Use min-height: 100vh in place of height: 100vh, and make big things such as a canvas fit with max-height, for example max-height: 80vh.');
  return out; })()"""


# What makes a page wider than a phone. Only a page that people read, never a game on a canvas
# FOUND: a chart lay over the button under it, so a click in its middle did nothing. The look saw it, named the wrong neighbour, and was not believed.
# Something that stays in front on purpose (a dialog, a fixed bar) does not count, nor does a place that is cut off or scrolled away.
COVERED = r"""(() => { const out = [], name = (e) => { for (let n = e; n && n !== document.body; n = n.parentElement) { const c = (n.getAttribute('class') || '').trim().split(/\s+/)[0]; if (n.id) return '#' + n.id; if (c) return n.tagName.toLowerCase() + '.' + c; } return e.tagName.toLowerCase(); };
  const ahead = (e) => { for (let n = e; n && n !== document.body; n = n.parentElement) if (n.tagName === 'DIALOG' || /fixed|sticky/.test(getComputedStyle(n).position)) return true; return false; };
  const seen = (e, x, y) => { for (let n = e.parentElement; n && n !== document.documentElement; n = n.parentElement) if (n !== document.body && getComputedStyle(n).overflow !== 'visible') { const r = n.getBoundingClientRect(); if (x < r.left || x > r.right || y < r.top || y > r.bottom) return false; } return x > 0 && y > 0 && x < innerWidth && y < innerHeight; };
  const sx = scrollX, sy = scrollY;
  for (const e of [...document.querySelectorAll('button, a[href], input, select, textarea')].slice(0, 80)) {
    if (out.length > 2) break; if (e.type === 'hidden' || !e.checkVisibility({ opacityProperty: true, visibilityProperty: true }) || getComputedStyle(e).pointerEvents === 'none') continue;
    e.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' }); const r = e.getClientRects()[0]; if (!r || r.width < 8 || r.height < 8) continue;
    const over = new Map(), free = new Set(), hit = new Set(); let all = 0, bad = 0, middle = false;
    for (const fy of [0.25, 0.5, 0.75]) for (const fx of [0.05, 0.14, 0.23, 0.32, 0.41, 0.5, 0.59, 0.68, 0.77, 0.86, 0.95]) { const x = r.left + r.width * fx, y = r.top + r.height * fy; if (!seen(e, x, y)) continue; all++; free.add(fx); const top = document.elementFromPoint(x, y); if (!top || top === e || e.contains(top) || top.contains(e) || [...(e.labels || [])].some((l) => l.contains(top)) || ahead(top)) continue; bad++; hit.add(fx); middle ||= fx === 0.5 && fy === 0.5; over.set(name(top), (over.get(name(top)) || 0) + 1); }
    // from the side: one end is covered from top to bottom, and the other is free. What lies over the middle only came from above or below
    const ends = [Math.min(...free), Math.max(...free)].filter((x) => hit.has(x)).length, side = ends === 1 && bad >= hit.size * 2.5;
    if (all && (middle || bad / all >= 0.3)) { const who = [...over].sort((a, b) => b[1] - a[1])[0][0], what = e.tagName === 'BUTTON' || e.tagName === 'A' ? `“${(e.innerText || e.getAttribute('aria-label') || name(e)).trim().slice(0, 40)}”` : name(e); out.push(`${who} lies over ${what} and takes its clicks (${Math.round(100 * bad / all)}% of it is covered${side ? ', from the side' : ''})`); }
  }
  scrollTo({ left: sx, top: sy, behavior: 'instant' }); return out; })()"""
# FOUND: "Delete column" ended 64 pixels outside its column and covered the next title. The look said so, and the check, which had only the left edges, threw it out
STICKS_OUT = r"""(() => { const out = [], name = (e) => e.id ? '#' + e.id : typeof e.className === 'string' && e.className.trim() ? '.' + e.className.trim().split(/\s+/)[0] : e.tagName.toLowerCase();
  const clear = (c) => c === 'transparent' || /, 0\)$/.test(c);
  for (const e of [...document.querySelectorAll('button, a[href], input, select, textarea')].slice(0, 120)) {
    if (out.length > 2) break; if (e.type === 'hidden' || !e.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue; const r = e.getBoundingClientRect(); if (r.width < 8 || r.height < 8) continue;
    for (let n = e, box = e.parentElement; box && box !== document.body; n = box, box = box.parentElement) {
      const own = getComputedStyle(n), s = getComputedStyle(box); if (/absolute|fixed|sticky/.test(own.position) || own.transform !== 'none' || own.float !== 'none' || /auto|scroll/.test(s.overflowX) || box.localName === 'label') break;
      const edged = s.borderRightWidth !== '0px' && s.borderRightStyle !== 'none' && !clear(s.borderRightColor) || !clear(s.backgroundColor) || s.boxShadow !== 'none'; if (!edged) continue;
      const b = box.getBoundingClientRect(), by = Math.round(Math.max(r.right - b.right, b.left - r.left)); if (by >= 16) out.push(`“${(e.innerText || e.getAttribute('aria-label') || e.placeholder || name(e)).trim().slice(0, 40)}” sticks out of its box (${name(box)}) by ${by} pixels`); break;
    } }
  return out; })()"""
# FOUND on the same board: the column had no visible edge, so nothing stuck out of anything, and the button lay on the title of the next column all the same
OVER_WORDS = r"""(() => { const out = [], words = (e) => (e.innerText || e.getAttribute('aria-label') || e.placeholder || (e.id ? '#' + e.id : e.localName)).trim().slice(0, 40);
  const lifted = (e) => { for (let n = e; n && n !== document.body; n = n.parentElement) { const s = getComputedStyle(n); if (/absolute|fixed|sticky/.test(s.position) || s.transform !== 'none' || n.localName === 'dialog') return true; } return false; };
  const sx = scrollX, sy = scrollY, texts = [], walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (texts.length < 400 && walk.nextNode()) { const t = walk.currentNode, p = t.parentElement; if (t.data.trim() && !p.closest('script, style, noscript, svg, label') && p.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && !lifted(p)) texts.push(t); }
  for (const e of [...document.querySelectorAll('button, a[href], input, select, textarea')].slice(0, 80)) {
    if (out.length > 1) break; if (e.type === 'hidden' || !e.checkVisibility({ opacityProperty: true, visibilityProperty: true }) || lifted(e)) continue;
    e.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' }); const r = e.getBoundingClientRect();
    for (const t of texts) { if (e.contains(t) || t.parentElement.contains(e)) continue; const range = document.createRange(); range.selectNodeContents(t);
      const on = [...range.getClientRects()].find((b) => { const x = Math.min(r.right, b.right) - Math.max(r.left, b.left), y = Math.min(r.bottom, b.bottom) - Math.max(r.top, b.top); if (x < 6 || y < 6) return false;
        const hit = document.elementFromPoint(Math.max(r.left, b.left) + x / 2, Math.max(r.top, b.top) + y / 2); return hit && (e.contains(hit) || hit === t.parentElement); });
      if (on) { out.push(`“${words(e)}” and the words “${t.data.trim().slice(0, 40)}” lie on top of each other`); break; } } }
  scrollTo({ left: sx, top: sy, behavior: 'instant' }); return out; })()"""


def without_value(space, page):
    """Names such as --panel that the styles of this page use and nobody defines. FOUND: a board took its colours from names that were in no file, so its columns had neither background nor edge."""
    used, known, own = {}, set(), space.resolve(page)
    code = own.read_text("utf-8", errors="replace")
    for file in space.walk():
        if file.suffix.lower() not in (".css", ".html", ".htm", ".js") or file.stat().st_size > 1_000_000 or space.name(file).startswith("tests/"):
            continue
        text = re.sub(r"/\*.*?\*/", "", file.read_text("utf-8", errors="replace"), flags=re.S)
        known |= set(re.findall(r"(--[\w-]+)[\"'`]?\s*[:,\]]", text)) | set(re.findall(r"@property\s+(--[\w-]+)", text))
        for name in re.findall(r"var\(\s*(--[\w-]+)\s*\)", text) if file == own or file.suffix.lower() == ".css" and file.name in code else []:      # one with a second value after a comma is fine without
            used.setdefault(name, space.name(file))
    return [f"{name} (used in {file})" for name, file in used.items() if name not in known][:6]


# FOUND twice in real jobs: every touchend on a card counted as a drop and drew the board anew, so a tap on one card's bin deleted the next card. Tests and reviews never asked.
# A finger comes down on each kind of button and is lifted again. No click is sent: the only question is whether the button is still there when the click would come
TAPPED = r"""(() => { const out = [], done = new Set(), words = (e) => (e.innerText || e.getAttribute('aria-label') || e.title || (e.id ? '#' + e.id : e.className ? '.' + String(e.className).trim().split(/\s+/)[0] : e.localName)).trim().slice(0, 40);
  for (let n = 0; n < 15 && out.length < 2; n++) {
    const e = [...document.querySelectorAll('button, a[href], input[type=checkbox], input[type=button], [role=button]')].find((b) => !b.disabled && !done.has(words(b) + b.className) && b.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && b.getBoundingClientRect().width > 7); if (!e) break;
    const said = words(e); done.add(said + e.className); e.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' });
    const r = e.getBoundingClientRect(), x = r.x + r.width / 2, y = r.y + r.height / 2, hit = document.elementFromPoint(x, y), at = hit && e.contains(hit) ? hit : e; let click = true;
    for (const [touch, pointer] of [['touchstart', 'pointerdown'], ['touchend', 'pointerup']]) { const last = touch === 'touchend', all = { bubbles: true, cancelable: true, composed: true, view: window };
      at.dispatchEvent(new PointerEvent(pointer, { ...all, clientX: x, clientY: y, pointerId: 2, pointerType: 'touch', isPrimary: true, buttons: last ? 0 : 1 }));
      const one = new Touch({ identifier: 1, target: at, clientX: x, clientY: y, pageX: x + scrollX, pageY: y + scrollY, screenX: x, screenY: y }), list = last ? [] : [one];
      if (!at.dispatchEvent(new TouchEvent(touch, { ...all, touches: list, targetTouches: list, changedTouches: [one] }))) click = false; }
    if (click && !e.isConnected) out.push(`“${said}”`); }
  return out; })()"""
MEND_TAPPED = ("The code that ends a touch redraws the page before the browser sends the click, so the click hits whatever stands there then, such as the button of the next item. "
               "Count a touch as dragging only after the finger has moved about 10 pixels. When it ends without that, change nothing, and do not redraw.")
# FOUND: the words of a card could always be edited, so a mouse on them selected text, and only an edge of 12 pixels moved the card. The test with dragTo passed, as it does not ask the browser
WORDS_TO_DRAG = r"""(() => { const done = new Set(), out = [];
  for (const e of document.querySelectorAll('[draggable="true"]')) { const kind = e.localName + '.' + e.className; if (out.length > 2) break; if (done.has(kind) || !e.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
    const walk = document.createTreeWalker(e, NodeFilter.SHOW_TEXT);
    while (walk.nextNode()) { const t = walk.currentNode; if (!t.data.trim() || t.parentElement.closest('button, a, input, select, textarea, label') && e.contains(t.parentElement.closest('button, a, input, select, textarea, label'))) continue;
      e.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' }); const range = document.createRange(); range.selectNodeContents(t); const r = range.getClientRects()[0]; if (!r || r.width < 8) continue;
      const x = r.x + r.width / 2, y = r.y + r.height / 2, hit = document.elementFromPoint(x, y); if (!hit || !e.contains(hit)) continue; done.add(kind); out.push(t.data.trim().slice(0, 40)); break; } }
  return out; })()"""
WATCH_DRAG = r"""((words) => { const e = [...document.querySelectorAll('[draggable="true"]')].find((d) => d.innerText.includes(words)); if (!e) return null;
  const walk = document.createTreeWalker(e, NodeFilter.SHOW_TEXT); let t; while ((t = walk.nextNode()) && !t.data.trim().startsWith(words)); if (!t) return null;
  e.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' }); const range = document.createRange(); range.selectNodeContents(t); const r = range.getClientRects()[0]; if (!r) return null;
  if (!window.__drag) { window.__drag = { seen: false }; addEventListener('dragstart', (v) => { __drag.seen = true; v.preventDefault(); v.stopImmediatePropagation(); }, true); addEventListener('click', (v) => { if (__drag.on) { v.preventDefault(); v.stopImmediatePropagation(); } }, true); }
  getSelection().removeAllRanges(); __drag.seen = false; __drag.on = true; return [r.x + r.width / 2, r.y + r.height / 2]; })"""


def not_dragged(tab):
    """The words by which a real mouse cannot take a thing that is meant to be dragged."""
    out = []
    for words in tab.evaluate(WORDS_TO_DRAG) or []:
        spot = tab.evaluate(f"{WATCH_DRAG}({json.dumps(words)})")
        if not spot:
            continue
        mouse = lambda kind, by, held: tab.call("Input.dispatchMouseEvent", type=kind, x=spot[0] + by, y=spot[1] + by / 2, button="left", buttons=held, clickCount=1)
        mouse("mousePressed", 0, 1)
        for by in (3, 8, 16, 26):
            mouse("mouseMoved", by, 1)
        tab.pump(0.1)
        mouse("mouseReleased", 26, 0)
        if tab.evaluate("(() => { const seen = __drag.seen; __drag.on = false; getSelection().removeAllRanges(); document.activeElement?.blur(); return seen; })()") is False:
            out.append(words)
    return out


MEND_DRAG = "People take a thing by its words. Text that can be edited all the time swallows the mouse: make it editable only after a double click or with a button (set contentEditable then, and take it away on blur), and let user-select be none until then."
MEND_STICKS_OUT = "Let the row wrap (flex-wrap: wrap), or make the things in it smaller."
# FOUND: a pie with a single part was an arc that ended where it began, so the first thing that every user of the page saw was an empty place
BLANK = r"""(() => [...document.querySelectorAll('svg')].filter((s) => { const r = s.getBoundingClientRect(); if (r.width < 60 || r.height < 60 || !s.checkVisibility({ opacityProperty: true, visibilityProperty: true })) return false;
  const drawn = [...s.querySelectorAll('path, circle, rect, line, polyline, polygon, ellipse, image, use, text')].filter((e) => !e.closest('defs, clipPath, mask, symbol')); if (!drawn.length) return false;
  return drawn.every((e) => { const b = e.getBBox(); return b.width < 1 && b.height < 1; }); }).slice(0, 2).map((s) => { for (let n = s; n && n !== document.body; n = n.parentElement) if (n.id) return '#' + n.id; return 'an svg'; }))()"""
# FOUND: a button kept the white letters of the stylesheet and lost its background, so the sign on it was white on white
UNSEEN = r"""(() => { const out = [], parts = (c) => { const m = /^rgba?\(([\d.]+), ([\d.]+), ([\d.]+)(?:, ([\d.]+))?\)$/.exec(c); return m && [m[1], m[2], m[3], m[4] ?? 1].map(Number); };
  const light = ([r, g, b]) => { const f = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const under = (e) => { for (let n = e; n; n = n.parentElement) { const s = getComputedStyle(n), c = parts(s.backgroundColor); if (s.backgroundImage !== 'none' || s.opacity !== '1' || s.filter !== 'none' || s.mixBlendMode !== 'normal' || n !== e && /absolute|fixed/.test(s.position) && !c?.[3]) return null; if (c?.[3] === 1) return c; if (!c || c[3] > 0) return null; } return [255, 255, 255]; };
  for (const e of [...document.body.querySelectorAll('button, a, h1, h2, h3, p, label, li, td, th, span, div, strong')].slice(0, 1500)) {
    if (out.length > 2) break; const words = [...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.data.trim()).join(''); if (!words || /^[\p{Extended_Pictographic}\uFE0F\s]+$/u.test(words)) continue; const r = e.getBoundingClientRect();
    if (r.width < 4 || r.height < 4 || !e.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue; const s = getComputedStyle(e), c = parts(s.color), b = under(e); if (!c || c[3] < 1 || !b || s.textShadow !== 'none' || /text/.test(s.webkitBackgroundClip) || parseFloat(s.webkitTextStrokeWidth)) continue;
    const [x, y] = [light(c), light(b)].sort((p, q) => q - p); if ((x + 0.05) / (y + 0.05) < 1.35) out.push(`“${words.slice(0, 30)}” ${e.id ? `(#${e.id})` : typeof e.className === 'string' && e.className ? `(.${e.className.trim().split(/\s+/)[0]})` : `(${e.tagName.toLowerCase()})`} cannot be read: its letters have almost the same colour as what is behind them (${s.color} on rgb(${b.slice(0, 3).join(', ')})). Give it a color of its own.`); }
  return out; })()"""
# The button that makes something new: an empty board or list shows nothing until it was pressed. Each one is pressed once, and at the end the first of them a second time: two things side by side show more than one
ADD_MORE = r"""((had) => { const says = (b) => (b.innerText || b.value || b.getAttribute('aria-label') || b.title || '').replace(/\s+/g, ' ').trim();
  const b = [...document.querySelectorAll('button, [role=button], input[type=button], input[type=submit]')].find((b) => b.getBoundingClientRect().width && !b.disabled && getComputedStyle(b).visibility !== 'hidden' && /^(\+|add|new|create)(?![a-z])/i.test(says(b)) && !had.includes(says(b).slice(0, 60)));
  if (!b) return ''; b.scrollIntoView({ block: 'center', behavior: 'instant' }); setTimeout(() => b.click(), 20); return says(b).slice(0, 60); })"""
MEND_COVERED = "Give what lies on top its own room: no fixed height that its content is bigger than, and no position: absolute or negative margin there."
MEND_BESIDE = "They stand side by side and are too wide for the room they have: let the row wrap (flex-wrap: wrap), or let what is in it shrink (min-width: 0, no fixed width)."
ON_A_PHONE = r"""(() => { const wide = innerWidth + 4; if (document.documentElement.scrollWidth <= wide || getComputedStyle(document.documentElement).overflowX === 'hidden') return '';
  const inside = (e) => { for (let n = e.parentElement; n && n !== document.body; n = n.parentElement) if (getComputedStyle(n).overflowX !== 'visible') return true; return false; };
  const over = [...document.body.querySelectorAll('*')].filter((e) => { const r = e.getBoundingClientRect(); return r.width && r.right + scrollX > wide && !inside(e); });
  const last = over.filter((e) => !over.some((o) => o !== e && e.contains(o)));
  return last.slice(0, 4).map((e) => e.id ? '#' + e.id : e.tagName.toLowerCase() + (typeof e.className === 'string' && e.className.trim() ? '.' + e.className.trim().split(/\s+/)[0] : '')).filter((n, i, a) => a.indexOf(n) === i).join(', '); })()"""


SCARCE_MB = 1500                                                 # Windows can promise less than this: a page that stands still is then no proof against the page


class BrowserGone(CommandError):
    """It ended, or never loaded our own files, while nothing says that the page is to blame."""


def _twice(work):
    """FOUND by a real job: Windows was short of memory, the test browser closed three times, and the model was told to look for an endless loop in code that was right.
    So there is a second try with a new browser before anybody hears of it."""
    @functools.wraps(work)
    def tried(*args, **more):
        try:
            return work(*args, **more)
        except BrowserGone:
            time.sleep(1)
        try:
            return work(*args, **more)
        except BrowserGone as error:
            if monitor.promise_mb() < SCARCE_MB or monitor.free_mb() < config.MIN_FREE_MB:
                raise LowMemory("The test browser was closed twice, because Windows has nearly no memory left. Close other apps, then press Resume.") from error
            raise
    return tried


@_twice
def open_page(workspace: Workspace, path="index.html", keys=(), wait=1.0, screenshots=None, explore=False, play=False, phone=False):
    """Loads a page, optionally presses keys, and takes a screenshot before and after."""
    file = workspace.resolve(path)
    if not file.is_file():
        raise CommandError(f"There is no page {path}. Create it first.")
    result, site = PageResult(), _Site(workspace)
    browser = None
    try:
        browser = _Browser(site.origin)
        tab = _Tab(browser, result, site)
        tab.open(f"{site.origin}/{workspace.name(file)}")
        tab.pump(min(max(wait, 0.2), 10))
        result.title = tab.evaluate("document.title") or ""
        game = bool(tab.evaluate("!!document.querySelector('canvas')"))
        if screenshots:
            tab.screenshot(Path(screenshots) / "page-1.png", whole=not game)
        if keys:
            early = list(result.errors)
            if explore and game:                                 # people touch the keys before they press Start
                for name in ("right", "up"):
                    tab.press(name)
                tab.pump(0.1)
                result.errors = [e if e in early else f"{e} (after pressing an arrow key before the game was started)" for e in result.errors]
            filled, blank = [], []
            while explore and not game and len(filled) < 3 and (did := tab.evaluate(f"({FILLER.read_text('utf-8')})({len(filled)})")):      # an empty list or chart shows nothing of what was made
                filled.append(did)
                tab.pump(0.4)
                blank += [] if blank else [f"After {'the first entry' if len(filled) == 1 else f'{len(filled)} entries'}, the drawing in {where} shows nothing, although it holds shapes: they have no size. A pie with a single part needs a full circle, because an arc that ends where it starts draws nothing" for where in tab.evaluate(BLANK) or []]
            clicked = "" if filled else tab.click_start(any_button=explore and not game)
            tab.pump(0.3 if game or not explore else 0.8)        # menus often slide open
            had, more, again = [clicked], [], False
            while explore and not game and not filled and len(more) < 9:      # FOUND: a board of cards was looked at while it was still empty
                did = tab.evaluate(f"({FILLER.read_text('utf-8')})({len(more)})") if sum(m.startswith("writing") for m in more) < 4 else ""
                if not did:
                    word = tab.evaluate(f"{ADD_MORE}({json.dumps(had)})")
                    if not word:                                 # FOUND on the desktop: with a single column nobody saw that its buttons lay on the title of the next one
                        first = next((w for w in had if re.match(r"(?:\+|(?:add|new|create)\b)", w or "", re.I)), "")
                        if again or not first:
                            break
                        again = True
                        had.remove(first)
                        continue
                    had.append(word)
                    did = f"clicking “{word}”"
                more.append(did)
                tab.pump(0.4)
            pressed = [] if explore and not game else list(keys)[:40]      # the usual keys mean something in a game, but on a page they would press the button again
            for name in pressed:
                tab.press(name)
                tab.pump(0.15)
            tab.pump(0.4)
            result.did = " and ".join([", then ".join(filled)] * bool(filled) + ([f"clicking “{clicked}”"] if clicked else []) + ([", then ".join(more)] if more else []) + ([f"pressing {', '.join(pressed)}"] if pressed else []))
            if screenshots and result.did:
                tab.screenshot(Path(screenshots) / "page-2.png", whole=not game)
        result.info = tab.evaluate(DESCRIBE) or {}
        result.boxes = (tab.evaluate(BOXES) or "")[:4000]
        result.unclear = [str(line)[:500] for line in tab.evaluate(UNCLEAR) or []][:4] + [c for c in result.console if c.startswith("Bounce: ")][:1]      # the kit itself noticed it
        nowhere = without_value(workspace, path)
        lost = [f"These names are used for colours or sizes, and no file gives them a value, so the browser leaves those rules out: {', '.join(nowhere)}. Use names that exist, or define them in :root."] if nowhere else []
        covered = [] if game else [str(line)[:300] for line in tab.evaluate(COVERED) or []]
        result.unclear = [f"{line}. {MEND_BESIDE if 'from the side' in line else MEND_COVERED}" for line in covered] + ([] if game else [f"{line}. {MEND_STICKS_OUT}" for line in (tab.evaluate(STICKS_OUT) or []) + ([] if covered else tab.evaluate(OVER_WORDS) or [])] + lost) + (blank if keys else []) + [str(line)[:300] for line in tab.evaluate(UNSEEN) or []] + result.unclear
        result.text = " ".join((tab.evaluate("document.body ? document.body.innerText : ''") or "").split())
        tab.pump()
        if explore and not game and not result.errors:
            tab.call("Emulation.setDeviceMetricsOverride", width=390, height=780, deviceScaleFactor=1, mobile=False)
            tab.pump(0.3)
            if phone and screenshots:
                tab.screenshot(Path(screenshots) / "page-phone.png", whole=True)
                result.phone, result.phone_boxes = result.screenshots.pop(), (tab.evaluate(BOXES) or "")[:3000]
            if over := tab.evaluate(ON_A_PHONE):
                result.unclear.append(f"On a phone (390 pixels wide) the page is wider than the screen, so people have to push it sideways. These stick out on the right: {over}. Let them wrap or shrink, for example with flex-wrap: wrap, "
                                      "max-width: 100% or grid-template-columns: repeat(auto-fit, minmax(min(240px, 100%), 1fr)), and put a wide table into a box with overflow-x: auto.")
            if outside := (tab.evaluate(STICKS_OUT) or []) + (tab.evaluate(OVER_WORDS) or []):
                if not any("sticks out of its box" in line or "lie on top of each other" in line for line in result.unclear):
                    result.unclear.append(f"On a phone (390 pixels wide): {'; '.join(outside)[:400]}. {MEND_STICKS_OUT}")
            if small := [] if covered else tab.evaluate(COVERED) or []:
                result.unclear.append(f"On a phone (390 pixels wide): {'; '.join(small)[:500]}. {MEND_BESIDE if 'from the side' in small[0] else MEND_COVERED}")
            if gone := tab.evaluate(TAPPED) or []:               # last, as it may change the page
                result.unclear.append(f"A tap with a finger on {' and on '.join(gone)} does not reach it. {MEND_TAPPED}")
            tab.call("Emulation.clearDeviceMetricsOverride")
            tab.pump(0.2)
            if stuck := not_dragged(tab):
                result.unclear.append(f"With a mouse on its words, {' and '.join(f'“{w}”' for w in stuck)} cannot be dragged, although it is marked as draggable: no drag begins. {MEND_DRAG}")
        if play and not result.errors and tab.evaluate("Boolean(window.Play?.last)"):
            names = [n for n in tab.call("Runtime.globalLexicalScopeNames").get("names", []) if re.fullmatch(r"[A-Za-z_$][\w$]*", n)]
            said = len(result.errors)
            result.played = [str(line)[:600] for line in tab.evaluate(f"({PLAYER.read_text('utf-8')})({json.dumps(names)})", 20) or []]
            del result.errors[said:]                             # what it broke on purpose does not count twice
        elif play and game and not result.errors:
            result.played = tab.play_on()
    except Froze:
        result.froze = True
        result.errors.append("The page froze and stopped answering.")
    finally:
        if browser:
            browser.close()
        site.shutdown()
        site.server_close()
    return result


ALONE = ("\n  This test passes when it runs alone on a fresh page, so something that an earlier test left behind was still there. If the page has a function that begins anew and this test calls it, "
         "that function forgets to set something back, and the code is wrong. If the test only found what earlier tests had added, the code is right, and the test should begin with: await reopen()")


ANEW = re.compile(r"(?i)start|reset|begin|again|\binit|new[ _-]?(?:game|round)|(?<!dis)play|clear")      # a test that says one of these may have found a page that forgets to set something back


def on_a_fresh_page(code, name):
    """The test file with "await reopen();" at the beginning of this test, or "" where that could hide a mistake of the page."""
    found = re.search(rf"^test\(\s*(['\"`]){re.escape(name)}\1\s*,\s*(async\s*)?(\(\s*\)\s*=>\s*\{{|function\s*\(\s*\)\s*\{{)", code, re.M)
    if not found:
        return ""
    after = re.search(r"^test\(", code[found.end():], re.M)
    body = code[found.end():found.end() + after.start() if after else len(code)]
    # FOUND by a real job: "// Clear localStorage to ensure a clean state" kept the cure out. Only what the test does counts
    does = re.sub(r"/\*.*?\*/|(?<!:)//[^\n]*|localStorage\.\w+\([^\n;]*\)", "", body, flags=re.S)
    if ANEW.search(does) or re.match(r"[^;]*\breopen\(", does):
        return ""
    return f"{code[:found.start(3)] if found[2] else code[:found.start(3)] + 'async '}{found[3]} await reopen();{code[found.end():]}"


def _run_alone(browser, site, name, rows, most=3):
    """Says of a failing test whether it passes by itself. FOUND by a real job: cards that one test had added were counted by the next one, and minutes went into code that was right."""
    failing = [n for n, row in enumerate(rows) if n and not row["ok"] and "took longer than" not in row["error"]][:most]
    for n in failing:
        result = PageResult()
        tab = _Tab(browser, result, site)
        tab.open(f"{site.origin}/__harness__/run/{name}?only={n}")
        end = time.monotonic() + 10
        while not tab.evaluate("!!(window.__harness && __harness.done)"):
            tab.pump(0.1)
            if time.monotonic() > end:
                raise Froze(name)
        again = tab.evaluate("__harness.results") or []
        if len(again) == 1 and again[0]["ok"]:
            rows[n]["error"] += ALONE


@_twice
def run_page_tests(workspace: Workspace, tests: dict, timeout=45, alone=False):
    """Runs JavaScript test files ({name: code}), each in a fresh tab. Returns one PageResult. alone: tries a failing test once more by itself."""
    total, site = PageResult(), _Site(workspace, tests)
    browser = None
    try:
        browser = _Browser(site.origin)
        names, second = list(tests), set()                       # second: those that had their second try
        while names:
            name, result = names.pop(0), PageResult()
            there = 1
            try:
                tab = _Tab(browser, result, site)
                tab.open(f"{site.origin}/__harness__/run/{name}")
                end = time.monotonic() + timeout
                while (there := tab.evaluate("window.__harness ? __harness.done ? 2 : 1 : 0")) != 2:
                    tab.pump(0.1)
                    if time.monotonic() > (end if there or name in second else end - timeout * 2 / 3):
                        raise Froze(name)
                rows = [{"file": name, **t} for t in tab.evaluate("__harness.results") or []]
                tab.pump()
                total.tests += rows
                if alone and len(rows) > 1:
                    try:
                        _run_alone(browser, site, name, rows)
                    except Froze:                                # the results of the first run stand
                        browser.close()
                        browser = _Browser(site.origin)
            except Froze:
                browser.close()
                browser = _Browser(site.origin)
                if name not in second and (not there or monitor.promise_mb() < SCARCE_MB):      # our own file was not there, or Windows has no memory left: that is not the page
                    second.add(name)
                    names.insert(0, name)
                    continue
                total.tests.append({"file": name, "name": name, "ok": False, "error": "it never finished. Look for an endless loop."})
                total.froze = True
            total.errors += [e for e in result.errors if e not in total.errors]
    finally:
        if browser:
            browser.close()
        site.shutdown()
        site.server_close()
    return total
