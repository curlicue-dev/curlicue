"""A hidden browser that goes online, for planned tasks. The model reads pages with it, and presses and fills in what is on them if the user allowed that.

A page is written by strangers, so the browser is shut in:
* a new, empty profile each time: no sign-ins, no history, and nothing is kept
* everything goes through a small door of ours (_Gate), which opens only https addresses on the public internet: never this computer or the home network
* no downloads, and it never fills in passwords or payment cards
Our own look at the page happens in a separate world of scripts, where the scripts of the page cannot change it.
"""
import json
import socket
import socketserver
import threading
import time
from urllib.parse import urljoin, urlsplit

import config
from harness.files import CommandError, Refused
from harness.models import Stopped
from harness.pages import Froze, PageResult, _Browser, _Tab
from harness.web_search import _public_address

THINGS = 70                                                      # so many links, buttons and fields are told to the model

LOOK = r"""((most) => { const seen = (e) => { const r = e.getBoundingClientRect(), s = getComputedStyle(e); return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.opacity !== '0'; };
  const tidy = (t) => (t || '').replace(/\s+/g, ' ').trim().slice(0, 90), body = document.body, all = [], told = [], known = new Set();
  if (!body) return { title: document.title, address: location.href, text: '', things: [] };
  const middle = [...document.querySelectorAll('main, [role=main], article')].sort((a, b) => b.innerText.length - a.innerText.length)[0], part = middle && middle.innerText.length > 400 ? middle : body;
  const pick = (root) => { for (const e of root.querySelectorAll('a[href], button, input, select, textarea, [role=button], [role=link]')) {
    if (all.length >= most) return; if (all.includes(e) || e.disabled || e.type === 'hidden' || !seen(e)) continue;
    const label = tidy(e.getAttribute('aria-label') || e.labels?.[0]?.innerText || e.placeholder || (e.tagName === 'SELECT' ? '' : e.innerText) || (['submit', 'button'].includes(e.type) ? e.value : '') || e.name || e.title || e.querySelector('img')?.alt);
    const kind = e.tagName === 'A' ? 'link' : e.tagName === 'SELECT' ? 'choice' : e.tagName === 'TEXTAREA' || (e.tagName === 'INPUT' && !['submit', 'button', 'checkbox', 'radio', 'image'].includes(e.type)) ? 'field' : ['checkbox', 'radio'].includes(e.type) ? e.type : 'button';
    if (!label || (kind === 'link' && known.has(label + e.href))) continue; known.add(label + e.href); all.push(e);
    told.push(`[${all.length}] ${kind}: ${label}` + (kind === 'choice' ? ' (' + [...e.options].slice(0, 12).map((o) => tidy(o.text)).join(', ') + ')' : kind === 'field' && e.value ? ` = ${tidy(e.value)}` : '')); } };
  for (const e of document.querySelectorAll('input, textarea, select')) if (e.closest('form, [role=search]')) pick(e.closest('form, [role=search]'));
  pick(part); pick(body); globalThis.curlicue = all;
  return { title: document.title, address: location.href, text: part.innerText || '', things: told }; })"""

# Where to press, after bringing it into view. Links that open a new window open here
SPOT = r"""((n) => { const e = (globalThis.curlicue || [])[n - 1]; if (!e || !e.isConnected) return null; e.scrollIntoView({ block: 'center', behavior: 'instant' });
  for (const a of [e.closest('a'), e.closest('form')]) if (a?.target) a.removeAttribute('target');
  const r = e.getBoundingClientRect(), x = r.x + r.width / 2, y = r.y + r.height / 2, top = document.elementFromPoint(x, y);
  if (!top || !(e === top || e.contains(top) || top.contains(e))) { e.click(); return [0, 0, true]; } return [x, y, false]; })"""

FIELD = r"""((n, text) => { const e = (globalThis.curlicue || [])[n - 1]; if (!e || !e.isConnected) return 'gone';
  const says = [e.type, e.name, e.id, e.autocomplete, e.placeholder, e.getAttribute('aria-label')].join(' ').toLowerCase();
  if (/password|passwd|\bcc-|card.?num|cvv|cvc|iban|security.?code/.test(says)) return 'secret';
  if (e.tagName === 'SELECT') { const o = [...e.options].find((o) => o.text.trim().toLowerCase() === text.toLowerCase()) || [...e.options].find((o) => o.text.toLowerCase().includes(text.toLowerCase()));
    if (!o) return 'none'; e.value = o.value; for (const k of ['input', 'change']) e.dispatchEvent(new Event(k, { bubbles: true })); return 'done'; }
  if (!('value' in e) && !e.isContentEditable) return 'nofield'; e.scrollIntoView({ block: 'center', behavior: 'instant' }); e.focus(); e.select?.(); return 'type'; })"""


class _Gate(socketserver.ThreadingTCPServer):
    """The only way out of the browser. It looks a name up itself, once, and connects to exactly the address that it checked."""
    daemon_threads, allow_reuse_address = True, False

    def __init__(self):
        super().__init__((config.HOST, 0), _Through)
        self.refused = {}                                        # {host: why}
        threading.Thread(target=self.serve_forever, args=(0.1,), daemon=True).start()

    def handle_error(self, *_):
        pass


class _Through(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(20)
        head = b""
        while b"\r\n\r\n" not in head and len(head) < 65536:
            piece = self.request.recv(4096)
            if not piece:
                return
            head += piece
        method, target = (head.split(b"\r\n", 1)[0].decode("latin-1").split(" ") + ["", ""])[:2]
        if method != "CONNECT":                                  # plain http: come back with https
            parts = urlsplit(target)
            place = f"https://{parts.hostname}{parts.path or '/'}{'?' + parts.query if parts.query else ''}" if parts.hostname else ""
            answer = f"HTTP/1.1 307 Go\r\nLocation: {place}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n" if place and method in ("GET", "HEAD") else "HTTP/1.1 403 No\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
            return self.request.sendall(answer.encode("latin-1", "ignore"))
        host, _, port = target.rpartition(":")
        try:
            if port != "443":
                raise Refused("Only normal https web addresses are allowed.")
            far = socket.create_connection((_public_address(host.strip("[]"), 443), 443), 15)
        except (Refused, CommandError, OSError) as error:
            self.server.refused[host] = str(error)
            return self.request.sendall(b"HTTP/1.1 403 No\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
        with far:
            self.request.sendall(b"HTTP/1.1 200 OK\r\n\r\n")
            for one in (self.request, far):
                one.settimeout(120)
            back = threading.Thread(target=self._pass, args=(far, self.request), daemon=True)
            back.start()
            self._pass(self.request, far)
            back.join(120)

    @staticmethod
    def _pass(one, other):
        try:
            while piece := one.recv(65536):
                other.sendall(piece)
        except OSError:
            pass
        try:
            other.shutdown(socket.SHUT_WR)
        except OSError:
            pass


class Surfer:
    """One browser for one run of a task. Every method answers what the model gets to read."""

    def __init__(self, stop=None):
        self.stop, self.gate, self.browser, self.tab, self.world, self.text = stop or threading.Event(), None, None, None, 0, ""

    def _begin(self):
        if self.tab:
            return
        self.gate = _Gate()
        self.browser = _Browser(f"http://none:{self.gate.server_address[1]}", (1200, 900), online=True)
        site = type("Site", (), {"origin": "https://none.invalid"})
        self.tab = _Tab(self.browser, PageResult(), site)

    def close(self):
        if self.browser:
            self.browser.close()
        if self.gate:
            self.gate.shutdown()
            self.gate.server_close()
        self.browser = self.gate = self.tab = None

    def _wait(self, seconds):
        for _ in range(int(seconds * 10)):
            if self.stop.is_set():
                raise Stopped()
            self.tab.pump(0.1)

    def _ask(self, code):
        """Runs our script beside those of the page."""
        for last in (False, True):
            try:
                if not self.world:
                    frame = self.tab.call("Page.getFrameTree")["frameTree"]["frame"]["id"]
                    self.world = self.tab.call("Page.createIsolatedWorld", frameId=frame, worldName="curlicue")["executionContextId"]
                return self.tab.call("Runtime.evaluate", 15, expression=code, returnByValue=True, contextId=self.world).get("result", {}).get("value")
            except CommandError:                                 # the page went on to another one meanwhile
                self.world = 0
                if last:
                    raise
                self._wait(0.5)

    def _settle(self):
        """Waits until the page is there. Some never finish, because of their adverts."""
        self.world, end = 0, time.monotonic() + 12
        self._wait(0.6)
        while time.monotonic() < end and self._ask("document.readyState") != "complete":
            self._wait(0.3)
        self._wait(1.2)                                          # many fill themselves in after that

    def _do(self, action):
        try:
            self._begin()
            return action()
        except Froze:
            self.close()
            return "The page froze, so the browser was closed. Open another page."

    # ------------------------------------------------------------ what the model can do
    def open(self, address):
        address = str(address).strip()
        parts = urlsplit(address if "://" in address else "https://" + address)
        if parts.scheme not in ("http", "https") or not parts.hostname or parts.username:
            return "Only normal web addresses can be opened."

        def go():
            answer = self.tab.call("Page.navigate", 40, url=parts._replace(scheme="https").geturl())
            if answer.get("errorText") and "ABORTED" not in answer["errorText"]:
                return f"The page could not be opened: {self.gate.refused.get(parts.hostname, answer['errorText'])}"
            self._settle()
            return self.look()
        return self._do(go)

    def look(self, part=1, letters=6000):
        """The page as text, one part at a time, and what can be pressed."""
        if not self.tab:
            return "No page is open."

        def see():
            page = self._ask(f"{LOOK}({THINGS})") or {}
            text = "\n".join(line for line in (" ".join(row.split()) for row in str(page.get("text", "")).splitlines()) if line)
            parts = max(1, -(-len(text) // letters))
            here = min(max(1, int(part)), parts)
            told = f"{page.get('title', '')}\n{page.get('address', '')}\n\n{text[(here - 1) * letters:here * letters]}"
            if parts > 1:
                told += f"\n\n(Part {here} of {parts}. read_more shows another part.)"
            return told + ("\n\nOn the page:\n" + "\n".join(page.get("things", [])) if page.get("things") and here == 1 else "")
        return self._do(see)

    def click(self, number):
        def press():
            spot = self._ask(f"{SPOT}({int(number)})")
            if not spot:
                return "There is no such number on this page. Look at it again."
            if not spot[2]:
                for kind in ("mouseMoved", "mousePressed", "mouseReleased"):
                    self.tab.call("Input.dispatchMouseEvent", type=kind, x=spot[0], y=spot[1], **({} if kind == "mouseMoved" else {"button": "left", "clickCount": 1}))
            self._settle()
            return self.look()
        return self._do(press) if self.tab else "No page is open."

    def follow(self, number):
        """Opens a link, without pressing anything: that is only reading."""
        if not self.tab:
            return "No page is open."
        found = self._do(lambda: self._ask(f"((n) => {{ const a = (globalThis.curlicue || [])[n - 1]?.closest('a[href]'); return a ? a.href : ''; }})({int(number)})"))
        return self.open(urljoin("https://", found)) if str(found).startswith("http") else "That number is not a link."

    def type(self, number, text, enter=False):
        def write():
            state = self._ask(f"{FIELD}({int(number)}, {json.dumps(str(text))})")
            if state == "type":
                self.tab.call("Input.insertText", text=str(text)[:2000])
            elif state != "done":
                return {"secret": "Passwords and payment cards are never filled in. Stop here and tell the user.", "none": "That is not one of the choices.", "nofield": "Nothing can be written there."}.get(state, "There is no such number on this page. Look at it again.")
            if enter:
                self.tab.press("enter")
                self._settle()
                return self.look()
            self._wait(0.4)
            return "Done."
        return self._do(write) if self.tab else "No page is open."
