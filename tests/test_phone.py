"""Chat from the phone: the lock, what a phone may do and see, and the whole way to a page in a hidden browser. A small stand-in plays the server
(cloud/worker.js), which needs programs that a computer with Curlicue does not have."""
import base64
import contextlib
import functools
import hashlib
import http.server
import json
import os
import secrets
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness import easel, extras, lock, maps, pages, push, shrink, wire
from harness.files import CommandError
from harness.pages import PageResult, _Tab
from tests.quick import Quick as _Browser
from harness import phone as phones
from harness.phone import Phone
from harness.room import with_pictures
from tests import test_talk
from tools import cloud


class Meeting(http.server.SimpleHTTPRequestHandler):
    """Passes messages between a PC and phones, like the real server, and keeps them for the tests."""
    protocol_version = "HTTP/1.1"
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript"}

    def do_GET(self):
        if "/live/" not in self.path:
            return super().do_GET()
        room, role = self.path.split("/")[2:4]
        passed = self.headers["Sec-WebSocket-Protocol"].split(", ")[1]
        house = self.server
        with house.lock:
            if house.passes.get(room, passed if role == "pc" else None) != passed:
                self.send_response(403)
                self.send_header("Content-Length", "0")
                return self.end_headers()
            house.passes[room] = passed
        accept = base64.b64encode(hashlib.sha1((self.headers["Sec-WebSocket-Key"] + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
        self.wfile.write(f"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: {accept}\r\nSec-WebSocket-Protocol: curlicue.v1\r\n\r\n".encode())
        me = (room, role, self)
        with house.lock:
            house.here.append(me)
        self.tell(room)
        try:
            while True:
                kind, data = self.take()
                if kind == 8:
                    break
                if kind == 1 and data == b"ping":
                    self.give(1, b"pong")
                if kind == 2:
                    house.seen.append((role, data))
                    self.hand_on(room, role, data)
        except (OSError, IndexError, struct.error):
            pass
        with house.lock:
            house.here.remove(me)
        self.tell(room)
        self.close_connection = True

    def end_headers(self):
        """The rules that the real server sends with a page, so that what they forbid is missed here too."""
        if getattr(self, "path", "").startswith("/live/"):
            return super().end_headers()
        rules, on = {}, False
        for row in (Path(self.directory) / "_headers").read_text("utf-8").splitlines():
            if row and not row.startswith(" "):
                on = self.path.startswith(row.rstrip("*"))
            elif on and row.strip().startswith("! "):
                rules.pop(row.strip()[2:], None)
            elif on and row.strip():
                name, value = row.strip().split(": ", 1)
                rules[name] = value
        for name, value in rules.items():
            self.send_header(name, value)
        super().end_headers()

    def hand_on(self, room, role, data):
        for r, other, who in list(self.server.here):
            if r == room and other != role:
                who.give(2, data)

    def tell(self, room):
        here = [(role, who) for r, role, who in list(self.server.here) if r == room]
        for role, who in here:
            who.give(1, json.dumps({"phones": sum(o == "phone" for o, _ in here)} if role == "pc" else {"pc": any(o == "pc" for o, _ in here)}).encode())

    def give(self, kind, data):
        size = len(data)
        head = bytes([0x80 | kind]) + (bytes([size]) if size < 126 else b"\x7e" + struct.pack(">H", size) if size < 65536 else b"\x7f" + struct.pack(">Q", size))
        with self.server.lock:
            try:
                self.connection.sendall(head + data)
            except OSError:
                pass

    def take(self):
        first, size = self.rfile.read(2)
        size &= 127
        size = struct.unpack(">H", self.rfile.read(2))[0] if size == 126 else struct.unpack(">Q", self.rfile.read(8))[0] if size == 127 else size
        mask, data = self.rfile.read(4), self.rfile.read(size)
        return first & 15, bytes(b ^ mask[i % 4] for i, b in enumerate(data))

    def log_message(self, *a):
        pass


class Talk:
    """A room for chats without a model."""
    def __init__(self):
        self.open, self.working, self.status, self.halted, self.all, self.tell, self.pause = None, False, "", False, {}, lambda m: None, 0.004
        self.known = self.add("Dinner", [("you", "What can I cook?"), ("model", "**Prawns** with rice.")])
        self.here = self.add("Only here", [("you", "a secret")], True)

    def add(self, title, rows, here=False):
        key = secrets.token_hex(8)
        self.all[key] = {"id": key, "title": title, "updated": time.time(), "here": here, "entries": [{"who": who, "text": text} for who, text in rows]}
        return key

    def list(self):
        return [{**{k: t[k] for k in ("id", "title", "updated", "here")}, "pinned": False, "state": ""} for t in self.all.values()]

    def choices(self):
        return [{"key": "good", "name": "Good One", "about": "Good", "thinks": True, "sees": True, "ready": True, "path": "C:/private/place"}, {"key": "gone", "name": "Gone", "about": "", "thinks": False, "sees": False, "ready": False}]

    def view(self, name):
        return {"talk": json.loads(json.dumps(self.all[name])), "working": self.working and self.open is self.all[name], "status": self.status, "queued": []}

    def eye(self):
        return ""

    def send(self, text, model, name="", thinking=False, images=(), files=(), search=False, tools=()):
        self.wanted = (search, list(tools))
        if text == "too much":
            raise CommandError("This chat is full.")
        talk = self.all[name or self.add(text[:30], [])]
        talk["entries"] += [{"who": "you", "text": text, **with_pictures(list(images)), **({"files": list(files)} if files else {})}, {"who": "model", "text": "", **({"read": {"parts": 2, "of": 9}} if files else {})}]
        self.open, self.working, self.halted = talk, True, False
        threading.Thread(target=self.write, args=(talk,), daemon=True).start()
        return {"id": talk["id"]}

    def write(self, talk):
        for n in range(300):
            if self.halted:
                break
            talk["entries"][-1]["text"] += f"word{n} "
            self.tell({"type": "talk", "id": talk["id"], "part": "text", "text": f"word{n} "})
            time.sleep(self.pause)
        self.working = False
        self.tell({"type": "talk", "id": talk["id"], "changed": True})

    def halt(self):
        self.halted = True


class Easel:
    """A room for pictures without a model."""
    def __init__(self, folder):
        self.folder, self.now, self.working, self.status, self.problem, self.tell, self.asked = folder, {}, False, "", "", lambda m: None, []
        self.queue, self.wishes = [], []
        self.add("old", "A red door")

    def add(self, name, prompt):
        (self.folder / f"{name}.png").write_bytes((config.PROJECT_DIR / "docs" / "art" / "toys.png").read_bytes())
        self.asked.append((name, prompt))

    def pictures(self):
        return [{"name": f"{name}.png", "prompt": prompt, "seconds": 3} for name, prompt in reversed(self.asked)] + ([{"name": "film.webm", "prompt": "Waves"}] if (self.folder / "film.webm").exists() else [])

    def data(self, name):
        if name not in [p["name"] for p in self.pictures()]:
            raise CommandError("That picture is gone.")
        return (self.folder / name).read_bytes()

    def unqueue(self, key):
        self.queue = [q for q in self.queue if q["key"] != key]
        self.tell({"type": "easel", "changed": True})

    def make(self, prompt, model, shape, count, wait=False, **more):
        self.wishes.append({"model": model, "shape": shape, **more})
        if self.working:
            self.queue.append({"key": f"k{len(self.wishes)}", "prompt": prompt})
            return self.tell({"type": "easel", "changed": True})
        self.working, self.now = True, {"prompt": prompt, "shape": shape, "step": 0, "steps": 8}
        self.tell({"type": "easel", "changed": True})
        threading.Thread(target=self.draw, args=(prompt,), daemon=True).start()

    def draw(self, prompt):
        for step in range(8):
            time.sleep(0.12)
            self.now["step"] = step + 1
            self.tell({"type": "easel", "part": "meter"})
        self.working = False
        self.add("new", prompt)
        self.tell({"type": "easel", "changed": True})

    def halt(self):
        self.working = False


class Pocket:
    """A phone, made of the same parts as the PC's side."""
    def __init__(self, server, link):
        key = lock.from_letters(link.split("#k=")[1])
        self.wire = wire.Wire(f"{server}/live/{lock.part(key, 'curlicue room').hex()[:32]}/phone", ("curlicue.v1", lock.letters(lock.part(key, "curlicue pass"))))
        self.out, self.into = lock.Lock(lock.part(key, "curlicue from the phone")), lock.Lock(lock.part(key, "curlicue from the pc"))
        self.name, self.boot, self.n, self.last = secrets.token_hex(6), "", 0, b""

    def say(self, what, **more):
        self.n += 1
        self.last = self.out.close(json.dumps({"t": what, "phone": self.name, "boot": self.boot, "n": self.n, **more}).encode())
        self.wire.send(self.last)

    def hear(self, *kinds, seconds=30):
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            try:
                message = self.wire.read(max(0.05, until - time.monotonic()))
            except TimeoutError:
                break
            if isinstance(message, bytes):
                d = json.loads(self.into.open(message))
                self.boot = d["boot"]
                if d["t"] in kinds:
                    return d
        return None


class Base(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        self.box = Path(box.name)
        self.site = cloud.build(self.box / "site")
        self.house = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Meeting, directory=self.site))
        self.house.handle_error = lambda *a: None                # a page that is closed hangs up without a word
        self.house.daemon_threads, self.house.lock, self.house.here, self.house.passes, self.house.seen = True, threading.RLock(), [], {}, []
        threading.Thread(target=self.house.serve_forever, args=(0.05,), daemon=True).start()
        self.addCleanup(self.house.server_close)
        self.addCleanup(self.house.shutdown)
        self.server, self.talk = f"http://127.0.0.1:{self.house.server_port}", Talk()
        self.phone = self.talk_to(self.talk)

    def talk_to(self, talk):
        self.jobs = []
        easel = self.easel = Easel(self.box) if isinstance(talk, Talk) else None
        phone = Phone(talk, server=self.server, file=self.box / "phone.json", easel=easel, work=lambda: self.jobs)
        talk.tell = phone.hear
        if easel:
            easel.tell = phone.hear
        self.addCleanup(phone.close)
        return phone

    def until(self, true, seconds=30):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if true():
                return True
            time.sleep(0.02)
        return False

    def ready(self):
        self.phone.switch(True)
        self.assertTrue(self.until(lambda: self.phone.state == "ready"), self.phone.state)
        if not getattr(self, "doorman", None):
            self.doorman = threading.Thread(target=self._let_in, daemon=True)
            self.doorman.start()
        return Base.last_link(self)

    strict = False                                               # True: nobody at the PC says yes by himself

    def _let_in(self):
        while not self.phone.closing.wait(0.02):
            one = self.phone.asking
            if one and not self.strict and one["line"].pages == 1:
                with contextlib.suppress(CommandError):
                    self.phone.let_in()

    def last_link(self):
        """The code of the moment, when its line is up."""
        self.phone.open_door()
        self.assertTrue(self.until(lambda: (line := self.phone.lines.get(self.phone.saved["key"])) and line.state == "ready"))
        return self.phone.view()["link"]

    def pocket(self, link, device="iPhone"):
        p = Pocket(self.server, link)
        p.say("hello", device=device)
        self.first = p.hear("state", "moved")
        if self.first["t"] == "moved":
            p.wire.close()
            p = self.again(self.first["key"])
            self.first = p.hear("state", "locked")
        self.assertTrue(self.until(lambda: self.phone.phones > 0))
        return p


    def its_line(self):
        """The line of the newest phone. FOUND: the first in the list may still be the one it came in by, which another thread takes away a moment later."""
        return self.phone.lines[self.phone.saved["phones"][-1]["key"]]

    def again(self, key):
        """A phone that is in opens its page."""
        self.assertTrue(self.until(lambda: key in self.phone.lines and self.phone.lines[key].state == "ready"))
        p = Pocket(self.server, f"{self.server}/#k={key}")
        p.key = key
        self.addCleanup(p.wire.close)
        p.say("hello", device="iPhone")
        return p


class TheLock(unittest.TestCase):
    def test_it_is_the_usual_one(self):
        """A published example of AES-256-GCM, so that a browser can open it."""
        with mock.patch("os.urandom", return_value=bytes(12)):
            self.assertEqual(lock.Lock(bytes(32)).close(bytes(16))[12:].hex(), "cea7403d4d606b6e074ec5d3baf39d18d0d1c8a799996bf0265b98b5d48ab919")

    def test_nothing_changed_gets_through(self):
        one = lock.Lock(b"k" * 32)
        said = one.close("Grüße".encode() * 500)
        self.assertEqual(one.open(said).decode(), "Grüße" * 500)
        self.assertNotEqual(said, one.close("Grüße".encode() * 500))
        for at in (0, 15, len(said) - 1):
            wrong = bytearray(said)
            wrong[at] ^= 1
            self.assertRaises(lock.Broken, one.open, bytes(wrong))
        self.assertRaises(lock.Broken, lock.Lock(b"x" * 32).open, said)
        self.assertRaises(lock.Broken, one.open, b"short")


class WhatAPhoneMayDo(Base):
    def test_off_until_switched_on(self):
        self.phone.watch()
        self.assertEqual((self.phone.view()["on"], self.phone.view()["link"], self.house.here), (False, "", []))
        self.assertFalse((self.box / "phone.json").exists())

    def test_it_sees_chats_but_not_those_that_stay_here(self):
        p = self.pocket(self.ready())
        self.assertEqual([t["title"] for t in self.first["talks"]], ["Dinner"])
        self.assertEqual(self.first["models"], [{"key": "good", "name": "Good One", "about": "Good", "thinks": True, "sees": True}])
        p.say("open", id=self.talk.known)
        self.assertEqual([e["text"] for e in p.hear("chat")["entries"]], ["What can I cook?", "**Prawns** with rice."])
        for name in (self.talk.here, "../../x", 5):
            p.say("open", id=name)
            self.assertEqual(p.hear("chat", "problem")["text"], "That chat is not there any more.")
        p.say("send", id=self.talk.here, text="hi", model="good")
        self.assertEqual(p.hear("sent", "problem")["t"], "problem")
        self.assertEqual(len(self.talk.all[self.talk.here]["entries"]), 1)

    def test_an_answer_arrives_live_and_can_be_stopped(self):
        p = self.pocket(self.ready())
        p.say("send", text="Tell me", model="good")
        name = p.hear("sent")["id"]
        text, parts = "", 0
        for _ in range(4):
            d = p.hear("live")
            self.assertEqual((d["id"], d["at"] <= len(text)), (name, True))
            text, parts = text[:d["at"]] + d["text"], parts + 1
        self.assertTrue(self.talk.all[name]["entries"][-1]["text"].startswith(text.strip()))
        p.say("stop")
        self.assertTrue(self.until(lambda: not self.talk.working))
        self.assertTrue(self.talk.halted)
        while (d := p.hear("chat", seconds=1.5)) and d["working"]:
            pass
        self.assertEqual(d["entries"][-1]["text"], self.talk.all[name]["entries"][-1]["text"])

    def test_a_phone_does_not_stop_a_chat_that_it_cannot_see(self):
        p = self.pocket(self.ready())
        self.talk.open, self.talk.working = self.talk.all[self.talk.here], True
        p.say("stop")
        p.say("hello")
        p.hear("state")
        self.assertFalse(self.talk.halted)

    def test_tools_and_search_go_with_a_message(self):
        """The eight tools of Chat, and never a connector."""
        p = self.pocket(self.ready())
        self.assertEqual([t["key"] for t in self.first["tools"]], list(extras.TOOLS))
        p.say("send", text="Hello", model="good", search=True, tools=["maps", "recipes", "mcp-0a1b2c3d", "nonsense"])
        p.hear("sent")
        self.assertEqual(self.talk.wanted, (True, ["recipes", "maps"]))
        p.say("send", text="Hello", model="good", search="yes", tools="maps")
        p.hear("sent")
        self.assertEqual(self.talk.wanted, (False, []))
        self.talk.all[self.talk.known]["entries"][1]["search"] = {"words": ["prawns"], "sources": [{"title": f"Page {n}", "address": "https://example.org"} for n in range(20)], "problem": ""}
        p.say("open", id=self.talk.known)
        while (d := p.hear("chat"))["id"] != self.talk.known:
            pass
        self.assertEqual((d["entries"][1]["search"]["words"], len(d["entries"][1]["search"]["sources"])), (["prawns"], 12))

    def test_only_a_program_of_a_chat_runs(self):
        chat = self.talk.add("Dice", [("you", "print('mine')"), ("model", "```python\nprint(6)\n```\n```python\nname = input()\n```")])
        self.talk.all[self.talk.here]["entries"].append({"who": "model", "text": "print('secret')"})
        p, ran = self.pocket(self.ready()), []

        def run(code, live=None):
            ran.append(code)
            if live:
                typed = []
                live.begin(typed.append)
                live.look("Your name?")
                while not typed and not live.stop.wait(0.02):
                    pass
                return {"output": f"Hello {typed}", "good": True, "seconds": 1, "stopped": ""}
            return {"output": "6", "good": True, "seconds": 0.1, "stopped": ""}
        patch = mock.patch.object(extras, "run_python", run)
        patch.start()
        self.addCleanup(patch.stop)
        p.say("run", id=chat, code="print(6)", ask="1")
        d = p.hear("answer")
        self.assertEqual((d["ask"], d["data"]["output"]), ("1", "6"))
        for name, code in ((chat, "print(7)"), (chat, "print('mine')"), (chat, " "), (self.talk.here, "print('secret')"), ("", "print(6)")):
            p.say("run", id=name, code=code, ask="2")
            d = p.hear("answer")
            self.assertEqual((d["ask"], "data" in d, bool(d["problem"])), ("2", False, True), (name, code))
        self.assertEqual(ran, ["print(6)"])
        p.say("run", id=chat, code="name = input()", ask="3")
        got = [p.hear("answer", "code"), p.hear("answer", "code")]      # what it prints may be quicker than the answer that it runs
        live = next(d for d in got if d["t"] == "answer")["data"]["live"]
        self.assertEqual(next(d for d in got if d["t"] == "code")["code"], {"id": live, "output": "Your name?"})
        p.say("type", id="another", text="x")
        self.assertIn("not running", p.hear("problem")["text"])
        p.say("type", id=live, text="Ada")
        self.assertEqual((d := p.hear("code")["code"])["done"] and d["output"], "Hello ['Ada']")

    def test_a_map_comes_through_the_pc(self):
        p, asked = self.pocket(self.ready()), []
        with mock.patch.object(maps, "find", lambda places: asked.append(places) or [{"lat": 1, "lon": 2, "address": "There"}]), mock.patch.object(maps, "_get", lambda address, seconds=20: (b"x" * (800_000 if "big" in address else 10), "image/png")), \
                mock.patch.object(config, "DATA_DIR", self.box):
            p.say("find", places=["Louvre, Paris"] * 40, ask="1")
            self.assertEqual((p.hear("answer")["data"]["places"][0]["address"], len(asked[0])), ("There", maps.MOST))
            p.say("piece", address="https://tiles.openfreemap.org/a", ask="2")
            self.assertEqual(p.hear("answer")["data"], {"kind": "image/png", "piece": base64.b64encode(b"x" * 10).decode()})
            for n, address in enumerate(("https://example.org/x", "file:///c:/x", "https://tiles.openfreemap.org/../x", "https://tiles.openfreemap.org/big")):
                p.say("piece", address=address, ask=str(n))
                self.assertTrue(p.hear("answer").get("problem"), address)
        p.say("find", places=7, ask="9")
        self.assertTrue(p.hear("answer")["problem"])

    def test_a_timer_wakes_a_sleeping_phone(self):
        p, woken = self.pocket(self.ready()), []
        patch = mock.patch.object(self.phone, "_push", lambda key, address: woken.append(address))
        patch.start()
        self.addCleanup(patch.stop)
        p.say("notify", address="https://web.push.apple.com/abc")
        line = self.its_line()
        rung, ring = [], self.phone._nudge
        self.phone._nudge = lambda *a: (ring(*a), rung.append(a))
        p.say("timer", key="looked at", end=time.time() + 0.4)
        self.assertTrue(self.until(lambda: rung))
        p.say("timer", key="came late", end=time.time() - 5)
        self.assertTrue(self.until(lambda: len(rung) == 2))
        self.assertEqual((woken, line.timers), ([], {}), "the page is open, so it rings by itself")
        p.say("timer", key="stopped", end=time.time() + 60)
        self.assertTrue(self.until(lambda: line.timers))
        p.say("timer", key="stopped")
        self.assertTrue(self.until(lambda: not line.timers))
        p.say("away")
        p.say("timer", key="asleep", end=time.time() + 0.4)
        self.assertTrue(self.until(lambda: woken == ["https://web.push.apple.com/abc"]))
        for end in (time.time() - 500, time.time() + 90_000, "soon"):
            p.say("timer", key="wrong", end=end)
            self.assertIn("cannot be set", p.hear("problem")["text"])

    def test_a_picture_goes_there_and_comes_back(self):
        real = "data:image/png;base64," + base64.b64encode((config.PROJECT_DIR / "docs" / "art" / "toys.png").read_bytes()).decode()
        p, small, big = self.pocket(self.ready()), "data:image/jpeg;base64,AAAA", "data:image/png;base64," + "A" * phones.MOST_PICTURE
        self.assertTrue(self.first["models"][0]["sees"])
        p.say("send", text="", model="good", pictures=[small, real])
        name = p.hear("sent")["id"]
        self.assertEqual(p.hear("chat")["entries"][0]["pictures"], 2)
        p.say("look", id=name, at=0, number=1)
        self.assertTrue(p.hear("picture")["data"].startswith("data:image/jpeg;base64,/9j/"))
        for ask in ({"at": 0, "number": 2}, {"at": -1}, {"at": 99}, {"at": 0, "id": self.talk.here}):
            p.say("look", **{"id": name, **ask})
            self.assertEqual(p.hear("picture", "problem")["t"], "problem")
        p.say("send", text="", model="good", pictures=[big])
        self.assertIn("too big", p.hear("sent", "problem")["text"])

    def test_a_document_goes_there(self):
        p = self.pocket(self.ready())
        self.assertTrue(self.first["files"])
        p.say("send", text="What is it?", model="good", files=[{"name": "a.pdf", "text": "[Page 1]\nThe rent is 5."}, {"name": "b.txt", "data": base64.b64encode("Grüße".encode()).decode()}])
        name = p.hear("sent")["id"]
        self.assertEqual(self.talk.all[name]["entries"][0]["files"], [{"name": "a.pdf", "text": "[Page 1]\nThe rent is 5."}, {"name": "b.txt", "text": "Grüße"}])
        entries = p.hear("chat")["entries"]
        self.assertEqual((entries[0]["files"], entries[1]["read"]), (["a.pdf", "b.txt"], {"parts": 2, "of": 9}))      # the names go back, and not the words
        for files, why in (([{"name": "a", "text": "x"}] * 4, "too big"), ([{"name": "a", "text": "x" * (phones.MOST_FILES + 1)}], "too big"), ([{"name": "a.txt", "data": "%"}], "whole"), ([{"name": "a.bin", "data": base64.b64encode(bytes(range(256))).decode()}], "no text")):
            p.say("send", text="", model="good", files=files)
            self.assertIn(why, p.hear("sent", "problem")["text"])

    def test_the_pc_stays_awake_only_when_asked_and_plugged_in(self):
        said, power = [], {"plugged_in": True}
        with mock.patch.object(phones, "_stay_awake", said.append), mock.patch.object(phones.monitor, "reading", lambda: dict(power)), mock.patch.object(phones, "POWER", 0.05):
            self.ready()
            time.sleep(0.6)
            self.assertEqual((said, self.phone.view()["awake"]), ([], False))
            self.phone.keep_awake(True)
            self.assertTrue(self.until(lambda: said == [True]), said)
            self.assertTrue(Phone(self.talk, server=self.server, file=self.box / "phone.json").view()["awake"])
            power["plugged_in"] = False
            self.assertTrue(self.until(lambda: said == [True, False]), said)

    def test_what_the_pc_is_busy_with(self):
        p, row = self.pocket(self.ready()), lambda title, to, **more: {"key": title, "to": to, "title": title, "status": "Working", "part": 0.5, "state": "running", **more}
        self.assertEqual(self.first["work"], [])
        self.jobs = [row("Snake", "agent"), row("Private chat", "chat", private=True), row("Only here", "chat", chat=self.talk.here), row("Dinner", "chat", chat=self.talk.known, state="queued")]
        found = p.hear("work")["work"]
        self.assertEqual([(w["title"], w["part"], w["waits"]) for w in found], [("Snake", 0.5, False), ("Dinner", 0.5, True)])
        self.jobs = []
        self.assertEqual(p.hear("work")["work"], [])

    def test_pictures_are_made_and_seen(self):
        painter = config.PICTURE_MODELS[next(iter(config.PICTURE_MODELS))]
        with mock.patch.object(type(painter), "ready", lambda m: True), mock.patch.object(config, "PICTURE_MODELS", {"p": painter}):
            p = self.pocket(self.ready())
            self.assertEqual(self.first["painters"], [{"key": "p", "name": painter.name}])
            p.say("pictures")
            self.assertEqual(p.hear("pictures")["list"], [{"name": "old.png", "prompt": "A red door"}])
            p.say("see", name="old.png")
            preview = p.hear("seen")
            self.assertTrue(preview["data"].startswith("data:image/jpeg;base64,/9j/") and len(preview["data"]) < 60_000, len(preview["data"]))
            p.say("see", name="../phone.json")
            self.assertEqual(p.hear("seen", "problem")["t"], "problem")
            p.say("make", prompt="A blue door", model="nobody")
            self.assertEqual(p.hear("problem", "pictures")["t"], "problem")
            p.say("make", prompt="A blue door", model="p", shape="tall")
            self.assertTrue(p.hear("pictures")["working"])
            self.assertEqual(p.hear("painting")["steps"], 8)
            self.assertEqual([r["prompt"] for r in p.hear("pictures")["list"]], ["A blue door", "A red door"])

    def test_videos_are_made_queued_and_sent_in_pieces(self):
        painter = config.PICTURE_MODELS[next(iter(config.PICTURE_MODELS))]
        mover, png = replace(painter, makes="video", seconds=(2, 4), begins="both"), (config.PROJECT_DIR / "docs" / "art" / "toys.png").read_bytes()
        frame = bytes([0x10, 0, 0]) + b"\x9d\x01\x2a" + bytes(40)        # how a whole picture of this kind begins
        film = bytes.fromhex("1a45dfa380" "18538067" "01ffffffffffffff" "1f43b675" "01ffffffffffffff" "e78100") + b"\xa3" + bytes([0x80 | len(frame) + 4]) + bytes.fromhex("81000080") + frame
        with mock.patch.object(type(painter), "ready", lambda m: True), mock.patch.object(config, "PICTURE_MODELS", {"p": painter, "v": mover}):
            p = self.pocket(self.ready())
            self.assertEqual((self.first["painters"], self.first["movers"]), ([{"key": "p", "name": painter.name}], [{"key": "v", "name": mover.name, "seconds": [2, 4], "begins": "both"}]))
            (self.easel.folder / "film.webm").write_bytes(film + bytes(1_000_000))
            p.say("pictures")
            self.assertEqual(p.hear("pictures")["list"][-1], {"name": "film.webm", "prompt": "Waves"})
            p.say("see", name="film.webm")
            still = base64.b64decode(p.hear("seen")["data"].removeprefix("data:image/webp;base64,"))
            self.assertEqual((still[:4], still[8:16], still[20:]), (b"RIFF", b"WEBPVP8 ", frame))
            got = b""
            while len(got) < len(film) + 1_000_000:
                p.say("film", name="film.webm", at=len(got))
                piece = p.hear("film")
                self.assertEqual((piece["at"], piece["size"]), (len(got), len(film) + 1_000_000))
                got += base64.b64decode(piece["data"])
            self.assertEqual(got, film + bytes(1_000_000))
            for name in ("old.png", "../phone.json"):
                p.say("film", name=name, at=0)
                self.assertEqual(p.hear("film", "problem")["t"], "problem")
            p.say("make", prompt="A picture, please", model="v")         # never a video for somebody who asked for a picture, and the other way round
            self.assertEqual(p.hear("problem")["t"], "problem")
            p.say("make", prompt="It waves", model="v", makes="video", seconds=4, shape="tall", start=f"data:image/jpeg;base64,{base64.b64encode(shrink.jpg(png, 300)).decode()}")
            self.assertTrue(p.hear("pictures")["working"])
            wish = self.easel.wishes[-1]
            begins = base64.b64decode(wish["start"].split(",")[1])
            self.assertEqual((wish["makes"], wish["seconds"], begins[:8], struct.unpack(">II", begins[16:24])), ("video", 4, b"\x89PNG\r\n\x1a\n", easel.size_of("tall", "small", True)))
            p.say("make", prompt="The next one", model="p")
            waiting = p.hear("pictures")["queued"]
            self.assertEqual([q["prompt"] for q in waiting], ["The next one"])
            p.say("unqueue", key=waiting[0]["key"])
            self.assertEqual(p.hear("pictures")["queued"], [])
            p.say("make", prompt="It waves", model="v", makes="video", start="data:image/jpeg;base64,AAAA")
            self.assertIn("photo", p.hear("problem")["text"])

    def test_nothing_else_is_possible(self):
        p = self.pocket(self.ready())
        for what in ("switch", "close", "fresh_link", "remove", "keep_awake", "_keep", "say", "computer", "settings", "", None):
            p.say(what, on=False)
        p.say("send", text="too much", model="good")
        self.assertEqual(p.hear("state", "problem", "sent", "chat")["text"], "This chat is full.")
        self.assertTrue(self.phone.saved["on"])

    def test_a_message_that_was_recorded_does_nothing_the_second_time(self):
        p = self.pocket(self.ready())
        self.talk.pause = 0
        p.say("send", text="once", model="good")
        again = p.last
        p.hear("sent")
        self.assertTrue(self.until(lambda: not self.talk.working))
        many = len(self.talk.all)
        p.wire.send(again)
        self.assertIsNone(p.hear("sent", seconds=0.8))
        self.assertEqual(len(self.talk.all), many)
        self.phone.close()
        self.phone = self.talk_to(self.talk)                 # nor after the app was started again
        self.phone.watch()
        self.assertTrue(self.until(lambda: self.phone.state == "ready"))
        p.wire.send(again)
        self.assertIsNone(p.hear("sent", seconds=0.8))
        self.assertEqual(len(self.talk.all), many)

    def test_the_server_sees_nothing(self):
        link = self.ready()
        p = self.pocket(link)
        p.say("open", id=self.talk.known)
        p.hear("chat")
        seen = b"".join(data for _, data in self.house.seen) + json.dumps(self.house.passes).encode()
        for word in ("Prawns", "Dinner", "Good One", link.split("#k=")[1]):
            self.assertNotIn(word.encode(), seen)
        self.assertGreater(len(self.house.seen), 3)

    def test_each_phone_has_its_own_code_and_can_be_removed(self):
        first = self.ready()
        one = self.pocket(first, "iPhone")
        self.assertTrue(self.until(lambda: self.phone.view()["link"] not in ("", first)), "the code is for one phone")
        second = self.phone.view()["link"]
        self.assertTrue(self.until(lambda: second.split("#k=")[1] in self.phone.lines and self.phone.lines[second.split("#k=")[1]].state == "ready"))
        two = self.pocket(second, "iPhone")
        three = self.pocket(self.last_link(), "<b>Evil\u202e</b> phone with a very long name")
        self.assertEqual([p["name"] for p in self.phone.view()["list"]], ["iPhone", "iPhone 2", "bEvilb phone with a very"])
        self.assertTrue(self.until(lambda: self.phone.phones == 3))
        self.assertNotIn(first.split("#k=")[1], json.dumps(self.phone.view()), "the window gets no keys of phones that are in")
        # what is for one phone goes to that phone only
        one.say("open", id=self.talk.known)
        self.assertTrue(one.hear("chat"))
        self.assertIsNone(two.hear("chat", seconds=0.4))
        # one is removed. It hears that, and is out; the other one stays
        sign = self.phone.view()["list"][0]["sign"]
        self.phone.remove(sign)
        self.assertTrue(one.hear("removed"))
        self.assertTrue(self.until(lambda: self.phone.phones == 2))
        chats = len(self.talk.all)
        with contextlib.suppress(OSError, wire.Refused):
            one.say("send", text="still here", model="good")
        two.say("open", id=self.talk.known)
        self.assertTrue(two.hear("chat"))
        self.assertEqual(len(self.talk.all), chats)
        self.assertRaises(CommandError, self.phone.remove, sign)
        # after a start of the app they are all still known
        again = Phone(self.talk, server=self.server, file=self.box / "phone.json")
        self.assertEqual([p["name"] for p in again.view()["list"]], ["iPhone 2", "bEvilb phone with a very"])
        # another code leaves those that are in alone
        link = self.last_link()
        self.phone.fresh_link()
        self.assertNotEqual(self.phone.view()["link"], link)
        self.assertEqual(self.phone.phones, 2)
        two.say("open", id=self.talk.known)
        self.assertTrue(two.hear("chat"))
        self.phone.switch(False)
        self.assertTrue(self.until(lambda: self.phone.state == "off" and not any(role == "pc" for _, role, _ in self.house.here)))
        self.assertIsNotNone(three)

    def test_it_says_when_something_is_done(self):
        """Only to a phone that asked for it, wants to hear, and does not look at the page just now. And the message is empty."""
        sent, answers = [], []

        class Service:
            def open(self, ask, timeout):
                sent.append(ask)
                if answers:
                    raise answers.pop()
                return contextlib.nullcontext()
        patch = mock.patch.object(push.urllib.request, "build_opener", lambda *a: Service())
        patch.start()
        self.addCleanup(patch.stop)
        p, where = self.pocket(self.ready()), "https://web.push.apple.com/abc-1"
        listed = lambda: self.phone.saved["phones"][0]["push"]
        self.assertEqual(len(lock.from_letters(self.first["sender"])), 65)
        for wrong in ("http://web.push.apple.com/x", "https://127.0.0.1/x", "https://push.apple.com.evil.org/x", "https://a@push.apple.com/x", "https://push.apple.com:8080/x", "file:///c:/x"):
            p.say("notify", address=wrong)
            self.assertIn("does not know", p.hear("problem")["text"])
        p.say("notify", address=where)
        self.assertTrue(self.until(lambda: listed() == where))
        self.assertNotIn(where, json.dumps(self.phone.view()))

        def ask():
            p.say("send", text="Hello", model="good")
            self.assertTrue(p.hear("sent"))
        self.talk.pause = 0.001
        ask()                                                    # looked at: no message
        self.assertTrue(self.until(lambda: not self.talk.working and not self.its_line().waits))
        self.assertEqual(sent, [])
        ask()
        p.say("away")
        self.assertTrue(self.until(lambda: len(sent) == 1))
        head = dict(sent[0].header_items())
        self.assertEqual((sent[0].full_url, sent[0].data, head["Ttl"]), (where, b"", "3600"))
        self.assertNotIn("Hello", str(head))
        p.say("back")
        ask()
        answers.append(push.urllib.error.HTTPError(where, 410, "Gone", {}, None))
        p.wire.close()                                           # the phone sleeps, and then it has forgotten this address
        self.assertTrue(self.until(lambda: len(sent) == 2 and listed() == ""))

    def test_the_ticket_is_one_that_browsers_accept(self):
        """Signed by Windows, and checked here with the arithmetic of the curve itself."""
        key, where = push.new_key(), "https://fcm.googleapis.com/fcm/send/x"
        head, said, signed = push.ticket(key, where, 1000).split(".")
        self.assertEqual(json.loads(lock.from_letters(said)), {"aud": "https://fcm.googleapis.com", "exp": 44200, "sub": "https://curlicue.dev"})
        P, N = 2**256 - 2**224 + 2**192 + 2**96 - 1, 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
        G = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296, 0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)

        def add(a, b):
            if a is None or b is None:
                return a or b
            if a[0] == b[0] and (a[1] + b[1]) % P == 0:
                return None
            k = ((3 * a[0] ** 2 - 3) * pow(2 * a[1], -1, P) if a == b else (b[1] - a[1]) * pow(b[0] - a[0], -1, P)) % P
            x = (k * k - a[0] - b[0]) % P
            return x, (k * (a[0] - x) - a[1]) % P

        def times(k, a):
            out = None
            while k:
                out, a, k = add(out, a) if k & 1 else out, add(a, a), k >> 1
            return out
        number = lambda b: int.from_bytes(b, "big")
        q, s_ = lock.from_letters(push.public(key)), lock.from_letters(signed)
        rr, ss, e = number(s_[:32]), number(s_[32:]), number(hashlib.sha256(f"{head}.{said}".encode()).digest())
        w = pow(ss, -1, N)
        self.assertEqual(add(times(e * w % N, G), times(rr * w % N, (number(q[1:33]), number(q[33:]))))[0] % N, rr)
        self.assertEqual((q[0], len(q), len(s_)), (4, 65, 64))

    @mock.patch.object(phones, "MOST_PHONES", 6)
    def test_no_more_than_there_are_places(self):
        self.ready()
        for _ in range(phones.MOST_PHONES):
            self.pocket(self.last_link())
        view = self.phone.view()
        self.assertEqual((len(view["list"]), view["link"], view["full"]), (phones.MOST_PHONES, "", True))
        self.assertTrue(self.until(lambda: len(self.phone.lines) == phones.MOST_PHONES))
        self.phone.remove(self.phone.view()["list"][3]["sign"])
        self.assertTrue(self.phone.view()["link"])
        self.pocket(self.last_link())

    def test_a_file_from_before(self):
        """Up to 1.30 the keys lay there as they are, and a phone kept the key of its code. It stays in, the old code is good for nothing, and the file gets locked."""
        code, key = lock.letters(bytes(range(32))), lock.letters(bytes(range(1, 33)))
        (self.box / "phone.json").write_text(json.dumps({"on": True, "key": code, "phones": [{"key": key, "name": "iPhone", "seen": 5.0, "push": ""}]}), "utf-8")
        self.phone = self.talk_to(self.talk)
        self.phone.watch()
        self.assertEqual(self.again(key).hear("state")["talks"][0]["title"], "Dinner")
        self.assertNotIn(code, self.ready())
        kept = (self.box / "phone.json").read_text("utf-8")
        self.assertEqual((list(json.loads(kept)), key in kept, code in kept), (["locked"], False, False))

    def test_it_comes_back_after_a_broken_line(self):
        self.ready()
        with mock.patch("harness.phone.WAITS", (0.1,)):
            next(who for _, role, who in self.house.here if role == "pc").connection.shutdown(2)
            self.assertTrue(self.until(lambda: self.phone.state != "ready"))
            self.assertTrue(self.until(lambda: self.phone.state == "ready"))

    def test_an_answer_that_ends_while_the_phone_is_gone(self):
        """FOUND: the phone came back to half an answer, and it stayed like that."""
        p = self.pocket(self.ready())
        p.say("send", text="Tell me", model="good")
        name = p.hear("sent")["id"]
        p.wire.close()
        self.assertTrue(self.until(lambda: not self.talk.working, 15))
        back = self.again(p.key)
        back.name, back.boot, back.n = p.name, p.boot, p.n + 5
        back.say("hello", device="iPhone")
        d = back.hear("chat")
        self.assertEqual((d["id"], d["working"]), (name, False))
        self.assertEqual(d["entries"][-1]["text"], self.talk.all[name]["entries"][-1]["text"])

    def test_the_same_message_twice_counts_once(self):
        """FOUND: if only the "I have it" got lost, the phone asked to send it again, and then it was there twice."""
        p = self.pocket(self.ready())
        chats = len(self.talk.all)
        names = []
        for key in ("abc", "abc", "def"):
            p.say("send", text="Tell me", model="good", key=key)
            d = p.hear("sent")
            self.assertEqual(d["key"], key)
            names.append(d["id"])
            self.assertTrue(self.until(lambda: not self.talk.working, 15))
        self.assertEqual(names[0], names[1])
        self.assertNotEqual(names[0], names[2])
        self.assertEqual(len(self.talk.all), chats + 2)

    def test_a_long_chat_goes_without_its_beginning(self):
        long = self.talk.add("Long", [("you", "x" * 100_000)] * 12)
        p = self.pocket(self.ready())
        p.say("open", id=long)
        d = p.hear("chat")
        self.assertEqual((d["cut"] > 0, d["cut"] + len(d["entries"])), (True, 12))


class BreakingIn(Base):
    """What somebody could try who has seen the code, or has the phone in the hand."""
    def knock(self, link, **more):
        p = Pocket(self.server, link)
        self.addCleanup(p.wire.close)
        p.say("hello", device="Evil", **more)
        return p

    def test_nobody_is_in_before_the_pc_says_yes(self):
        self.strict = True
        p = self.knock(self.ready())
        p.boot = self.phone.boot
        self.assertEqual(p.hear("wait", "state")["t"], "wait")
        for what, more in (("open", {"id": self.talk.known}), ("send", {"text": "hi", "model": "good"}), ("pictures", {}), ("pin", {"code": "1234"}), ("change", {"code": "1234"}), ("back", {})):
            p.say(what, **more)
        self.assertIsNone(p.hear("state", "chat", "sent", "pictures", "problem", "answer", "live", "work", seconds=1.2))
        self.talk.send("The owner writes", "good")                # nor does it overhear anything
        self.assertIsNone(p.hear("state", "chat", "live", "work", seconds=0.8))
        self.assertEqual(([a["name"] for a in self.phone.view()["asking"]], self.phone.view()["list"], len(self.talk.all)), (["Evil"], [], 3))
        self.phone.turn_away()
        self.assertTrue(p.hear("removed")["refused"])
        self.assertEqual((self.phone.view()["asking"], self.phone.saved["phones"]), ([], []))

    def test_a_photo_of_the_code_is_worth_nothing(self):
        link = self.ready()
        p = self.pocket(link)
        self.assertNotEqual(p.key, link.split("#k=")[1])
        self.assertTrue(self.until(lambda: link.split("#k=")[1] not in self.phone.lines))
        try:                                                     # the server may still know the place, but nobody is there
            late = self.knock(link)
        except (OSError, wire.Refused):
            late = None
        self.assertIsNone(late and late.hear("state", "wait", "moved", seconds=0.8))
        p.say("open", id=self.talk.known)
        self.assertTrue(p.hear("chat"))

    def test_two_with_the_same_code(self):
        self.strict = True
        link = self.ready()
        one, two = self.knock(link), self.knock(link)
        self.assertTrue(self.until(lambda: self.phone.asking and self.phone.asking["line"].pages == 2))
        self.assertTrue(self.until(lambda: len(self.phone.view()["asking"]) == 2))
        self.assertRaisesRegex(CommandError, "More than one phone", self.phone.let_in)
        self.assertRaisesRegex(CommandError, "once more", self.phone.let_in, one.name)      # these two show no key of their own, so each could read what the other one gets
        self.assertIsNone(one.hear("moved", "state", seconds=0.4) or two.hear("moved", "state", seconds=0.4))
        self.assertEqual(self.phone.saved["phones"], [])

    def test_several_come_in_with_one_code_and_none_can_read_the_key_of_another(self):
        self.strict = True
        link, halves = self.ready(), [lock.Half(), lock.Half(), lock.Half()]
        mine, other, late = [self.knock(link, pub=lock.letters(half.public)) for half in halves]
        self.assertTrue(self.until(lambda: len(self.phone.view()["asking"]) == 3))
        self.assertEqual({a["id"]: a["number"] for a in self.phone.view()["asking"]}[mine.name], lock.number(halves[0].public))
        other.n += 1                                             # somebody who knows the code cannot put his own half in the place of mine
        other.wire.send(other.out.close(json.dumps({"t": "hello", "phone": mine.name, "boot": "", "n": 1, "device": "x", "pub": lock.letters(halves[1].public)}).encode()))
        self.assertFalse(self.until(lambda: self.phone.knocking[mine.name]["pub"] != halves[0].public, 0.4))
        self.phone.let_in(mine.name)
        got, seen = mine.hear("moved"), other.hear("moved")      # both hear it
        read = lambda half, d: lock.Lock(half.agree(lock.from_letters(d["pub"]))).open(lock.from_letters(d["sealed"]))
        key = lock.letters(read(halves[0], got))
        self.assertEqual((got["phone"], "key" in got, key), (mine.name, False, self.phone.saved["phones"][0]["key"]))
        with self.assertRaises(lock.Broken):
            read(halves[1], seen)
        self.assertEqual(self.again(key).hear("state")["talks"][0]["title"], "Dinner")
        self.phone.let_in(late.name)                             # the next one, with the same code
        while (d := late.hear("moved")) and d["phone"] != late.name:      # it heard the one for the first phone too
            pass
        self.assertTrue(read(halves[2], d))
        self.assertEqual(len(self.phone.saved["phones"]), 2)

    def test_the_preview_of_a_camera_is_not_a_second_phone(self):
        self.strict = True
        link, half = self.ready(), lock.Half()
        preview = self.knock(link, pub=lock.letters(lock.Half().public))
        self.assertTrue(preview.hear("wait"))
        real = self.knock(link, pub=lock.letters(half.public))
        self.assertTrue(real.hear("wait"))
        preview.wire.close()
        self.assertTrue(self.until(lambda: [a["id"] for a in self.phone.view()["asking"]] == [real.name]))
        self.phone.let_in()
        self.assertEqual(real.hear("moved")["phone"], real.name)

    def test_the_code_ends_with_the_page(self):
        with mock.patch.object(phones, "DOOR", 0.6):
            self.strict = True
            link = self.ready()
            self.assertTrue(self.until(lambda: not self.phone.view()["link"]))
            self.assertTrue(self.until(lambda: not self.phone.lines))
            self.assertNotEqual(self.last_link(), link)
        self.phone.shut_door()
        self.assertEqual((self.phone.view()["link"], self.phone.lines), ("", {}))
        with mock.patch.object(phones, "CODE", 0):               # and one code does not stay for hours
            first = self.last_link()
            self.assertNotEqual(self.last_link(), first)

    def test_a_phone_that_did_not_hear_that_it_is_in(self):
        self.strict = True
        p = self.knock(self.ready())
        p.hear("wait")
        self.phone.let_in()
        key = p.hear("moved")["key"]
        p.say("hello", device="Evil")
        self.assertEqual(p.hear("moved")["key"], key)
        other = Pocket(self.server, f"x#k={next(iter(self.phone.moved))[0]}")      # another one with the code does not get it
        self.addCleanup(other.wire.close)
        other.say("hello")
        self.assertIsNone(other.hear("moved", seconds=0.5))

    def with_pin(self, code="2580"):
        p = self.pocket(self.ready())
        p.say("change", code=code, ask="7")
        self.assertEqual(p.hear("answer")["ask"], "7")
        self.assertTrue(p.hear("state")["pin"])
        return p

    def test_a_key_without_the_pin_opens_nothing(self):
        p = self.with_pin()
        self.assertNotIn("2580", json.dumps(self.phone.saved))
        p.say("open", id=self.talk.known)
        self.assertTrue(p.hear("chat"), "the page that chose it stays open")
        p.wire.close()
        self.assertTrue(self.until(lambda: not self.phone.phones))
        thief = self.again(p.key)
        self.assertEqual(thief.hear("locked", "state")["t"], "locked")
        for what, more in (("open", {"id": self.talk.known}), ("send", {"text": "hi", "model": "good"}), ("change", {"code": ""}), ("face", {"id": "x" * 20, "key": "y"}), ("back", {}), ("notify", {"address": ""})):
            thief.say(what, **more)
            self.assertEqual(thief.hear("locked", "state", "chat", "sent", "answer", "problem")["t"], "locked", what)
        self.talk.send("The owner writes", "good")
        self.assertIsNone(thief.hear("state", "chat", "live", "work", seconds=0.8))
        thief.say("pin", code="2580")
        self.assertTrue(thief.hear("state")["talks"])
        thief.say("change", code="", old="1111")                 # an open page in the wrong hands cannot take the PIN away
        self.assertIn("not the PIN", thief.hear("problem", "answer")["text"])

    def test_trying_pins(self):
        p = self.with_pin()
        p.wire.close()
        self.assertTrue(self.until(lambda: not self.phone.phones))
        thief, now = self.again(p.key), [time.time()]
        thief.hear("locked")
        with mock.patch.object(phones.phone_pin.time, "time", lambda: now[0]):
            for n in range(1, 10):
                thief.say("pin", code=f"{n:04}")
                d = thief.hear("locked")
                self.assertEqual((d["wrong"], d["left"], d["rest"]), (True, 10 - n, 0 if n < 5 else 30 * 2 ** (n - 5)))
                if d["rest"]:
                    thief.say("pin", code="2580")                # in the wait even the right one is not looked at
                    self.assertEqual(thief.hear("locked", "state")["left"], 10 - n)
                    now[0] += d["rest"] + 1
                if n == 5:                                       # a restart does not give new tries
                    self.assertEqual(Phone(self.talk, server=self.server, file=self.box / "phone.json").saved["phones"][0]["pin"]["wrong"], 5)
            thief.say("pin", code="0000")
            self.assertTrue(thief.hear("removed"))
        self.assertEqual(self.phone.view()["list"], [])

    def test_a_page_that_was_away(self):
        p = self.with_pin()
        p.say("away")
        p.say("back")
        self.assertEqual(p.hear("state", "locked")["t"], "state")
        with mock.patch.object(phones, "REST", 0):
            p.say("away")
            time.sleep(0.05)
            p.say("back")
            self.assertEqual(p.hear("state", "locked")["t"], "locked")
        for bad in ("12", "abcd", "1" * 13, "１２３４"):
            self.assertRaises(CommandError, phones.phone_pin.made, bad)

    def test_a_face_has_to_sign_this_question_on_this_page(self):
        pin, key, home = phones.phone_pin, push.new_key(), "https://phone.example.org"
        kept = pin.face("name-of-the-key", lock.letters(pin.HEAD + lock.from_letters(key)[:64]))

        def proof(ask="Q1", origin=home, kind="webauthn.get", flags=5, host="phone.example.org", signer=key):
            said = json.dumps({"type": kind, "challenge": ask, "origin": origin, "crossOrigin": False}).encode()
            data = hashlib.sha256(host.encode()).digest() + bytes([flags]) + bytes(4)
            raw = push.sign(signer, data + hashlib.sha256(said).digest())
            part = lambda n: (lambda b: b"\x02" + bytes([len(b)]) + b)((b"\0" if n.lstrip(b"\0")[:1] >= b"\x80" else b"") + n.lstrip(b"\0"))
            both = part(raw[:32]) + part(raw[32:])
            return {"id": "name-of-the-key", "client": lock.letters(said), "data": lock.letters(data), "sign": lock.letters(b"\x30" + bytes([len(both)]) + both)}
        self.assertTrue(pin.proven(kept, "Q1", home, proof()))
        for wrong in ({"ask": "Q2"}, {"origin": "https://evil.example.org"}, {"kind": "webauthn.create"}, {"flags": 1}, {"flags": 4}, {"host": "evil.example.org"}, {"signer": push.new_key()}):
            self.assertFalse(pin.proven(kept, "Q1", home, proof(**wrong)), wrong)
        self.assertFalse(pin.proven(kept, "", home, proof(ask="")))
        for broken in ({}, {**proof(), "sign": "AAAA"}, {**proof(), "id": "other"}, {**proof(), "client": "!"}, None):
            self.assertFalse(pin.proven(kept, "Q1", home, broken))

    def test_one_phone_cannot_keep_the_pc_busy_for_ever(self):
        p = self.pocket(self.ready())
        self.talk.pause = 0
        with mock.patch.dict(phones.OFTEN, {"send": (3, 600)}):
            for n in range(3):
                p.say("send", text=f"Question {n}", model="good")
                self.assertTrue(p.hear("sent"))
            p.say("send", text="One more", model="good")
            self.assertIn("a lot in a short time", p.hear("problem", "sent")["text"])


class WithTheRealRoom(unittest.TestCase):
    """The Chat section itself, with a made-up model. What it tells the window reaches the phone too."""
    until, talk_to, again, _let_in, strict, setUp, say, reply = Base.until, Base.talk_to, Base.again, Base._let_in, False, test_talk.Talking.setUp, test_talk.Talking.say, test_talk.Talking.reply

    def test_a_chat_goes_both_ways(self):
        base = Base("setUp")
        base.setUp()
        self.addCleanup(base.doCleanups)
        self.server, self.box, go = base.server, base.box, threading.Event()

        def reply(messages, **_):
            for word in ("The ", "Moon"):
                self.room._from_model("stream", {"part": "reply", "text": word})
                time.sleep(0.5)
            go.wait(5)
        old = self.say("An old question")
        here = self.say("Stays on this PC")
        self.room.keep_here(here, True)
        self.phone = self.talk_to(self.room)
        self.room.models.chat = reply
        link = Base.ready(self)
        p = Base.pocket(self, link)
        self.assertEqual(([t["id"] for t in self.first["talks"]], [m["key"] for m in self.first["models"]]), ([old], [c["key"] for c in self.room.choices()]))
        p.say("open", id=old)
        self.assertEqual([(e["who"], e["text"]) for e in p.hear("chat")["entries"]], [("you", "An old question"), ("model", "answer 1")])
        p.say("send", id=old, text="Why are there tides?", model="big")
        self.assertEqual(p.hear("sent", "problem")["t"], "sent")
        text = ""
        while text != "The Moon" and (d := p.hear("live", "chat")):        # pieces, joined as the page does it
            text = text[:d["at"]] + d["text"] if d["t"] == "live" else d["entries"][-1]["text"]
        self.assertEqual((text, self.room.working), ("The Moon", True))
        go.set()
        while (d := p.hear("chat")) and d["working"]:
            pass
        self.assertEqual([e["text"] for e in d["entries"]], ["An old question", "answer 1", "Why are there tides?", "The Moon"])
        p.say("send", id=old, text="With a model that is not there", model="nobody")
        self.assertEqual(p.hear("sent", "problem")["t"], "problem")


def small_pdf(*pages):
    """A PDF. Every page is a text, with a new line where the text has one."""
    kids = " ".join(f"{4 + 2 * n} 0 R" for n in range(len(pages)))
    parts = ["<< /Type /Catalog /Pages 2 0 R >>", f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    for n, line in enumerate(pages):
        words = "BT /F1 12 Tf 16 TL 40 780 Td " + " T* ".join(f"({part}) Tj" for part in line.split("\n")) + " ET"
        parts += [f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents {5 + 2 * n} 0 R /Resources << /Font << /F1 3 0 R >> >> >>", f"<< /Length {len(words)} >>\nstream\n{words}\nendstream"]
    out, places = b"%PDF-1.4\n", []
    for n, part in enumerate(parts, 1):
        places.append(len(out))
        out += f"{n} 0 obj\n{part}\nendobj\n".encode()
    table = "".join(f"{at:010} 00000 n \n" for at in places)
    return out + f"xref\n0 {len(parts) + 1}\n0000000000 65535 f \n{table}trailer\n<< /Size {len(parts) + 1} /Root 1 0 R >>\nstartxref\n{len(out)}\n%%EOF".encode()


@unittest.skipUnless(config.EDGE.exists(), "needs Edge")
class ThePage(Base):
    def test_a_wide_table_keeps_its_words_whole(self):
        """FOUND on a small screen: twelve columns were squeezed until one letter stood in each line."""
        table = "| " + " | ".join(f"Column number {n}" for n in range(12)) + " |\n" + "|---" * 12 + "|\n" + "| " + " | ".join("a value with words" for _ in range(12)) + " |"
        self.talk.add("Wide", [("you", "All of them"), ("model", table)])
        link, site = self.ready(), type("Site", (), {"origin": self.server})
        browser = _Browser(self.server, (390, 780))
        self.addCleanup(browser.close)
        tab = _Tab(browser, PageResult(), site)
        tab.call("Emulation.setDeviceMetricsOverride", width=320, height=568, deviceScaleFactor=2, mobile=True)
        tab.open(link)
        for what in ("[...document.querySelectorAll('.talks button')].find((b) => b.textContent.includes('Wide'))?.click()", "0"):
            end = time.monotonic() + 15
            while time.monotonic() < end and not tab.evaluate("document.querySelectorAll('.prose th').length === 12" if what == "0" else "[...document.querySelectorAll('.talks button')].some((b) => b.textContent.includes('Wide'))", 20):
                tab.pump(0.1)
            tab.evaluate(what, 20)
        narrow, sideways, page = json.loads(tab.evaluate("""JSON.stringify([Math.min(...[...document.querySelectorAll('.prose th')].map((c) => c.clientWidth)),
          document.querySelector('.prose table').scrollWidth > document.querySelector('.prose table').clientWidth, document.documentElement.scrollWidth <= innerWidth])""", 20))
        self.assertGreater(narrow, 70)
        self.assertEqual((sideways, page), (True, True))

    def test_a_pdf_is_read_on_the_phone(self):
        link, result = self.ready(), PageResult()

        class Site:
            origin = self.server
        browser = _Browser(self.server, (390, 780))
        tab = _Tab(browser, result, Site)

        def wait(code):
            end = time.monotonic() + 30
            while time.monotonic() < end and not tab.evaluate(f"Boolean({code})", 20):
                tab.pump(0.1)
            self.assertTrue(tab.evaluate(f"Boolean({code})", 20), (code, tab.evaluate("document.body.innerText", 20), result.errors))
        choose = """(() => { const data = new DataTransfer(), add = (name, type, text) => data.items.add(new File([Uint8Array.from(atob(text), (c) => c.charCodeAt(0))], name, { type })); %s
          const file = document.querySelector('input[type=file]'); file.files = data.files; file.dispatchEvent(new Event('change')); })()"""
        code = lambda data: base64.b64encode(data).decode()
        try:
            tab.call("Emulation.setDeviceMetricsOverride", width=390, height=780, deviceScaleFactor=2, mobile=True)
            tab.open(link)
            wait("document.querySelectorAll('.talks button').length === 1")
            tab.evaluate("document.querySelector('[aria-label=\"New chat\"]').click()", 20)
            wait("document.querySelector('[aria-label=\"Add a picture or a document\"]:not([hidden])')")
            tab.evaluate(choose % f"add('A rather long name of a contract that goes on.pdf', 'application/pdf', '{code(small_pdf('The rent is 1850 dollars.', 'Cats are allowed here.'))}'); add('note.txt', 'text/plain', '{code(b'A note.')}');", 20)
            wait("document.querySelectorAll('.paper').length === 2")
            self.assertEqual(tab.evaluate("[document.querySelector('.paper small').textContent, document.querySelector('.box .main').disabled, Math.max(...[...document.querySelectorAll('.paper')].map((p) => p.getBoundingClientRect().right)) <= 380]", 20), ["2 pages", False, True])
            tab.evaluate("document.querySelector('.box .main').click()", 20)
            wait("document.body.textContent.includes('Looked up 2 of 9 passages in the file')")
            sent = next(t for t in self.talk.all.values() if t["entries"] and t["entries"][0].get("files"))["entries"][0]["files"]
            self.assertEqual([(f["name"], "The rent is 1850 dollars." in f["text"], "Cats are allowed" in f["text"]) for f in sent], [("A rather long name of a contract that goes on.pdf", True, True), ("note.txt", False, False)])
            self.assertEqual((sent[1]["text"], tab.evaluate("document.querySelectorAll('.paper').length", 20)), ("A note.", 0))
            # a long one, as people have them: thirty full pages, and not a line is lost
            lines = [f"Line {n} on page {page} says something about the house and the garden." for page in range(1, 31) for n in range(1, 41)]
            tab.evaluate(choose % f"add('long.pdf', 'application/pdf', '{code(small_pdf(*('\n'.join(lines[k:k + 40]) for k in range(0, 1200, 40))))}');", 20)
            wait("document.querySelectorAll('.paper').length === 1")
            self.assertEqual(tab.evaluate("document.querySelector('.paper small').textContent", 20), "30 pages")
            tab.evaluate("document.querySelector('.box .main').click()", 20)
            wait("document.querySelectorAll('.paper').length === 0")
            long = [f["text"] for t in self.talk.all.values() for e in t["entries"] for f in e.get("files") or [] if f["name"] == "long.pdf"]
            self.assertEqual([line for line in lines if line not in long[0].split("\n")], [])
            tab.evaluate(choose % f"add('broken.pdf', 'application/pdf', '{code(b'no pdf at all')}');", 20)
            wait("document.getElementById('toasts').textContent.includes('broken.pdf cannot be read')")
            self.assertEqual(result.errors, [])
        finally:
            browser.close()

    def test_long_words_do_not_make_the_page_wider(self):
        """A phone lays the page out as wide as its widest part, so one long title would push everything out of sight."""
        long = "Somebody asked me something with a very long title that never ends and goes on and on"
        self.talk.all[self.talk.add(long, [("you", long + "x" * 90), ("model", f"`{'y' * 120}`\n\n| a | b |\n|---|---|\n| {'z' * 80} | {'q' * 80} |\n\n```\n{'code ' * 60}\n```")])]["updated"] += 9
        link = self.ready()

        class Site:
            origin = self.server
        browser = _Browser(self.server, (390, 780))
        tab = _Tab(browser, PageResult(), Site)
        try:
            tab.call("Emulation.setDeviceMetricsOverride", width=390, height=780, deviceScaleFactor=2, mobile=True)
            tab.open(link)
            far = "Math.round(Math.max(innerWidth, ...[...document.querySelectorAll('header, header *, main, footer, .mine, .prose, .talks button')].map((e) => e.getBoundingClientRect().right)))"
            for see in (".talks button", ".prose code"):
                end = time.monotonic() + 8
                while time.monotonic() < end and not tab.evaluate(f"Boolean(document.querySelector('{see}'))", 20):
                    tab.pump(0.1)
                self.assertEqual(tab.evaluate(f"[Boolean(document.querySelector('{see}')), {far}]", 20), [True, 390], see)
                tab.evaluate("[...document.querySelectorAll('.talks button')].at(-1)?.click()", 20)
        finally:
            browser.close()

    def test_a_chat_from_the_phone(self):
        link, result = self.ready(), PageResult()

        class Site:
            origin = self.server
        browser = _Browser(self.server, (390, 780))
        tab = _Tab(browser, result, Site)
        js = lambda code: tab.evaluate(code, 20)
        where = lambda: js("document.querySelector('.where').textContent")

        def wait(code, seconds=30):
            end = time.monotonic() + seconds
            while time.monotonic() < end and not js(code):
                tab.pump(0.1)
            self.assertTrue(js(code), code)
        try:
            tab.open(link)
            wait("document.querySelectorAll('.talks button').length === 1")
            self.assertEqual(where(), "Your PC")
            js("document.querySelector('.talks button').click()")
            wait("document.querySelector('.prose strong')?.textContent === 'Prawns'")
            js("document.querySelector('[aria-label=\"All chats\"]').click()")
            js("document.querySelector('[aria-label=\"New chat\"]').click()")
            js("(() => { const i = document.querySelector('textarea'); i.value = '<img src=x onerror=alert(1)>'; i.dispatchEvent(new Event('input')); document.querySelector('.box .main').click(); })()")
            wait("(document.querySelector('.prose')?.textContent || '').includes('word20')")
            self.assertEqual(js("[document.querySelectorAll('main img').length, document.querySelector('.mine').textContent, document.querySelector('textarea').value, document.querySelector('.box .main').getAttribute('aria-label')]"), [0, "<img src=x onerror=alert(1)>", "", "Stop"])
            js("document.querySelector('.box .main').click()")
            wait("document.querySelector('.box .main').getAttribute('aria-label') === 'Send'")
            self.assertEqual(js("document.querySelector('.prose').textContent.trim()"), self.talk.open["entries"][-1]["text"].strip())
            self.assertEqual(js("[document.documentElement.scrollWidth <= innerWidth, location.hash.length]"), [True, 0])
            js("""(async () => { const c = document.createElement('canvas'); c.width = 3000; c.height = 2000; const p = c.getContext('2d'); p.fillStyle = '#c33'; p.fillRect(0, 0, 3000, 2000);
                const f = new File([await new Promise((ok) => c.toBlob(ok))], 'a.png', { type: 'image/png' }), all = new DataTransfer(); all.items.add(f); const i = document.querySelector('input[type=file]'); i.files = all.files; i.dispatchEvent(new Event('change')); })()""")
            wait("document.querySelectorAll('.strip img').length === 1")
            if os.environ.get("PHONE_SHOT"):
                tab.pump(0.3)
                tab.screenshot(Path(os.environ["PHONE_SHOT"]) / "strip.png")
            js("document.querySelector('.box .main').click()")
            wait("document.querySelector('.mine .photo')?.naturalWidth === 1536 && !document.querySelector('.strip img')")
            js("document.querySelector('[aria-label=\"All chats\"]').click()")
            js("document.querySelector('.talks button:last-child').click()")
            wait("document.querySelectorAll('.photos button').length === 1")
            js("document.querySelector('.photos button').click()")
            wait("document.querySelector('.mine .photo')?.naturalWidth === 1280")
            if os.environ.get("PHONE_SHOT"):
                tab.pump(0.3)
                tab.screenshot(Path(os.environ["PHONE_SHOT"]) / "shown.png")
            self.phone.switch(False)
            wait("document.querySelector('.where').textContent === 'PC is off'")
            self.phone.switch(True)
            wait("document.querySelector('.where').textContent === 'Your PC'")
            self.assertEqual([p["name"] for p in self.phone.view()["list"]], ["Browser"])
            self.phone.remove(self.phone.view()["list"][0]["sign"])
            wait("document.querySelector('h2')?.textContent === 'This phone was removed'")
            self.assertEqual(js("[location.hash, localStorage.getItem('key')]"), ["", None])
        finally:
            browser.close()
        self.assertEqual([e for e in result.errors if "favicon" not in e], [])

    def test_a_video_plays_on_the_phone(self):
        painter = config.PICTURE_MODELS[next(iter(config.PICTURE_MODELS))]
        mover = replace(painter, name="Mover", makes="video", seconds=(2, 4), begins="picture")
        for patch in (mock.patch.object(type(painter), "ready", lambda m: True), mock.patch.object(config, "PICTURE_MODELS", {"p": painter, "v": mover}), mock.patch.object(phones, "MOST_PIECE", 20_000)):
            patch.start()
            self.addCleanup(patch.stop)
        link, result = self.ready(), PageResult()
        browser = _Browser(self.server, (390, 780))
        self.addCleanup(browser.close)
        tab = _Tab(browser, result, type("Site", (), {"origin": self.server}))
        tab.call("Emulation.setDeviceMetricsOverride", width=390, height=780, deviceScaleFactor=2, mobile=True)
        js = lambda code: tab.evaluate(code, 20)

        def wait(code, seconds=30):
            end = time.monotonic() + seconds
            while time.monotonic() < end and not js(code):
                tab.pump(0.1)
            self.assertTrue(js(code), f"{code}\n{result.errors}\n{js('document.body.innerText')}\n{self.easel.queue}")

        def shot(name):
            if os.environ.get("PHONE_SHOT"):
                tab.pump(0.5)
                tab.screenshot(Path(os.environ["PHONE_SHOT"]) / name)
        tab.open(link)
        wait("document.querySelectorAll('.tabs button').length === 3")
        js("""(() => { const c = document.createElement('canvas'); c.width = 320; c.height = 180; const x = c.getContext('2d'); let n = 0;
          const t = setInterval(() => { x.fillStyle = `hsl(${n * 7},60%,45%)`; x.fillRect(0, 0, 320, 180); x.fillStyle = '#fff'; x.fillRect(n * 5 % 320, 70, 40, 40); n++; }, 40);
          const r = new MediaRecorder(c.captureStream(25), { mimeType: 'video/webm;codecs=vp8', videoBitsPerSecond: 900000 }), parts = []; r.ondataavailable = (e) => parts.push(e.data);
          r.onstop = async () => { clearInterval(t); const b = new Uint8Array(await new Blob(parts).arrayBuffer()); let s = ''; for (const v of b) s += String.fromCharCode(v); window.film = btoa(s); }; r.start(); setTimeout(() => r.stop(), 1800); })()""")
        wait("Boolean(window.film)", 15)
        (self.box / "film.webm").write_bytes(base64.b64decode(js("window.film")))
        js("document.querySelectorAll('.tabs button')[1].click()")
        wait("document.querySelector('.tile[data-name=\\'film.webm\\'] img')?.naturalWidth === 320")      # its first picture
        shot("v1.png")
        js("document.querySelector('.tile[data-name=\\'film.webm\\']').click()")
        wait("document.querySelector('.viewer video')?.currentTime > 0.2 && !document.querySelector('.viewer .main').disabled", 15)
        shot("v2.png")
        js("document.querySelector('.viewer button').click()")
        # a new one, which has to begin with a photo
        js("[...document.querySelectorAll('.both button')].find((b) => b.textContent === 'Video').click()")
        js("(() => { const i = document.querySelector('footer textarea'); i.value = 'The sea rises'; i.dispatchEvent(new Event('input')); })()")
        self.assertEqual(js("[document.querySelector('.box .main').disabled, document.querySelector('.box .first').textContent, document.querySelector('[aria-label=Length]').hidden]"), [True, "Choose the photo it begins with", False])
        js("""(() => { const c = document.createElement('canvas'); c.width = 600; c.height = 400; c.getContext('2d').fillRect(0, 0, 600, 400); c.toBlob((b) => { const d = new DataTransfer(); d.items.add(new File([b], 'a.png', { type: 'image/png' })); const f = document.querySelector('.box input[type=file]'); f.files = d.files; f.dispatchEvent(new Event('change')); }); })()""")
        wait("!document.querySelector('.box .main').disabled && Boolean(document.querySelector('.box .first img'))")
        self.easel.working = True                                # the PC is busy: it waits, and Stop is there as well
        self.easel.tell({"type": "easel", "changed": True})
        wait("!document.querySelector('.box [aria-label=Stop]').hidden && document.querySelector('.box .main').getAttribute('aria-label') === 'Queue it'")
        shot("v3.png")
        js("document.querySelector('.box .main').click()")
        wait("document.querySelector('.tile.later')?.textContent.includes('The sea rises')")
        self.assertEqual((self.easel.wishes[-1]["makes"], self.easel.wishes[-1]["seconds"], js("document.querySelector('footer textarea').value")), ("video", 2, ""))
        shot("v4.png")
        js("document.querySelector('.tile.later button').click()")
        wait("!document.querySelector('.tile.later')")
        self.assertEqual(result.errors, [])

    def test_pictures_from_the_phone(self):
        painter = config.PICTURE_MODELS[next(iter(config.PICTURE_MODELS))]
        for patch in (mock.patch.object(type(painter), "ready", lambda m: True), mock.patch.object(config, "PICTURE_MODELS", {"p": painter})):
            patch.start()
            self.addCleanup(patch.stop)
        link, result = self.ready(), PageResult()

        class Site:
            origin = self.server
        browser = _Browser(self.server, (390, 780))
        self.addCleanup(browser.close)
        tab = _Tab(browser, result, Site)
        tab.call("Emulation.setDeviceMetricsOverride", width=390, height=780, deviceScaleFactor=2, mobile=True)
        js = lambda code: tab.evaluate(code, 20)

        def wait(code, seconds=30):
            end = time.monotonic() + seconds
            while time.monotonic() < end and not js(code):
                tab.pump(0.1)
            self.assertTrue(js(code), code)

        def shot(name):
            if os.environ.get("PHONE_SHOT"):
                tab.pump(0.5)
                tab.screenshot(Path(os.environ["PHONE_SHOT"]) / name)
        tab.open(link)
        wait("document.querySelectorAll('.tabs button').length === 3")
        self.assertTrue(js("document.querySelector('.work').hidden"))
        self.jobs = [{"key": "a", "to": "agent", "title": "Snake", "status": "Working", "part": 0.4, "state": "running"}, {"key": "b", "to": "models", "title": "Testing a model", "status": "Reading", "part": None, "state": "running"}]
        wait("document.querySelectorAll('.work b').length === 2")
        shot("p1.png")
        js("document.querySelectorAll('.tabs button')[1].click()")
        wait("document.querySelector('.tile img')?.naturalWidth === 420")
        js("(() => { const i = document.querySelector('footer textarea'); i.value = 'A blue door by the sea'; i.dispatchEvent(new Event('input')); document.querySelector('footer .main').click(); })()")
        wait("document.querySelector('.making .busy')?.textContent.endsWith('%')")
        js("window.first = document.querySelector('.tile img')")
        shot("p2.png")
        wait("document.querySelectorAll('.tile img').length === 2 && !document.querySelector('.making')")
        self.assertEqual(js("[window.first.isConnected, document.querySelector('footer textarea').value, document.documentElement.scrollWidth]"), [True, "", 390])
        js("document.querySelector('.tile').click()")
        wait("document.querySelector('.viewer img').naturalWidth > 1000 && !document.querySelector('.viewer .main').disabled")
        shot("p3.png")
        js("[...document.querySelectorAll('.viewer button')].find((b) => b.textContent === 'Use its words').click()")
        self.assertEqual(js("[document.querySelectorAll('.viewer').length, document.querySelector('footer textarea').value]"), [0, "A blue door by the sea"])
        js("document.querySelectorAll('.tabs button')[0].click()")
        wait("document.querySelectorAll('.talks button').length === 1 && document.querySelector('footer').hidden")
        self.assertEqual([e for e in result.errors if "favicon" not in e], [])

    def on_a_phone(self, link):
        """A tab like a phone: (js, wait, shot, what went wrong)."""
        class Site:
            origin = self.server
        result, browser = PageResult(), _Browser(self.server, (390, 780))
        self.addCleanup(browser.close)
        tab = _Tab(browser, result, Site)
        tab.call("Emulation.setDeviceMetricsOverride", width=390, height=780, deviceScaleFactor=2, mobile=True)
        tab.call("Emulation.setTouchEmulationEnabled", enabled=True)
        js = lambda code: tab.evaluate(code, 20)

        def wait(code, seconds=30):
            end = time.monotonic() + seconds
            while time.monotonic() < end and not js(f"Boolean({code})"):
                tab.pump(0.1)
            self.assertTrue(js(f"Boolean({code})"), (code, js("document.body.innerText")[:800], result.errors))

        def shot(name):
            if os.environ.get("PHONE_SHOT"):
                tab.pump(0.6)
                tab.screenshot(Path(os.environ["PHONE_SHOT"]) / f"{name}.png")
        tab.open(link)
        return js, wait, shot, result, tab

    FAR = "Math.round(Math.max(innerWidth, ...[...document.querySelectorAll('header *, main .chat *, footer *, nav *')].filter((e) => !e.closest('.map-view, .kinds, pre, table, svg')).map((e) => e.getBoundingClientRect().right)))"

    def test_the_tools_on_the_phone(self):
        page = "<!doctype html><html><head><title>Little page</title></head><body style='font:22px sans-serif'><button onclick='this.textContent=1+1'>Add</button><p id=k></p><script>try { k.textContent = parent.localStorage.length } catch (e) { k.textContent = 'locked' } document.querySelector('button').click(); alert([document.title, k.textContent, document.querySelector('button').textContent].join())</script>" + "<!-- " + "x" * 400 + " --></body></html>"
        chat = self.talk.add("Tools", [("you", "Everything"), ("model", "Here you are.\n\n```recipe\ntitle: Lemon pasta\nserves: 2\ntime: 15 min\ningredient: 200 g | spaghetti\ningredient: 1 | lemon\nstep: 9 | Boil the spaghetti in salted water.\nstep: - | Stir in the lemon juice.\n```"),
            ("model", "```quiz\ntitle: Planets\nq: Which planet is the largest?\nright: Jupiter\nwrong: Mars\nwhy: It is bigger than all the others.\n```"),
            ("model", "```sums\ntitle: Road trip\ndistance = 640 | km\nuse per 100 km = 7.5 | litres\nprice = 1.9 | $\nfuel cost = distance / 100 * use per 100 km * price | $\n```\n\n```checklist\ntitle: Camping\n## Kitchen\n[ ] Stove | with a full gas bottle\n[ ] Matches\n```"),
            ("model", "```chart\ntitle: Rain\ntype: bar\nunit: mm\nlabels: Jan, Feb, Mar\nSydney: 90, 131, 120\nPerth: 17, 14, 16\n```\n\n```cards\ntitle: French\nle chat | the cat\nle chien | the dog\n```"),
            ("model", f"```html\n{page}\n```\n\n```python\nprint(6 * 7)\n```\n\n```map\ntitle: A day in Paris\nplace: Louvre Museum, Paris, France | art, go early\n```")])
        self.talk.all[chat]["entries"][1]["search"] = {"words": ["lemon pasta"], "sources": [{"title": "A page", "address": "https://example.org/a"}], "problem": ""}
        self.talk.all[chat]["updated"] += 9
        style = json.dumps({"version": 8, "sources": {}, "layers": [{"id": "background", "type": "background", "paint": {"background-color": "#000"}}]}).encode()
        for patch in (mock.patch.object(extras, "run_python", lambda code, live=None: {"output": "42", "good": True, "seconds": 0.1, "stopped": ""}), mock.patch.object(config, "DATA_DIR", self.box),
                      mock.patch.object(maps, "find", lambda places: [{"lat": 48.86, "lon": 2.33, "address": "Paris, France", "box": None}]), mock.patch.object(maps, "_get", lambda address, seconds=20: (style, "application/json"))):
            patch.start()
            self.addCleanup(patch.stop)
        js, wait, shot, result, tab = self.on_a_phone(self.ready())
        open_ = "[...document.querySelectorAll('.talks button')].find((b) => b.textContent.startsWith('Tools')).click()"
        wait("document.querySelectorAll('.talks button').length === 2")
        js(open_)
        wait("document.querySelectorAll('.tool-card').length === 7 && document.querySelector('.maplibregl-canvas') && document.querySelector('.map-said').hidden")
        self.assertEqual(js(self.FAR), 390)
        see = lambda what, name: (js(f"document.querySelector('{what}').scrollIntoView({{block: 'start'}})"), shot(name))
        for what, name in ((".tool-recipe", "t1"), (".tool-quiz", "t2"), (".tool-list", "t3"), (".tool-chart", "t4"), (".tool-map", "t6")):
            see(what, name)
        # numbers, a tick and an answer stay while the chat changes
        js("(() => { const i = document.querySelector('.tool-sums input'); i.value = 1000; i.dispatchEvent(new Event('input')); document.querySelector('.todo input').click(); window.map = document.querySelector('.maplibregl-canvas'); })()")
        self.talk.tell({"type": "talk", "id": chat, "changed": True})
        tab.pump(0.6)
        self.assertEqual(js("[document.querySelector('.tool-sums .out b').textContent, document.querySelector('.todo input').checked, window.map.isConnected]"), ["$142.50", True, True])
        # a program runs on the PC
        js("document.querySelector('.run button').click()")
        wait("document.querySelector('.ran pre')?.textContent === '42'")
        # a page in its locked frame
        js("document.querySelector('.sheet-card').click()")
        wait("document.querySelector('.page-place iframe')")
        tab.pump(1.2)
        shot("t5")
        self.assertEqual(js("(() => { try { return document.querySelector('.page-place iframe').contentWindow.document.title; } catch (e) { return e.name; } })()"), "SecurityError")
        wait("document.getElementById('toasts').textContent.includes('Little page,locked,2')")      # what the page itself says: it runs, and gets at nothing of this one
        js("document.querySelector('.page-viewer [aria-label=Close]').click()")
        # cooking, with a timer
        js("document.querySelector('.cook-start').click()")
        wait("!document.querySelector('.cook').hidden")
        shot("t7")
        js("document.querySelector('.cook-arrow.next').click()")
        js("document.querySelector('.cook .timer').click()")
        wait("document.querySelector('#timers .running b').textContent.startsWith('8:5')")
        self.assertTrue(self.until(lambda: any(line.timers for line in self.phone.lines.values())))
        shot("t8")
        js("document.querySelector('.cook header button').click()")
        # the switches
        js("document.querySelector('.box .think').click()")
        self.assertEqual(js("document.querySelectorAll('.flip').length"), 9)
        js("[...document.querySelectorAll('.flip')].filter((b) => /^(Search|Maps|Recipes)/.test(b.textContent)).forEach((b) => b.click())")
        wait("document.querySelectorAll('dialog.sheet').length === 2")      # once: Search is not private
        self.assertIn("Search is not private", js("document.querySelector('[aria-label=\"Just so you know\"]').textContent"))
        shot("t9note")
        js("document.querySelector('[aria-label=\"Just so you know\"] .main').click()")
        js("[...document.querySelectorAll('.flip')].filter((b) => /^(Maps|Recipes)/.test(b.textContent) && b.getAttribute('aria-checked') === 'false').forEach((b) => b.click())")
        shot("t9")
        js("document.querySelector('.sheet [aria-label=Close]').click()")
        # a quiz sends its result by itself
        js("[...document.querySelectorAll('.answers button')].find((b) => b.textContent === 'Jupiter').click()")
        js("[...document.querySelectorAll('.tool-quiz button')].find((b) => /Submit/.test(b.textContent)).click()")
        wait("document.querySelector('.result-card')")
        self.assertEqual(self.talk.wanted, (True, ["recipes", "maps"]))
        self.assertIn("1 of 1 right", next(e["text"] for e in self.talk.all[chat]["entries"][6:] if e["who"] == "you"))
        self.talk.halted = True
        # what is searched is off again in the next chat, the tools stay on
        js("document.querySelector('[aria-label=\"All chats\"]').click()")
        js("document.querySelector('[aria-label=\"New chat\"]').click()")
        self.assertEqual(js("document.querySelector('.box .think').getAttribute('aria-label')"), "Tools, 2 on")
        self.assertEqual([e for e in result.errors if "favicon" not in e], [])

    def test_a_hello_that_got_lost(self):
        """The line to the PC may be just being made anew when the phone says hello, and the server says "the PC is there" all the time. The phone says it again until the PC answers."""
        real, lost = Meeting.hand_on, []

        def hand_on(this, room, role, data):
            if role == "phone" and not lost:
                return lost.append(data)
            real(this, room, role, data)
        with mock.patch.object(Meeting, "hand_on", hand_on):
            js, wait, _, result, _ = self.on_a_phone(self.ready())
            wait("document.querySelector('.where').textContent === 'Your PC' && document.querySelectorAll('.talks button').length === 1", 12)
        self.assertEqual(len(lost), 1)
        self.assertEqual(result.errors, [])

    def test_sending_again_after_no_answer_does_not_send_twice(self):
        from harness.phone import Line
        real, lost = Line.say, []

        def say(line, what, **more):
            if what == "sent" and not lost:
                return lost.append(more["key"])
            real(line, what, **more)
        js, wait, _, result, _ = self.on_a_phone(self.ready())
        wait("document.querySelectorAll('.talks button').length === 1", 12)
        chats = len(self.talk.all)
        js("document.querySelector('[aria-label=\"New chat\"]').click()")
        press = "document.querySelector('.box .main').click()"
        with mock.patch.object(Line, "say", say):
            js("(() => { const i = document.querySelector('textarea'); i.value = 'Only once'; i.dispatchEvent(new Event('input')); })()")
            js(press)
            wait("document.body.innerText.includes('Your words are still here')", 20)
            self.assertEqual(js("document.querySelector('textarea').value"), "Only once")
            js(press)
            wait("document.querySelector('.mine')?.textContent === 'Only once' && document.querySelector('textarea').value === ''")
        self.assertEqual((len(lost), len(self.talk.all)), (1, chats + 1))
        self.assertEqual([e["text"] for e in self.talk.open["entries"] if e["who"] == "you"], ["Only once"])
        self.assertEqual(result.errors, [])

    def test_an_older_curlicue_on_the_pc(self):
        """The page is new for everybody at once, and their PCs are not. What the PC does not know is not offered."""
        old = Phone._state
        with mock.patch.object(Phone, "_state", lambda phone: {k: v for k, v in old(phone).items() if k != "tools"}):
            js, wait, _, result, _ = self.on_a_phone(self.ready())
            wait("document.querySelectorAll('.talks button').length === 1")
            js("document.querySelector('.talks button').click()")
            wait("document.querySelector('.prose strong')")
            self.assertTrue(js("document.querySelector('.box .think').hidden"))
            self.assertEqual(result.errors, [])

    def test_getting_in_and_the_pin(self):
        """The whole way: the code, the yes at the PC, a key of its own, a PIN, a face, and a page that is opened again."""
        self.server = self.server.replace("127.0.0.1", "localhost")      # only there, and on https, a browser makes such keys
        self.phone.close()
        self.phone = self.talk_to(self.talk)
        self.strict = True
        link, result = self.ready(), PageResult()

        class Site:
            origin = self.server
        start, port = pages.Unseen, self.house.server_port          # the hidden browser knows only 127.0.0.1. Here it may also find the same place under this name
        with mock.patch.object(pages, "Unseen", lambda args, *more: start([a.replace(f";127.0.0.1:{port}", f";localhost:{port}").replace("MAP * ~NOTFOUND", "MAP localhost 127.0.0.1, MAP * ~NOTFOUND") for a in args], *more)):
            browser = pages._Browser(self.server, (390, 780))      # a real one: it starts with other words
        tab = _Tab(browser, result, Site)
        text = lambda: tab.evaluate("document.body.innerText", 20)

        def wait(code):
            end = time.monotonic() + 30
            while time.monotonic() < end and not tab.evaluate(f"Boolean({code})", 20):
                tab.pump(0.05)
            self.assertTrue(tab.evaluate(f"Boolean({code})", 20), (code, text(), result.errors))

        def reload():                                            # the old page stays for a moment, and what is waited for next stood there already
            tab.evaluate("window.old = true, location.reload()", 20)
            wait("!window.old && document.body")

        def press(name, where="document"):
            tab.evaluate(f"[...{where}.querySelectorAll('button')].find((b) => b.textContent.includes({json.dumps(name)}) || b.getAttribute('aria-label') === {json.dumps(name)}).click()", 20)

        def shot(name):
            if folder := os.environ.get("PHONE_SHOT"):
                tab.pump(0.4)
                tab.screenshot(Path(folder) / f"{name}.png")
        put = lambda label, words: tab.evaluate(f"document.querySelector('[aria-label={json.dumps(label)}]').value = {json.dumps(words)}", 20)
        says = lambda words: wait(f"document.body.innerText.includes({json.dumps(words)})")
        try:
            tab.call("Emulation.setDeviceMetricsOverride", width=390, height=780, deviceScaleFactor=2, mobile=True)
            tab.call("WebAuthn.enable")
            maker = tab.call("WebAuthn.addVirtualAuthenticator", options={"protocol": "ctap2", "transport": "internal", "hasUserVerification": True, "isUserVerified": True, "automaticPresenceSimulation": True})["authenticatorId"]
            tab.open(link)
            says("Almost in")
            shot("knock")
            self.assertEqual([a["name"] for a in self.phone.view()["asking"]], ["Browser"])
            self.phone.let_in()
            wait("document.querySelectorAll('.talks button').length === 1")
            self.assertEqual(tab.evaluate("[location.hash, localStorage.getItem('key').length]", 20), ["", 43], "the key is out of sight")
            self.assertNotEqual(tab.evaluate("localStorage.getItem('key')", 20), link.split("#k=")[1])
            reload()
            wait("document.querySelectorAll('.talks button').length === 1")
            # a PIN
            press("This phone")
            press("PIN")
            put("New PIN, 4 to 12 digits", "2580")
            put("The new PIN once more", "2581")
            press("Use this PIN")
            says("The two are not the same")
            shot("pin-new")
            put("The new PIN once more", "2580")
            press("Use this PIN")
            wait("[...document.querySelectorAll('.flip')].some((b) => b.textContent.startsWith('PIN') && b.getAttribute('aria-checked') === 'true')")
            self.assertEqual(self.phone.view()["list"][0]["pin"], True)
            wait("[...document.querySelectorAll('.flip')].some((b) => b.textContent.startsWith('Fingerprint'))")
            shot("pin-set")
            reload()
            says("Locked")
            self.assertNotIn("Dinner", text())
            shot("pin")
            put("PIN", "1111")
            press("Open")
            says("9 tries left")
            put("PIN", "2580")
            press("Open")
            wait("document.querySelectorAll('.talks button').length === 1")
            # a face
            press("This phone")
            press("Fingerprint or face")
            self.assertTrue(self.until(lambda: self.phone.saved["phones"][0].get("face"), 10), (text(), result.errors))
            wait("[...document.querySelectorAll('.flip')].some((b) => b.textContent.startsWith('Fingerprint') && b.getAttribute('aria-checked') === 'true')")
            reload()
            wait("[...document.querySelectorAll('.middle button')].some((b) => b.textContent.startsWith('Use') && !b.hidden)")
            shot("pin-face")
            press("Use Fingerprint or face")
            wait("document.querySelectorAll('.talks button').length === 1")
            # somebody else's finger
            tab.call("WebAuthn.setUserVerified", authenticatorId=maker, isUserVerified=False)
            reload()
            wait("[...document.querySelectorAll('.middle button')].some((b) => b.textContent.startsWith('Use') && !b.hidden)")
            press("Use Fingerprint or face")
            says("Type your PIN")
            self.assertNotIn("Dinner", text())
            put("PIN", "2580")
            press("Open")
            wait("document.querySelectorAll('.talks button').length === 1")
            # and off again
            press("This phone")
            press("PIN")
            put("Your PIN now", "2580")
            press("Switch it off")
            self.assertTrue(self.until(lambda: not {"pin", "face"} & set(self.phone.saved["phones"][0])))
            reload()
            wait("document.querySelectorAll('.talks button').length === 1")
            self.phone.remove(self.phone.view()["list"][0]["sign"])
            says("This phone was removed")
            self.assertEqual(result.errors, [])
        finally:
            browser.close()

    def test_an_iphone_keeps_the_address_for_its_home_screen(self):
        link, result = self.ready(), PageResult()

        class Site:
            origin = self.server
        browser = _Browser(self.server, (390, 780))
        tab = _Tab(browser, result, Site)
        try:
            tab.call("Emulation.setUserAgentOverride", userAgent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1")
            tab.open(link)
            self.assertTrue(self.until(lambda: tab.pump(0.05) or tab.evaluate("document.querySelectorAll('.talks button').length === 1", 20), 12))
            key = self.phone.saved["phones"][0]["key"]
            self.assertEqual((tab.evaluate("location.hash", 20), self.phone.view()["list"][0]["name"]), (f"#k={key}", "iPhone"))
            self.assertNotIn(key, link)
            tab.evaluate("window.old = true, localStorage.clear(), location.reload()", 20)      # the home screen has a memory of its own, and only the address
            self.assertTrue(self.until(lambda: tab.pump(0.05) or tab.evaluate("!window.old && document.querySelectorAll('.talks button').length === 1", 20), 12))
        finally:
            browser.close()

    def test_the_page_in_the_settings_lets_it_in(self):
        """The window itself: the code is there while its page is open, somebody knocks, and a click lets it in."""
        if "harness-data" in str(config.DATA_DIR):                # the whole app starts here, so it gets a place of its own, far from the chats of whoever runs this
            env = {**os.environ, "PYTHONPATH": str(config.PROJECT_DIR), "PYTHONIOENCODING": "utf-8", "CURLICUE_DATA": str(self.box / "data"), "CURLICUE_MACHINE": str(self.box / "machine.toml")}
            done = subprocess.run([sys.executable, "-m", "unittest", f"tests.test_phone.{self.id().split('.', 2)[2]}"], cwd=config.PROJECT_DIR, env=env, capture_output=True, text=True, encoding="utf-8", timeout=90)
            return self.assertEqual(done.returncode, 0, done.stderr[-3000:])
        from main import Harness
        harness, result = Harness(self.box / "app.db", port=0), PageResult()
        harness.start()
        self.addCleanup(harness.stop)
        centre = harness.centre
        centre.phone.server = self.server
        self.strict, self.phone = True, centre.phone
        centre.phone.switch(True)
        address = f"http://{centre.address}"

        class Site:
            origin = address
        browser = _Browser(address, (1200, 860))
        tab = _Tab(browser, result, Site)

        def wait(code):
            self.assertTrue(self.until(lambda: tab.pump(0.05) or tab.evaluate(f"Boolean({code})", 20), 12), (code, tab.evaluate("document.querySelector('.sheet')?.innerText", 20), result.errors, centre.phone.view()))

        def shot(name):
            if folder := os.environ.get("PHONE_SHOT"):
                tab.pump(0.4)
                tab.screenshot(Path(folder) / f"{name}.png")
        press = lambda name: tab.evaluate(f"[...document.querySelectorAll('.sheet button')].find((b) => b.textContent.trim() === {json.dumps(name)}).click()", 20)
        try:
            tab.open(centre.launch_address())
            tab.pump(1)
            tab.evaluate("import('/js/phone.js').then((m) => m.phoneSheet())", 20)
            wait("document.querySelector('.phone-code .qr')")
            self.assertTrue(centre.phone.view()["link"])
            self.assertTrue(self.until(lambda: any(line.state == "ready" for line in centre.phone.lines.values())))
            shot("window-code")
            p = Pocket(self.server, centre.phone.view()["link"])
            self.addCleanup(p.wire.close)
            p.say("hello", device="iPhone")
            wait("document.querySelector('.phone-knock')?.textContent.includes('iPhone wants to come in')")
            shot("window-knock")
            press("No")
            self.assertTrue(p.hear("removed"))
            wait("!document.querySelector('.phone-knock')")
            self.assertTrue(self.until(lambda: (line := centre.phone.lines.get(centre.phone.saved["key"])) and line.state == "ready"))
            q = Pocket(self.server, centre.phone.view()["link"])
            self.addCleanup(q.wire.close)
            q.say("hello", device="iPhone")
            wait("document.querySelector('.phone-knock')")
            press("Let it in")
            self.assertTrue(q.hear("moved"))
            wait("document.querySelector('.phone-list')?.textContent.includes('iPhone')")
            wait("document.body.innerText.includes('iPhone is in. It can read your chats')")
            shot("window-in")
            tab.evaluate("document.querySelector('.sheet [aria-label=Close]').click()", 20)
            self.assertTrue(self.until(lambda: not centre.phone.view()["link"]), "the code ends with its page")
            self.assertEqual(result.errors, [])
        finally:
            browser.close()

    def test_no_toy_is_cut_off_at_the_sides(self):
        """An upright phone is narrow: words have to end before the edge, and things that are one whole have to be seen whole."""
        look = """(async () => {
          const { TOYS } = await import('./js/toys.js'), bad = [], WHOLE = ['oval', 'rings', 'pendulums', 'spiro', 'chaos', 'cube', 'tetris', 'gears', 'curldle', 'poker', 'lastleaf'], real = CanvasRenderingContext2D.prototype.fillText; let now = '';
          CanvasRenderingContext2D.prototype.fillText = function (text, x, y, ...most) {
            const m = this.getTransform(), wide = this.measureText(text).width, from = m.a * (x - (this.textAlign === 'center' ? wide / 2 : this.textAlign === 'right' ? wide : 0)) + m.e;
            if (this.canvas.id === 'stage' && this.globalAlpha > 0.15 && String(text).trim().length > 1 && Math.abs(m.b) < 0.01 && (from < -2 || from + wide * m.a > this.canvas.width + 2)) bad.push(`${now}: ${text}`); return real.call(this, text, x, y, ...most); };
          try { for (const [w, tall] of [[360, 480], [390, 675]]) for (const name of Object.keys(TOYS)) {
            if (name === 'hole' || name === 'airport') continue;                     // there names drive and fly out of the picture
            now = `${name} ${w}`; const canvas = document.createElement('canvas'), pen = canvas.getContext('2d', { willReadFrequently: true }); canvas.id = 'stage'; canvas.width = w; canvas.height = tall; pen.translate(w / 2, tall / 2);
            const toy = TOYS[name].make(w, tall); for (let k = 0; k < (name === 'cube' ? 60 : 8); k++) { pen.clearRect(-w / 2, -tall / 2, w, tall); pen.save(); toy.frame(pen, 0.04, { time: k * 40, shape: 0, mouse: null }); pen.restore();
              if (WHOLE.includes(name)) for (const x of [0, w - 1]) { const dots = pen.getImageData(x, 0, 1, tall).data; if (dots.some((v, i) => i % 4 === 3 && v > 90)) { bad.push(`${now}: cut at ${x ? 'the right' : 'the left'}`); k = 99; break; } } }
          } } finally { CanvasRenderingContext2D.prototype.fillText = real; } return [Object.keys(TOYS).length, ...new Set(bad)]; })()"""
        result = PageResult()

        class Site:
            origin = self.server
        browser = _Browser(self.server, (390, 780))
        try:
            tab = _Tab(browser, result, Site)
            tab.open(self.ready())
            found = tab.call("Runtime.evaluate", expression=look, awaitPromise=True, returnByValue=True, timeout=60)["result"]["value"]
            self.assertGreater(found[0], 100)
            self.assertEqual(found[1:], [])
        finally:
            browser.close()

    def test_the_toys_and_their_switch(self):
        js, wait, shot, result, tab = self.on_a_phone(self.ready())
        wait("document.querySelectorAll('.tabs button').length === 2 || document.querySelectorAll('.tabs button').length === 3")
        loaded = "performance.getEntriesByType('resource').filter((r) => /toys\\.js/.test(r.name)).length"
        self.assertEqual(js(loaded), 0)
        shot("y0")
        toys = "[...document.querySelectorAll('.tabs button')].find((b) => b.textContent === 'Toys')"
        js(f"{toys}.click()")
        wait("document.querySelectorAll('.shelf button').length > 90")
        self.assertEqual(js("Math.round(Math.max(...[...document.querySelectorAll('.shelf button')].map((e) => e.getBoundingClientRect().right))) <= 390"), True)
        shot("y1")
        painted = "(() => { const c = document.querySelector('.play canvas'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 400) n += d[i] > 0; return n > 20; })()"
        for name in ("Tetris", "Acorn run", "Endless fractal", "Pinball"):
            js(f"[...document.querySelectorAll('.shelf button')].find((b) => b.textContent === '{name}').click()")
            wait(painted)
            pads = {"Tetris": 4, "Acorn run": 3, "Endless fractal": 1}.get(name, 0)
            self.assertEqual(js("[document.querySelectorAll('.pad button').length, /click|mouse/i.test(document.querySelector('.play').textContent)]"), [pads, False], name)
            if pads:
                js("(() => { const b = document.querySelectorAll('.pad button'), go = (kind) => b[b.length - 1].dispatchEvent(new PointerEvent(kind, { pointerId: 1, bubbles: true })); try { go('pointerdown'); } finally { go('pointerup'); } })()")
            shot(f"y-{name.split()[-1]}")
            js("document.querySelector('.play [aria-label=Close]').click()")
        # they also work while the PC is off
        self.phone.switch(False)
        wait("document.querySelector('.where').textContent === 'PC is off'")
        self.assertGreater(js("document.querySelectorAll('.shelf button').length"), 90)
        # off: no section, and nothing is fetched the next time
        js("document.querySelector('[aria-label=\"This phone\"]').click()")
        shot("y2")
        js("[...document.querySelectorAll('.flip')].find((b) => b.textContent.startsWith('Toys')).click()")
        self.assertEqual(js(f"[Boolean({toys}), document.querySelectorAll('.shelf').length, localStorage.getItem('toys')]"), [False, 0, "0"])
        self.phone.switch(True)
        js("location.reload()")
        tab.pump(1)
        wait("document.querySelectorAll('.talks button').length === 1")
        self.assertEqual(js(f"[Boolean({toys}), {loaded}]"), [False, 0])
        self.assertEqual([e for e in result.errors if "favicon" not in e and "pointer" not in e], [])

    def test_the_code_in_the_settings(self):
        """The square holds the link: three corners, the right size, and the same for the same words."""
        result = PageResult()

        class Site:
            origin = self.server
        (self.site / "js" / "qr.js").write_text((config.PROJECT_DIR / "ui" / "js" / "qr.js").read_text("utf-8"), "utf-8")
        browser = _Browser(self.server, (390, 780))
        tab = _Tab(browser, result, Site)
        try:
            tab.open(self.server)
            tab.pump(0.5)
            found = json.loads(tab.evaluate("import('/js/qr.js').then(({ squares }) => { const g = squares('https://example.org/#k=' + 'A'.repeat(43)), N = g.length, corner = (x, y) => [0, 1, 2, 3, 4, 5, 6].map((i) => [g[y + i][x + 3], g[y + 3][x + i]].map(Number).join('')).join(''); return JSON.stringify([N, corner(0, 0), corner(N - 7, 0), corner(0, N - 7), squares('a').length, g.map((r) => r.map(Number).join('')).join('')]); })", 20))
            self.assertEqual((found[0], found[1], found[2], found[3], found[4]), (37, "11001111110011", "11001111110011", "11001111110011", 21))
            self.assertEqual(hashlib.sha256(found[5].encode()).hexdigest()[:16], CODE)      # MEASURED: an independent reader read 424 of 424 codes made like this one
        finally:
            browser.close()


CODE = "4116ad39b45e78ca"

if __name__ == "__main__":
    unittest.main()
