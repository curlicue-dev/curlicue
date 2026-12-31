"""Chat and make pictures from the phone, with the models of this PC.

Off until somebody switches it on. Then this PC keeps a connection to a small server (cloud/worker.js), and a phone that has the link
connects to the same place. Everything between them is locked with a key that is only in the link (lock.py): the server passes it on, and
cannot read it. A phone can do exactly what stands in ACTIONS below, and nothing else: never Agent, Computer, Code, files of this PC, connectors,
settings or models. Of the tools it has those of Chat (extras.py), and it can run only a program that a model wrote in a chat it can see. Each phone has a key and a line of its own: the code in the settings is good for one phone, and changes as soon as that is in. So one
phone can be removed, and the others stay. Chats of private mode, and those that are marked "only on this PC", are not shown there."""
import base64
import binascii
import ctypes
import json
import os
import re
import secrets
import threading
import time

import config
from harness import documents, extras, lock, maps, monitor, push, shrink, wire
from harness.files import CommandError
from harness.room import pictures_of

FILE = config.DATA_DIR / "phone.json"
NAME, LOOK, PING, POWER = "curlicue.v1", 0.2, 45, 5      # seconds: how often changes go out, when a silent line is asked, and how often the power is looked at
MOST_PHONES = 6
LONGEST = 700_000                       # letters of one message. Longer chats go without their beginning
WAITS = (2, 4, 8, 15, 30, 60)
MOST_TEXT = 40_000
MOST_PIECE = 700_000                    # bytes of a piece of a map: written as letters it is a third longer
MOST_AT_ONCE, MOST_WAITING = 8, 120     # what takes longer, such as pieces of a map: how many at the same time, and how many may stand in line
MOST_TIMERS, LONGEST_TIMER = 20, 24 * 3600
MOST_FILES = 900_000                    # bytes of all files of one message, for the same reason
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
            **({"pictures": n} if (n := len(pictures_of(e))) else {}), **({"files": [f["name"] for f in e["files"]]} if e.get("files") else {}), **({"summary": True} if e.get("summary") else {}), **({"read": e["read"]} if e.get("read") else {}),
            **({"search": {"words": s["words"], "sources": s["sources"][:12], "problem": s["problem"]}} if (s := e.get("search")) else {})}


class Line:
    """The connection for one phone, or for the one that is still to come."""
    def __init__(self, house, key):
        self.house, self.key, whole = house, key, lock.from_letters(key)
        self.room, self.word = lock.part(whole, "curlicue room").hex()[:32], lock.letters(lock.part(whole, "curlicue pass"))
        self.out, self.into = lock.Lock(lock.part(whole, "curlicue from the pc")), lock.Lock(lock.part(whole, "curlicue from the phone"))
        self.sign = self.room[:12]                           # what the window calls it. It opens nothing
        self.lock, self.wake, self.gone, self.wire = threading.RLock(), threading.Event(), False, None
        self.state, self.pages, self.number = "connecting", 0, 0
        self.away, self.waits = set(), {}                    # pages that nobody looks at just now, and what was asked for here and is not done: a chat, or "pictures"
        self.counted, self.watched, self.gallery = {}, {}, set()      # for each page: its last number (a message that comes twice is refused), its chat, and whether it looks at the pictures
        self.many, self.turn = 0, threading.BoundedSemaphore(MOST_AT_ONCE)
        self.programs, self.timers = {}, {}                  # {id: page} of the programs that wait for something typed, and {key: (when, page)}
        threading.Thread(target=self._stay, daemon=True).start()

    def close(self):
        self.gone = True
        self._hang_up()
        self.wake.set()

    def _hang_up(self):
        with self.lock:
            wire_, self.wire = self.wire, None
        if wire_:
            wire_.close()

    def _show(self, state, pages=0):
        if (state, pages) != (self.state, self.pages) and not self.gone:
            self.state, self.pages = state, pages
            self.house.show()

    def _stay(self):
        tries = 0
        while not self.gone:
            self.wake.clear()
            try:
                self._show("connecting")
                line = wire.Wire(f"{self.house.server}/live/{self.room}/pc", (NAME, self.word))
                with self.lock:
                    if self.gone:
                        line.close()
                        break
                    self.wire = line
                tries = 0
                self._show("ready")
                self._listen(line)
            except wire.Refused as error:
                if error.code == 4001:                           # another copy of the app has this line now, for example after an update
                    self._show("elsewhere")
                    self.wake.wait(120)
                    continue
            except OSError:
                pass
            finally:
                self._hang_up()
            if not self.gone:
                self._show("offline")
                self.wake.wait(WAITS[min(tries, len(WAITS) - 1)])
                tries += 1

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
                    self._show("ready", json.loads(message).get("phones", 0))
                continue
            try:
                d = json.loads(self.into.open(message))
                if not isinstance(d, dict):
                    continue
            except ValueError:                                   # lock.Broken too: not from a phone that has the key
                continue
            self.house.heard(self, d)

    def say(self, what, **more):
        with self.lock:
            if not self.wire:
                return
            self.number += 1
            data = self.out.close(json.dumps({"t": what, "boot": self.house.boot, "n": self.number, **more}, ensure_ascii=False).encode())
            try:
                self.wire.send(data)
            except OSError:
                pass


class Phone:
    ACTIONS = ("hello", "open", "send", "again", "stop", "look", "pictures", "make", "halt", "see", "away", "back", "notify",
               "run", "type", "find", "piece", "timer")

    def __init__(self, talk, tell=lambda message: None, server=None, file=None, easel=None, work=lambda: []):
        self.work, self.told = work, None                    # what runs in all sections, and what of it the phones were told
        self.easel = easel
        self.talk, self.tell, self.server, self.file = talk, tell, server or config.PHONE_SERVER, file or FILE
        self.lock, self.closing = threading.RLock(), threading.Event()
        self.boot, self.lines, self.thread, self.shown = secrets.token_hex(8), {}, None, None
        self.sent, self.dirty, self.ended = (None, 0), set(), False
        self.saved = self._read()

    # ------------------------------------------------------------ on, off, and who may come
    def _read(self):
        try:
            found = json.loads(self.file.read_text("utf-8"))
            good = lambda key: len(lock.from_letters(key)) == 32
            if not good(found["key"]):
                raise ValueError
            phones = [{"key": p["key"], "name": str(p["name"]), "seen": float(p["seen"]), "push": str(p.get("push", ""))} for p in found.get("phones", []) if good(p["key"])]
            return {"on": bool(found["on"]), "key": found["key"], "awake": bool(found.get("awake")), "phones": phones[:MOST_PHONES], "sender": str(found.get("sender", ""))}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return {"on": False, "key": "", "awake": False, "phones": [], "sender": ""}

    def _keep(self, **new):
        self.saved = {**self.saved, **new}
        fresh = self.file.with_suffix(".new")
        fresh.write_text(json.dumps(self.saved), "utf-8")
        fresh.replace(self.file)

    @property
    def state(self):
        if not self.saved["on"]:
            return "off"
        now = {line.state for line in list(self.lines.values())}
        return next((s for s in ("ready", "elsewhere", "connecting") if s in now), "offline")

    @property
    def phones(self):
        return sum(line.pages > 0 for line in list(self.lines.values()))

    def view(self):
        """For the window on this PC only: the link opens the chats."""
        with self.lock:
            lines, room = self.lines, len(self.saved["phones"]) < MOST_PHONES
            rows = [{"sign": lock.part(lock.from_letters(p["key"]), "curlicue room").hex()[:12], "name": p["name"], "seen": p["seen"], "here": bool(p["key"] in lines and lines[p["key"]].pages)} for p in self.saved["phones"]]
            return {"possible": bool(self.server), "on": self.saved["on"], "state": self.state, "phones": self.phones, "awake": self.saved["awake"], "list": rows,
                    "link": f"{self.server}/#k={self.saved['key']}" if self.saved["on"] and room else ""}

    def show(self):
        """Tells the window, when something is different."""
        now = self.view()
        if now != self.shown:
            self.shown = now
            self.tell({"type": "phone", **now})

    def switch(self, on):
        if on and not self.server:
            raise CommandError("There is no server for this yet.")
        with self.lock:
            self._keep(on=bool(on), key=self.saved["key"] or lock.letters(os.urandom(32)))
        self.watch()

    def keep_awake(self, on):
        """Whether this PC stays awake while the phone may come. Never on its battery."""
        with self.lock:
            self._keep(awake=bool(on))

    def fresh_link(self):
        """Another code for the next phone. The one that was shown is good for nothing any more. Phones that are in stay in."""
        with self.lock:
            self._keep(key=lock.letters(os.urandom(32)))
        self.watch()

    def remove(self, sign):
        """This phone is out. The others do not notice."""
        with self.lock:
            out = [p for p in self.saved["phones"] if lock.part(lock.from_letters(p["key"]), "curlicue room").hex()[:12] == sign]
            if not out:
                raise CommandError("That phone is not in the list any more.")
            if line := self.lines.get(out[0]["key"]):
                line.say("removed")
            self._keep(phones=[p for p in self.saved["phones"] if p is not out[0]])
        self.watch()

    def _welcome(self, line, d):
        """A phone says hello. If it is new, it gets its place in the list, and the settings show another code from now on."""
        with self.lock:
            known = next((p for p in self.saved["phones"] if p["key"] == line.key), None)
            if known:
                if time.time() - known["seen"] > 60:
                    known["seen"] = time.time()
                    self._keep()
                return
            if line.key != self.saved["key"]:                    # the code was changed at this moment
                return
            name, names = re.sub(r"[^\w .-]", "", str(d.get("device", ""))).strip()[:24] or "Phone", [p["name"] for p in self.saved["phones"]]
            name = next(n for n in (name, *(f"{name} {k}" for k in range(2, 99))) if n not in names)
            self._keep(phones=[*self.saved["phones"], {"key": line.key, "name": name, "seen": time.time(), "push": ""}], key=lock.letters(os.urandom(32)))
        self.watch()

    def close(self):
        self.closing.set()
        with self.lock:
            lines, self.lines = self.lines, {}
        for line in lines.values():
            line.close()

    def watch(self):
        """One line for each phone, and one for the next."""
        with self.lock:
            if self.saved["on"] and not self.saved["sender"]:    # kept by a version that sent no messages
                self._keep(sender=push.new_key())
            wanted = [] if not self.saved["on"] or not self.server or self.closing.is_set() else [p["key"] for p in self.saved["phones"]]
            if self.saved["on"] and self.server and not self.closing.is_set() and len(wanted) < MOST_PHONES:
                wanted.append(self.saved["key"])
            out = [self.lines.pop(key) for key in list(self.lines) if key not in wanted]
            for key in wanted:
                if key not in self.lines:
                    self.lines[key] = Line(self, key)
            if wanted and not (self.thread and self.thread.is_alive()):
                self.thread = threading.Thread(target=self._pump, daemon=True)
                self.thread.start()
        for line in out:
            line.close()
        self.show()

    def say(self, what, only=None, **more):
        """To every phone that is there, or to those lines for which `only` is true."""
        for line in list(self.lines.values()):
            if line.pages and (only is None or only(line)):
                line.say(what, **more)

    # ------------------------------------------------------------ what the phone may ask for
    def heard(self, line, d):
        phone, number, what = str(d.get("phone", ""))[:32], d.get("n"), d.get("t")
        if what not in self.ACTIONS or not phone or not isinstance(number, int):
            return
        if what != "hello":
            if d.get("boot") != self.boot or number <= line.counted.get(phone, 0):    # recorded and sent again, or from before a restart
                return line.say("state", **self._state())
            line.counted[phone] = number
        try:
            getattr(self, f"_do_{what}")(line, phone, d)
            return
        except CommandError as error:
            wrong = str(error)
        except (KeyError, TypeError, ValueError, OSError):
            wrong = "That did not work. Try it once more."
        if d.get("ask"):                                         # the page waits for the answer to this question
            line.say("answer", phone=phone, ask=str(d["ask"])[:32], problem=wrong)
        else:
            line.say("problem", phone=phone, text=wrong)

    def _mine(self, name):
        """Only a chat that the phone was shown."""
        name = str(name or "")
        if name and not any(t["id"] == name for t in self._talks()):
            raise CommandError("That chat is not there any more.")
        return name

    def _do_hello(self, line, phone, d):
        self._welcome(line, d)
        line.away.discard(phone)
        if len(line.counted) > 200:                              # a new start for all of them, so that old numbers count for nothing
            line.counted, self.boot = {}, secrets.token_hex(8)
        line.say("state", **self._state())

    def _do_away(self, line, phone, d):
        """The page is not looked at any more, and may fall asleep."""
        line.away.add(phone)

    def _do_back(self, line, phone, d):
        line.away.discard(phone)

    def _do_notify(self, line, phone, d):
        """Where this phone hears that something is done. Nothing: it does not want to."""
        address = str(d.get("address", ""))
        if address and not push.allowed(address):
            raise CommandError("This phone uses a message service that Curlicue does not know.")
        with self.lock:
            for p in self.saved["phones"]:
                if p["key"] == line.key and p["push"] != address:
                    p["push"] = address
                    self._keep()

    def _done(self):
        """Something that a phone asked for is done. It gets a message if nobody looks at its page."""
        for line in list(self.lines.values()):
            for page, name in list(line.waits.items()):
                try:
                    if name == "pictures":
                        busy = self.easel.working
                    else:
                        view = self.talk.view(name)
                        busy = view["working"] or view["queued"]
                except (CommandError, OSError, KeyError, ValueError):
                    busy = False
                if busy:
                    continue
                line.waits.pop(page, None)
                self._nudge(line, page)

    def _push(self, key, address):
        try:
            push.send(self.saved["sender"], address)
        except push.Gone:
            with self.lock:
                for p in self.saved["phones"]:
                    if p["key"] == key and p["push"] == address:
                        p["push"] = ""
                        self._keep()
        except OSError:
            pass                                                 # the answer is there all the same

    def _do_open(self, line, phone, d):
        name = self._mine(d.get("id"))
        line.watched[phone] = name
        if name:
            self._send_chat(name, line)

    def _do_send(self, line, phone, d):
        text = str(d.get("text", ""))
        if len(text) > MOST_TEXT:
            raise CommandError("That is too long.")
        pictures = [str(p) for p in d.get("pictures") or []]
        if len(pictures) > 3 or sum(map(len, pictures)) > MOST_PICTURE:
            raise CommandError("Those pictures are too big.")
        files = self._files(d.get("files") or [])
        found = self.talk.send(text, str(d.get("model", "")), self._mine(d.get("id")), bool(d.get("thinking")), images=pictures, files=files, search=d.get("search") is True, tools=self._tools(d))
        line.watched[phone] = line.waits[phone] = found["id"]
        line.away.discard(phone)
        line.say("sent", phone=phone, id=found["id"], key=str(d.get("key", ""))[:32])
        self._send_chat(found["id"], line)

    @staticmethod
    def _tools(d):
        """The tools of Chat that the phone wants. Never a connector: those reach other services in the name of the user."""
        return [t for t in extras.valid(d.get("tools")) if t in extras.TOOLS]

    # what takes longer has a thread of its own, so that the line goes on listening. The answer has the number of the question
    def _later(self, line, phone, d, work):
        which = str(d.get("ask", ""))[:32]
        with line.lock:
            if line.many >= MOST_WAITING:
                return line.say("answer", phone=phone, ask=which, problem="That is too much at once. Wait a moment.")
            line.many += 1

        def go():
            try:
                with line.turn:
                    if line.gone:
                        return
                    line.say("answer", phone=phone, ask=which, data=work())
            except CommandError as error:
                line.say("answer", phone=phone, ask=which, problem=str(error))
            except (KeyError, TypeError, ValueError, OSError):
                line.say("answer", phone=phone, ask=which, problem="That did not work. Try it once more.")
            finally:
                with line.lock:
                    line.many -= 1
        threading.Thread(target=go, daemon=True).start()

    def _do_run(self, line, phone, d):
        """Runs a program in the locked sandbox. Only one that a model wrote in a chat that the phone can see."""
        name, code = self._mine(d["id"]), str(d["code"])
        entries = self.talk.view(name)["talk"]["entries"] if name else []
        if not code.strip() or not any(e["who"] != "you" and code in e.get("text", "").replace("\r", "") for e in entries):
            raise CommandError("That program is not in this chat.")

        def tell(m):
            line.say("code", phone=phone, code={k: v for k, v in m.items() if k != "type"})
            if m.get("done"):
                line.programs.pop(m["id"], None)

        def work():
            ran = extras.start_python(code, tell)
            if ran.get("live"):
                line.programs[ran["live"]] = phone
            return ran
        self._later(line, phone, d, work)

    def _do_type(self, line, phone, d):
        """A line for a program that this page started. Without a text it is stopped."""
        if line.programs.get(which := str(d.get("id", ""))) != phone:
            raise CommandError("That program is not running any more.")
        extras.type_in(which, None if d.get("text") is None else str(d["text"]))

    def _do_find(self, line, phone, d):
        """Where the places of a map are. Goes online, like every map."""
        places = [str(p)[:200] for p in d["places"]][:maps.MOST]
        self._later(line, phone, d, lambda: {"places": maps.find(places)})

    def _do_piece(self, line, phone, d):
        """A piece of a map. The phone itself never asks the map service."""
        def work():
            data, kind = maps.piece(str(d["address"]))
            if len(data) > MOST_PIECE:
                raise CommandError("That piece of the map is too big for the phone.")
            return {"kind": kind, "piece": base64.b64encode(data).decode()}
        self._later(line, phone, d, work)

    def _do_timer(self, line, phone, d):
        """The time of a recipe. The page counts by itself while it is open; this PC wakes the phone when it is not."""
        key, end = str(d["key"])[:40], d.get("end")
        with line.lock:
            line.timers.pop(key, None)
            if end is None:
                return
            if not isinstance(end, (int, float)) or not 0 < end - time.time() <= LONGEST_TIMER or len(line.timers) >= MOST_TIMERS:
                raise CommandError("That timer cannot be set.")
            line.timers[key] = (float(end), phone)

    def _ring(self):
        """Timers that are over: a message to a phone whose page is asleep."""
        for line in list(self.lines.values()):
            with line.lock:
                over = [(key, page) for key, (end, page) in line.timers.items() if end <= time.time()]
                for key, _ in over:
                    del line.timers[key]
            for _, page in over:
                self._nudge(line, page)

    def _nudge(self, line, page):
        address = next((p["push"] for p in self.saved["phones"] if p["key"] == line.key), "")
        if address and (not line.pages or page in line.away):
            threading.Thread(target=self._push, args=(line.key, address), daemon=True).start()

    @staticmethod
    def _files(given):
        """[{name, text}]. The phone sends the words of a PDF, and other documents as they are: those are read here."""
        if len(given) > 3 or sum(len(str(f.get("text") or f.get("data") or "")) for f in given) > MOST_FILES:
            raise CommandError("Those files are too big.")
        found = []
        for f in given:
            name = str(f.get("name", ""))[:120] or "file"
            try:
                found.append({"name": name, "text": str(f["text"]) if f.get("text") else documents.read(name, base64.b64decode(str(f.get("data", "")), validate=True))})
            except binascii.Error:
                raise CommandError("That file did not arrive whole.") from None
        return found

    def _do_look(self, line, phone, d):
        """One picture of a chat that the phone can see."""
        name, at, number = self._mine(d["id"]), int(d["at"]), int(d.get("number", 0))
        entries = self.talk.view(name)["talk"]["entries"] if name else []
        found = pictures_of(entries[at]) if 0 <= at < len(entries) else []
        if not 0 <= number < len(found):
            raise CommandError("That picture is not there any more.")
        line.say("picture", phone=phone, id=name, at=at, number=number, data=_sent(base64.b64decode(found[number].split(",", 1)[1]), 1280))

    # pictures: made with the same room as in the window, so what is made on the phone is there too
    def _painters(self):
        return [{"key": k, "name": p.name} for k, p in config.PICTURE_MODELS.items() if p.makes != "video" and p.ready()] if self.easel else []

    def _painting(self):
        now = self.easel.now
        return {"working": self.easel.working, "status": self.easel.status or "", "problem": self.easel.problem, "step": now.get("step", 0), "steps": now.get("steps", 0), "prompt": now.get("prompt", "")[:300]}

    def _send_pictures(self):
        rows = [p for p in self.easel.pictures() if not p["name"].endswith(".webm")]
        self.say("pictures", lambda line: line.gallery, list=[{"name": p["name"], "prompt": str(p.get("prompt", ""))[:600]} for p in rows[:80]], **self._painting())

    def _easel(self):
        if not self.easel:
            raise CommandError("There are no pictures here.")

    def _do_pictures(self, line, phone, d):
        self._easel()
        line.gallery.add(phone)
        self._send_pictures()

    def _do_make(self, line, phone, d):
        self._easel()
        if d.get("model") not in [p["key"] for p in self._painters()]:
            raise CommandError("That model is not there any more.")
        line.gallery.add(phone)
        self.easel.make(str(d.get("prompt", "")), d["model"], str(d.get("shape", "square")), 1)
        line.waits[phone] = "pictures"

    def _do_halt(self, line, phone, d):
        self._easel()
        if self.easel.working:
            self.easel.halt()

    def _do_see(self, line, phone, d):
        self._easel()
        name = str(d["name"])
        if name.endswith(".webm"):
            raise CommandError("Videos can only be seen on your PC.")
        line.say("seen", phone=phone, name=name, big=bool(d.get("big")), data=_sent(self.easel.data(name), 1600 if d.get("big") else 420))

    def _do_again(self, line, phone, d):
        name = self._mine(d["id"])
        self.talk.again(name, str(d.get("model", "")), bool(d.get("thinking")), d.get("search") is True, self._tools(d))
        line.waits[phone] = name

    def _do_stop(self, line, phone, d):
        """Only an answer in a chat that the phone can see."""
        now = self.talk.open
        if self.talk.working and now and any(t["id"] == now["id"] for t in self._talks()):
            self.talk.halt()

    # ------------------------------------------------------------ what the phone is shown
    def _talks(self):
        return [t for t in self.talk.list() if not t.get("here")]

    def _state(self):
        return {"talks": [{k: t[k] for k in ("id", "title", "updated", "pinned", "state")} for t in self._talks()[:200]],
                "models": [{**{k: m[k] for k in ("key", "name", "about", "thinks")}, "sees": bool(m["sees"] or self.talk.eye())} for m in self.talk.choices() if m["ready"]], "files": True, "tools": extras.choices(), "painters": self._painters(), "work": self._work(), "sender": push.public(self.saved["sender"])}

    def _work(self):
        """What runs and waits, without what is nobody's business: private mode, and chats that stay on this PC."""
        shown = {t["id"] for t in self._talks()}
        rows = [r for r in self.work() if not r.get("private") and not (r["to"] == "chat" and r.get("chat") not in shown)]
        return [{"title": r["title"], "to": r["to"], "status": str(r["status"] or "")[:80], "part": r["part"], "waits": r["state"] == "queued"} for r in rows[:12]]

    def _send_chat(self, name, only=None):
        view = self.talk.view(name)
        entries, size, start = [_entry(e) for e in view["talk"]["entries"]], 0, 0
        for n in range(len(entries) - 1, -1, -1):
            size += len(entries[n]["text"]) + 200
            if size > LONGEST and n < len(entries) - 1:
                start = n + 1
                break
        self.say("chat", lambda line: line is only if only else name in line.watched.values(), id=name, title=view["talk"]["title"], entries=entries[start:], cut=start, working=view["working"], status=view.get("status") or "", waiting=[q["text"][:2000] for q in view["queued"]])

    def hear(self, message):
        """Everything that the window is told passes by here. Only notes what changed: the connection has a thread of its own."""
        lines = list(self.lines.values())
        if (message.get("type") == "talk" and message.get("changed") or message.get("type") == "easel") and any(line.waits for line in lines):
            self.ended = True                                    # maybe. The other thread looks
        if message.get("type") == "talk" and self.phones:
            self.dirty.add("text" if message.get("text") else "all" if message.get("changed") else "status")
        elif message.get("type") == "easel" and self.easel and any(line.pages and line.gallery for line in lines):
            self.dirty.add("pictures" if message.get("changed") else "painting")

    def _pump(self):
        looked = felt = asked = 0
        held = False
        while self.saved["on"] and not self.closing.wait(LOOK):
            self._ring()
            if time.monotonic() - felt > POWER:
                felt, want = time.monotonic(), self.saved["awake"] and self.state == "ready" and monitor.reading()["plugged_in"]
                if want != held:
                    _stay_awake(want)
                    held = want
            if self.ended or (time.monotonic() - asked > 2 and any(line.waits for line in list(self.lines.values()))):
                asked = time.monotonic()
                self.ended = False
                self._done()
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
                    self.say("painting", lambda line: line.gallery, **self._painting())
                if not dirty - {"pictures", "painting"}:
                    continue
                now = self.talk.open
                name = now["id"] if now else ""
                seen = {w for line in list(self.lines.values()) for w in line.watched.values() if w}
                if "all" in dirty:
                    self.say("state", **self._state())
                    here = {t["id"] for t in self._talks()}
                    for w in seen & here:
                        self._send_chat(w)
                    self.sent = (name, len(now["entries"][-1].get("text", "")) if now and now["entries"] else 0)
                elif name in seen and now["entries"]:
                    text = now["entries"][-1].get("text", "")
                    at = self.sent[1] if self.sent[0] == name and self.sent[1] <= len(text) else 0
                    self.say("live", lambda line: name in line.watched.values(), id=name, at=at, text=text[at:], status="" if text else self.talk.status or "")
                    self.sent = (name, len(text))
            except (CommandError, OSError, KeyError, IndexError, ValueError):
                continue
