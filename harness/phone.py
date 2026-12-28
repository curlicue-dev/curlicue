"""Chat and make pictures from the phone, with the models of this PC.

Off until somebody switches it on. Then this PC keeps a connection to a small server (cloud/worker.js), and a phone that has the link
connects to the same place. Everything between them is locked with a key that is only in the link (lock.py): the server passes it on, and
cannot read it. A phone can do exactly what stands in ACTIONS below, and nothing else: never Computer, Code, files, tools, settings or
models. Chats of private mode, and those that are marked "only on this PC", are not shown there."""
import base64
import ctypes
import json
import os
import secrets
import threading
import time

import config
from harness import lock, monitor, shrink, wire
from harness.files import CommandError
from harness.room import pictures_of

FILE = config.DATA_DIR / "phone.json"
NAME, LOOK, PING, POWER = "curlicue.v1", 0.2, 45, 5      # seconds: how often changes go out, when a silent line is asked, and how often the power is looked at
LONGEST = 700_000                       # letters of one message. Longer chats go without their beginning
WAITS = (2, 4, 8, 15, 30, 60)
MOST_TEXT = 40_000
MOST_PICTURE = 900_000                  # letters of all pictures of one message: the server passes on a million bytes at most. The phone makes them smaller first


def _stay_awake(on):
    """Tells Windows whether this PC may go to sleep by itself. It counts for the thread that says it, and ends with that. The screen may go dark all the same."""
    ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint32(0x80000001 if on else 0x80000000))


def _sent(data, side):
    """A picture as the phone gets it: a JPG that is no bigger than its screen."""
    return "data:image/jpeg;base64," + base64.b64encode(shrink.jpg(data, side)).decode()


def _entry(e):
    """What the phone shows of a message."""
    return {"who": e["who"], "text": e.get("text", ""), **({"model": e["model"]} if e.get("model") else {}), **({"note": e["note"]} if e.get("note") else {}),
            **({"pictures": n} if (n := len(pictures_of(e))) else {}), **({"files": [f["name"] for f in e["files"]]} if e.get("files") else {}), **({"summary": True} if e.get("summary") else {})}


class Phone:
    ACTIONS = ("hello", "open", "send", "again", "stop", "look", "pictures", "make", "halt", "see")

    def __init__(self, talk, tell=lambda message: None, server=None, file=None, easel=None, work=lambda: []):
        self.work, self.told = work, None                    # what runs in all sections, and what of it the phones were told
        self.easel, self.gallery = easel, set()              # gallery: the phones that look at the pictures
        self.talk, self.tell, self.server, self.file = talk, tell, server or config.PHONE_SERVER, file or FILE
        self.lock, self.wake, self.closing = threading.RLock(), threading.Event(), threading.Event()
        self.boot, self.wire, self.thread = secrets.token_hex(8), None, None
        self.state, self.phones = "off", 0
        self.counted, self.number = {}, 0                    # the last number of each phone: a message that comes twice is refused
        self.watched, self.sent, self.dirty = {}, (None, 0), set()
        self.saved = self._read()

    # ------------------------------------------------------------ on, off, and the link
    def _read(self):
        try:
            found = json.loads(self.file.read_text("utf-8"))
            return {"on": bool(found["on"]), "key": found["key"], "awake": bool(found.get("awake"))} if len(lock.from_letters(found["key"])) == 32 else {"on": False, "key": ""}
        except (OSError, ValueError, KeyError, TypeError):
            return {"on": False, "key": ""}

    def _keep(self, **new):
        self.saved = {**self.saved, **new}
        fresh = self.file.with_suffix(".new")
        fresh.write_text(json.dumps(self.saved), "utf-8")
        fresh.replace(self.file)

    def view(self):
        """For the window on this PC only: the link opens the chats."""
        return {"possible": bool(self.server), "on": self.saved["on"], "state": self.state, "phones": self.phones, "awake": bool(self.saved.get("awake")), "link": f"{self.server}/#k={self.saved['key']}" if self.saved["on"] else ""}

    def switch(self, on):
        if on and not self.server:
            raise CommandError("There is no server for this yet.")
        with self.lock:
            self._keep(on=bool(on), key=self.saved["key"] or lock.letters(os.urandom(32)))
        self._hang_up()
        self.watch()

    def keep_awake(self, on):
        """Whether this PC stays awake while the phone may come. Never on its battery."""
        with self.lock:
            self._keep(awake=bool(on))

    def fresh_link(self):
        """A new key and a new room. Every phone that had the old link is out."""
        with self.lock:
            self._keep(key=lock.letters(os.urandom(32)))
            self.watched, self.counted, self.gallery = {}, {}, set()
        self._hang_up()
        self.watch()

    def _hang_up(self):
        with self.lock:
            line, self.wire = self.wire, None
        if line:
            line.close()
        self.wake.set()

    def close(self):
        self.closing.set()
        self._hang_up()

    def watch(self):
        if self.saved["on"] and self.server and not self.closing.is_set() and not (self.thread and self.thread.is_alive()):
            self.thread = threading.Thread(target=self._stay, daemon=True)
            self.thread.start()
        elif not self.saved["on"]:
            self._show("off")

    def _show(self, state, phones=0):
        if (state, phones) != (self.state, self.phones):
            self.state, self.phones = state, phones
            self.tell({"type": "phone", "state": state, "phones": phones})

    # ------------------------------------------------------------ the connection
    def _stay(self):
        tries = 0
        while self.saved["on"] and not self.closing.is_set():
            self.wake.clear()
            key = lock.from_letters(self.saved["key"])
            try:
                self._show("connecting")
                line = wire.Wire(f"{self.server}/live/{lock.part(key, 'curlicue room').hex()[:32]}/pc", (NAME, lock.letters(lock.part(key, "curlicue pass"))))
                with self.lock:
                    if not self.saved["on"] or self.closing.is_set() or lock.from_letters(self.saved["key"]) != key:
                        line.close()
                        continue
                    self.wire, self.out, self.into = line, lock.Lock(lock.part(key, "curlicue from the pc")), lock.Lock(lock.part(key, "curlicue from the phone"))
                tries = 0
                self._show("ready")
                threading.Thread(target=self._pump, args=(line,), daemon=True).start()
                self._listen(line)
            except wire.Refused as error:
                if error.code == 4001:                           # another copy of the app has this link now, for example after an update
                    self._show("elsewhere")
                    self.wake.wait(120)
                    continue
            except OSError:
                pass
            finally:
                with self.lock:
                    line, self.wire = self.wire, None
                if line:
                    line.close()
            if self.saved["on"] and not self.closing.is_set():
                self._show("offline")
                self.wake.wait(WAITS[min(tries, len(WAITS) - 1)])
                tries += 1
        self._show("off")

    def _listen(self, line):
        quiet = False
        while self.wire is line:
            try:
                message = line.read(PING)
                quiet = False
            except TimeoutError:
                if quiet:                                        # not even an answer to the ping
                    raise OSError("The line is dead.") from None
                quiet = True
                line.send("ping")
                continue
            if isinstance(message, str):
                if message.startswith("{"):
                    phones = json.loads(message).get("phones", 0)
                    self._show("ready", phones)
                continue
            try:
                d = json.loads(self.into.open(message))
                if not isinstance(d, dict):
                    continue
            except ValueError:                                   # lock.Broken too: not from a phone that has the link
                continue
            self._hear(d)

    def say(self, what, **more):
        with self.lock:
            line = self.wire
            if not line:
                return
            self.number += 1
            data = self.out.close(json.dumps({"t": what, "boot": self.boot, "n": self.number, **more}, ensure_ascii=False).encode())
            try:
                line.send(data)
            except OSError:
                pass

    # ------------------------------------------------------------ what the phone may ask for
    def _hear(self, d):
        phone, number, what = str(d.get("phone", ""))[:32], d.get("n"), d.get("t")
        if what not in self.ACTIONS or not phone or not isinstance(number, int):
            return
        if what != "hello":
            if d.get("boot") != self.boot or number <= self.counted.get(phone, 0):    # recorded and sent again, or from before a restart
                return self.say("state", **self._state())
            self.counted[phone] = number
        try:
            getattr(self, f"_do_{what}")(phone, d)
        except CommandError as error:
            self.say("problem", phone=phone, text=str(error))
        except (KeyError, TypeError, ValueError, OSError):
            self.say("problem", phone=phone, text="That did not work. Try it once more.")

    def _mine(self, name):
        """Only a chat that the phone was shown."""
        name = str(name or "")
        if name and not any(t["id"] == name for t in self._talks()):
            raise CommandError("That chat is not there any more.")
        return name

    def _do_hello(self, phone, d):
        if len(self.counted) > 200:
            self.counted = {}
            self.boot = secrets.token_hex(8)
        self.say("state", **self._state())

    def _do_open(self, phone, d):
        name = self._mine(d.get("id"))
        self.watched[phone] = name
        if name:
            self._send_chat(name)

    def _do_send(self, phone, d):
        text = str(d.get("text", ""))
        if len(text) > MOST_TEXT:
            raise CommandError("That is too long.")
        pictures = [str(p) for p in d.get("pictures") or []]
        if len(pictures) > 3 or sum(map(len, pictures)) > MOST_PICTURE:
            raise CommandError("Those pictures are too big.")
        found = self.talk.send(text, str(d.get("model", "")), self._mine(d.get("id")), bool(d.get("thinking")), images=pictures)
        self.watched[phone] = found["id"]
        self.say("sent", phone=phone, id=found["id"], key=str(d.get("key", ""))[:32])
        self._send_chat(found["id"])

    def _do_look(self, phone, d):
        """One picture of a chat that the phone can see."""
        name, at, number = self._mine(d["id"]), int(d["at"]), int(d.get("number", 0))
        entries = self.talk.view(name)["talk"]["entries"] if name else []
        found = pictures_of(entries[at]) if 0 <= at < len(entries) else []
        if not 0 <= number < len(found):
            raise CommandError("That picture is not there any more.")
        self.say("picture", phone=phone, id=name, at=at, number=number, data=_sent(base64.b64decode(found[number].split(",", 1)[1]), 1280))

    # pictures: made with the same room as in the window, so what is made on the phone is there too
    def _painters(self):
        return [{"key": k, "name": p.name} for k, p in config.PICTURE_MODELS.items() if p.makes != "video" and p.ready()] if self.easel else []

    def _painting(self):
        now = self.easel.now
        return {"working": self.easel.working, "status": self.easel.status or "", "problem": self.easel.problem, "step": now.get("step", 0), "steps": now.get("steps", 0), "prompt": now.get("prompt", "")[:300]}

    def _send_pictures(self):
        rows = [p for p in self.easel.pictures() if not p["name"].endswith(".webm")]
        self.say("pictures", list=[{"name": p["name"], "prompt": str(p.get("prompt", ""))[:600]} for p in rows[:80]], **self._painting())

    def _easel(self):
        if not self.easel:
            raise CommandError("There are no pictures here.")

    def _do_pictures(self, phone, d):
        self._easel()
        self.gallery.add(phone)
        self._send_pictures()

    def _do_make(self, phone, d):
        self._easel()
        if d.get("model") not in [p["key"] for p in self._painters()]:
            raise CommandError("That model is not there any more.")
        self.gallery.add(phone)
        self.easel.make(str(d.get("prompt", "")), d["model"], str(d.get("shape", "square")), 1)

    def _do_halt(self, phone, d):
        self._easel()
        if self.easel.working:
            self.easel.halt()

    def _do_see(self, phone, d):
        self._easel()
        name = str(d["name"])
        if name.endswith(".webm"):
            raise CommandError("Videos can only be seen on your PC.")
        self.say("seen", phone=phone, name=name, big=bool(d.get("big")), data=_sent(self.easel.data(name), 1600 if d.get("big") else 420))

    def _do_again(self, phone, d):
        self.talk.again(self._mine(d["id"]), str(d.get("model", "")), bool(d.get("thinking")))

    def _do_stop(self, phone, d):
        """Only an answer in a chat that the phone can see."""
        now = self.talk.open
        if self.talk.working and now and any(t["id"] == now["id"] for t in self._talks()):
            self.talk.halt()

    # ------------------------------------------------------------ what the phone is shown
    def _talks(self):
        return [t for t in self.talk.list() if not t.get("here")]

    def _state(self):
        return {"talks": [{k: t[k] for k in ("id", "title", "updated", "pinned", "state")} for t in self._talks()[:200]],
                "models": [{**{k: m[k] for k in ("key", "name", "about", "thinks")}, "sees": bool(m["sees"] or self.talk.eye())} for m in self.talk.choices() if m["ready"]], "painters": self._painters(), "work": self._work()}

    def _work(self):
        """What runs and waits, without what is nobody's business: private mode, and chats that stay on this PC."""
        shown = {t["id"] for t in self._talks()}
        rows = [r for r in self.work() if not r.get("private") and not (r["to"] == "chat" and r.get("chat") not in shown)]
        return [{"title": r["title"], "to": r["to"], "status": str(r["status"] or "")[:80], "part": r["part"], "waits": r["state"] == "queued"} for r in rows[:12]]

    def _send_chat(self, name):
        view = self.talk.view(name)
        entries, size, start = [_entry(e) for e in view["talk"]["entries"]], 0, 0
        for n in range(len(entries) - 1, -1, -1):
            size += len(entries[n]["text"]) + 200
            if size > LONGEST and n < len(entries) - 1:
                start = n + 1
                break
        self.say("chat", id=name, title=view["talk"]["title"], entries=entries[start:], cut=start, working=view["working"], status=view.get("status") or "", waiting=[q["text"][:2000] for q in view["queued"]])

    def hear(self, message):
        """Everything that the window is told passes by here. Only notes what changed: the connection has a thread of its own."""
        if message.get("type") == "talk" and self.wire and self.phones:
            self.dirty.add("text" if message.get("text") else "all" if message.get("changed") else "status")
        elif message.get("type") == "easel" and self.easel and self.wire and self.phones and self.gallery:
            self.dirty.add("pictures" if message.get("changed") else "painting")

    def _pump(self, line):
        looked = felt = 0
        held = False
        while self.wire is line and not self.closing.wait(LOOK):
            if time.monotonic() - felt > POWER:
                felt, want = time.monotonic(), bool(self.saved.get("awake")) and monitor.reading()["plugged_in"]
                if want != held:
                    _stay_awake(want)
                    held = want
            if self.phones and time.monotonic() - looked > 2:
                looked = time.monotonic()
                try:
                    if (now := self._work()) != self.told:
                        self.told = now
                        self.say("work", work=now)
                except (CommandError, OSError, KeyError, ValueError):
                    pass
            if not self.dirty:
                continue
            dirty, self.dirty = self.dirty, set()
            try:
                if "pictures" in dirty:
                    self._send_pictures()
                elif "painting" in dirty:
                    self.say("painting", **self._painting())
                if not dirty - {"pictures", "painting"}:
                    continue
                now = self.talk.open
                name = now["id"] if now else ""
                seen = {w for w in self.watched.values() if w}
                if "all" in dirty:
                    self.say("state", **self._state())
                    here = {t["id"] for t in self._talks()}
                    for w in seen & here:
                        self._send_chat(w)
                    self.sent = (name, len(now["entries"][-1].get("text", "")) if now and now["entries"] else 0)
                elif name in seen and now["entries"]:
                    text = now["entries"][-1].get("text", "")
                    at = self.sent[1] if self.sent[0] == name and self.sent[1] <= len(text) else 0
                    self.say("live", id=name, at=at, text=text[at:], status="" if text else self.talk.status or "")
                    self.sent = (name, len(text))
            except (CommandError, OSError, KeyError, IndexError, ValueError):
                continue
