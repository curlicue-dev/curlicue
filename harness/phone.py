"""Chat and make pictures from the phone, with the models of this PC.

Off until somebody switches it on. Then this PC keeps a connection to a small server (cloud/worker.js), and a phone that has the link
connects to the same place. Everything between them is locked with a key that only they have (lock.py): the server passes it on, and
cannot read it. A phone can do exactly what stands in ACTIONS below, and nothing else: never Agent, Computer, Code, files of this PC, connectors,
settings or models. Of the tools it has those of Chat (extras.py), and it can run only a program that a model wrote in a chat it can see. Each phone has a key and a line of its own, so one can be removed, and the others stay.

How a phone gets in: the code in the settings is good for some minutes, and only while that page is open. It opens nothing but the door: the phone
waits until somebody at the PC lets it in, and then gets a key of its own. So a photo of the code is worth nothing afterwards. A phone may also have a PIN
(phone_pin.py). The file with the keys is locked with the Windows account. Chats of private mode, and those that are marked "only on this PC", are not shown there."""
import base64
import binascii
import json
import os
import re
import secrets
import threading
import time

import config
from collections import deque

from harness import connectors, documents, extras, lock, maps, monitor, phone_pin, push, shrink, webm, wire
from harness.easel import size_of
from harness.files import UNREAD, CommandError, keep as keep_file, read as read_file
from harness.room import pictures_of

FILE = config.DATA_DIR / "phone.json"
NAME, LOOK, PING, POWER = "curlicue.v1", 0.2, 45, 5      # seconds: how often changes go out, when a silent line is asked, and how often the power is looked at
MOST_PHONES = 20                        # each has a line of its own to the server. This is only so that it stays a number
KNOCK = 40                              # a page that waits says hello at least every 15 seconds. This long without one, and it has gone
DOOR, CODE, MOVE = 150, 600, 120        # seconds: how long the code is good after the window asked for it last, how old one code gets, and how long a phone has to take its own key
REST = 300                              # seconds that a page may be away before the PIN is asked for again
OFTEN = {"send": (40, 600), "again": (40, 600), "make": (40, 600), "film": (400, 600), "run": (40, 600), "find": (40, 600)}      # how many of these one phone may ask for in how many seconds
LONGEST = 700_000                       # letters of one message. Longer chats go without their beginning
WAITS = (2, 4, 8, 15, 30, 60)
MOST_TEXT = 40_000
MOST_PIECE = 700_000                    # bytes of a piece of a map: written as letters it is a third longer
MOST_AT_ONCE, MOST_WAITING = 8, 120     # what takes longer, such as pieces of a map: how many at the same time, and how many may stand in line
MOST_TIMERS, LONGEST_TIMER = 20, 24 * 3600
LATE = 60                                                # seconds. FOUND: on a slow line a short timer was over before it arrived, and was refused. It rings at once now
MOST_FILES = 900_000                    # bytes of all files of one message, for the same reason
MOST_FILM = 80_000_000                  # bytes of a video that goes to a phone
MOST_PICTURE = 900_000                  # letters of all pictures of one message: the server passes on a million bytes at most. The phone makes them smaller first


_stay_awake = monitor.stay_awake


def _sent(data, side):
    """A picture as the phone gets it: a JPG that is no bigger than its screen."""
    return "data:image/jpeg;base64," + base64.b64encode(shrink.jpg(data, side)).decode()


def _entry(e):
    """What the phone shows of a message."""
    return {"who": e["who"], "text": e.get("text", ""), **({"model": e["model"]} if e.get("model") else {}), **({"note": e["note"]} if e.get("note") else {}),
            **({"pictures": n} if (n := len(pictures_of(e))) else {}), **({"files": [f["name"] for f in e["files"]]} if e.get("files") else {}), **({"summary": True} if e.get("summary") else {}), **({"read": e["read"]} if e.get("read") else {}),
            **({"search": {"words": s["words"], "sources": s["sources"][:12], "problem": s["problem"]}} if (s := e.get("search")) else {})}


DOORWAY = ("wait", "moved", "removed", "locked")      # all that a phone hears before it is in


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
        self.sent = {}                                       # {key: chat} of the last messages. A phone that heard no answer sends the same one again
        self.many, self.turn = 0, threading.BoundedSemaphore(MOST_AT_ONCE)
        self.opened, self.asked, self.times = {}, {}, {}     # for each page: since when it is away (None: it is here) after the right PIN, and the question for its face. And when it asked for what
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
            if not pages:
                self.leave()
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

    # a phone with a PIN: which of its pages may see something
    def leave(self, page=None):
        with self.lock:
            for one in [page] if page else list(self.opened):
                if one in self.opened and self.opened[one] is None:
                    self.opened[one] = time.monotonic()

    def come_back(self, page):
        """True, if this page needs no PIN just now."""
        with self.lock:
            if page not in self.opened or (self.opened[page] is not None and time.monotonic() - self.opened[page] > REST):
                self.opened.pop(page, None)
                return False
            self.opened[page] = None
            return True

    def say(self, what, **more):
        if what not in DOORWAY and not self.house.may_hear(self):
            return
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
    ACTIONS = ("hello", "open", "send", "again", "stop", "look", "pictures", "make", "halt", "unqueue", "see", "film", "away", "back", "notify",
               "run", "type", "find", "piece", "timer", "pin", "change", "face", "proof")

    def __init__(self, talk, tell=lambda message: None, server=None, file=None, easel=None, work=lambda: []):
        self.work, self.told = work, None                    # what runs in all sections, and what of it the phones were told
        self.easel = easel
        self.talk, self.tell, self.server, self.file = talk, tell, server or config.PHONE_SERVER, file or FILE
        self.lock, self.closing = threading.RLock(), threading.Event()
        self.boot, self.lines, self.thread, self.shown = secrets.token_hex(8), {}, None, None
        self.sent, self.dirty, self.ended = (None, 0), set(), False
        self.until, self.born, self.knocking, self.moved = 0.0, 0.0, {}, {}      # the door: open until, how old its code is, {page: who stands there}, and {(old key, page): what it became}
        self.unread = False                                      # it is there, and another program had it: then nothing may be written over it
        self.saved = self._read()

    # ------------------------------------------------------------ on, off, and who may come
    def _read(self):
        try:
            found = read_file(self.file)
            if "locked" in found:                                # up to 1.30 it lay there as it is
                found = connectors.unlock(found["locked"])
            good = lambda key: len(lock.from_letters(key)) == 32
            if not good(found["key"]):
                raise ValueError
            phones = [{"key": p["key"], "name": str(p["name"]), "seen": float(p["seen"]), "push": str(p.get("push", "")), **({"pin": phone_pin.read(p["pin"])} if p.get("pin") else {}), **({"face": {"id": str(p["face"]["id"]), "key": str(p["face"]["key"])}} if p.get("face") else {})} for p in found.get("phones", []) if good(p["key"])]
            return {"on": bool(found["on"]), "key": found["key"], "awake": bool(found.get("awake")), "phones": phones[:MOST_PHONES], "sender": str(found.get("sender", ""))}
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            self.unread = isinstance(error, OSError) and not isinstance(error, FileNotFoundError)
            return {"on": False, "key": "", "awake": False, "phones": [], "sender": ""}

    def _keep(self, **new):
        if self.unread:
            raise CommandError(UNREAD)
        now = {**self.saved, **new}
        keep_file(self.file, json.dumps({"locked": connectors.lock(now)}))
        self.saved = now                                         # on a full drive it stays as it was

    @property
    def state(self):
        if not self.saved["on"]:
            return "off"
        if not self.lines:                                       # nobody is in, and the door is shut
            return "ready"
        now = {line.state for line in list(self.lines.values())}
        return next((s for s in ("ready", "elsewhere", "connecting") if s in now), "offline")

    @property
    def asking(self):
        """The first one that waits, or None."""
        return next(iter(self._waiting()), None)

    def _waiting(self):
        """Who stands at the door. One phone can open the page twice, in the preview of its camera and in its browser: what is not there any more does not count."""
        with self.lock:
            fresh = [k for k in self.knocking.values() if time.monotonic() - k["heard"] < KNOCK and not k["line"].gone]
            for line in {id(k["line"]): k["line"] for k in fresh}.values():
                here = sorted((k for k in fresh if k["line"] is line), key=lambda k: -k["heard"])
                for k in here[line.pages:]:
                    fresh.remove(k)
            self.knocking = {k["page"]: k for k in fresh}
            return fresh

    @property
    def phones(self):
        return sum(line.pages > 0 for line in list(self.lines.values()))

    def view(self):
        """For the window on this PC only: the link opens the chats."""
        with self.lock:
            lines, room = self.lines, len(self.saved["phones"]) < MOST_PHONES
            rows = [{"sign": lock.part(lock.from_letters(p["key"]), "curlicue room").hex()[:12], "name": p["name"], "seen": p["seen"], "here": bool(p["key"] in lines and lines[p["key"]].pages), "pin": "pin" in p} for p in self.saved["phones"]]
            return {"possible": bool(self.server), "on": self.saved["on"], "state": self.state, "phones": self.phones, "awake": self.saved["awake"], "list": rows,
                    "link": f"{self.server}/#k={self.saved['key']}" if self.saved["on"] and room and self._open() else "", "full": not room,
                    "asking": [{"id": k["page"], "name": k["name"], "number": k["number"]} for k in self._waiting()]}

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
            self.knocking, self.born = {}, time.monotonic()
            self._keep(key=lock.letters(os.urandom(32)))
        self.watch()

    def _open(self):
        return time.monotonic() < self.until

    def open_door(self):
        """The window shows the code, and says so again and again while it does."""
        if not self.saved["on"]:
            raise CommandError("The phone is switched off.")
        if not self.asking and (not self._open() or time.monotonic() - self.born > CODE):
            self.until = time.monotonic() + DOOR
            return self.fresh_link()
        self.until = time.monotonic() + DOOR
        self.watch()

    def shut_door(self):
        self.until = 0.0
        self.turn_away() if self.asking else self.watch()

    def let_in(self, page=""):
        """Somebody at this PC said yes. The phone gets a key that was never on a screen, and that no other one with the same code can read."""
        with self.lock:
            waiting = self._waiting()
            one = next((k for k in waiting if k["page"] == page), None) if page else waiting[0] if len(waiting) == 1 else None
            if not one and waiting and not page:
                raise CommandError("More than one phone is waiting. Choose the one with the number that your phone shows.")
            if not one:
                self.show()
                raise CommandError("That phone has gone. Point its camera at the code once more.")
            if not one["pub"] and one["line"].pages > 1:         # a page from before, which cannot be told alone
                raise CommandError("Close the page on the phone, and point its camera at the code once more.")
            if len(self.saved["phones"]) >= MOST_PHONES:
                raise CommandError(f"{MOST_PHONES} phones are in. Remove one first.")
            names, key = [p["name"] for p in self.saved["phones"]], lock.letters(os.urandom(32))
            name = next(n for n in (one["name"], *(f"{one['name']} {k}" for k in range(2, 99))) if n not in names)
            del self.knocking[one["page"]]                       # the others may still be let in
            self.moved = {k: m for k, m in self.moved.items() if time.monotonic() < m["until"]}
            self.moved[one["line"].key, one["page"]] = {"key": key, "pub": one["pub"], "until": time.monotonic() + MOVE}
            self.born = time.monotonic()
            self._keep(phones=[*self.saved["phones"], {"key": key, "name": name, "seen": time.time(), "push": ""}], key=lock.letters(os.urandom(32)))
        self.watch()
        self._hand_over(one["line"], one["page"], key, one["pub"])

    def _hand_over(self, line, page, key, pub):
        line.say("moved", phone=page, **(lock.seal(pub, lock.from_letters(key)) if pub else {"key": key}))

    def turn_away(self):
        for one in self._waiting():
            one["line"].say("removed", phone=one["page"], refused=True)
        self.fresh_link()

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
        """A phone says hello. True: it is in. If it is new, it waits until somebody here says yes."""
        with self.lock:
            known = next((p for p in self.saved["phones"] if p["key"] == line.key), None)
            if known:
                if time.time() - known["seen"] > 60:
                    known["seen"] = time.time()
                    self._keep()
                if old := [k for k, m in self.moved.items() if m["key"] == line.key]:      # it has its own key now
                    del self.moved[old[0]]
                    threading.Thread(target=self.watch, daemon=True).start()
                return True
            page = str(d.get("phone", ""))[:32]
            if moved := self.moved.get((line.key, page)):        # it was let in, and did not hear it
                if moved["pub"] or line.pages == 1:
                    self._hand_over(line, page, moved["key"], moved["pub"])
                return False
            waits = self.knocking.get(page)
            if not (waits and waits["line"] is line) and (line.key != self.saved["key"] or not self._open()):      # the code was changed at this moment
                return False
            if waits:                                            # its half of the key stays the first one that it showed
                waits["heard"] = time.monotonic()
            else:
                pub = lock.from_letters(str(d.get("pub") or "")[:100])
                if pub and (len(pub) != 65 or pub[0] != 4):
                    return False
                if len(self.knocking) >= 2 * MOST_PHONES:
                    return False
                self.knocking[page] = {"line": line, "page": page, "pub": pub, "number": lock.number(pub) if pub else "", "heard": time.monotonic(), "name": re.sub(r"[^\w .-]", "", str(d.get("device", ""))).strip()[:24] or "Phone"}
        line.say("wait", phone=page)
        self.show()
        return False

    def _known(self, line):
        return next((p for p in self.saved["phones"] if p["key"] == line.key), None)

    def may_hear(self, line):
        """Is there a phone at the end of this line that is in, and was its PIN right?"""
        known = self._known(line)
        return bool(known) and ("pin" not in known or any(away is None for away in list(line.opened.values())))

    def _ask_pin(self, line, page, wrong=False):
        """The page shows the field for the PIN, and nothing else."""
        known, asked = self._known(line), lock.letters(os.urandom(32))
        if len(line.asked) > 50:
            line.asked.clear()
        line.asked[page] = asked
        line.say("locked", phone=page, wrong=wrong, rest=phone_pin.rest(known["pin"]), left=phone_pin.MOST_WRONG - known["pin"]["wrong"], face={"id": known["face"]["id"], "ask": asked} if known.get("face") else None)

    def _right(self, line, code):
        """Was that the PIN? Every wrong one counts, also over a restart, and the tenth puts the phone out."""
        with self.lock:
            known = self._known(line)
            if phone_pin.rest(known["pin"]):
                return False
            right, known["pin"] = phone_pin.attempt(known["pin"], code)
            self._keep()
        if not right and known["pin"]["wrong"] >= phone_pin.MOST_WRONG:
            self.remove(line.sign)
        return right

    def _tell_state(self, line):
        known = self._known(line) or {}
        line.say("state", **self._state(), pin="pin" in known, face="face" in known)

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
            if self.saved["on"] and self.server and not self.closing.is_set():
                wanted += [self.saved["key"]] if self._open() and len(wanted) < MOST_PHONES else []
                wanted += [key for (key, _), m in self.moved.items() if time.monotonic() < m["until"]]
                wanted += [k["line"].key for k in self._waiting()]
            wanted = list(dict.fromkeys(wanted))
            self.knocking = {page: k for page, k in self.knocking.items() if k["line"].key in wanted}
            out = [self.lines.pop(key) for key in list(self.lines) if key not in wanted]
            for key in wanted:
                if key not in self.lines:
                    self.lines[key] = Line(self, key)
            if self.saved["on"] and self.server and not self.closing.is_set() and not (self.thread and self.thread.is_alive()):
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
            if not (known := self._known(line)):                 # not in yet: it can do nothing but knock
                return
            fresh = d.get("boot") == self.boot and number > line.counted.get(phone, 0)
            if "pin" in known and what not in ("pin", "proof") and not (line.opened.get(phone, 0) is None or what == "back" and fresh):
                return None if what == "away" else self._ask_pin(line, phone)
            if not fresh:                                        # recorded and sent again, or from before a restart
                return self._ask_pin(line, phone) if "pin" in known and line.opened.get(phone, 0) is not None else self._tell_state(line)
            line.counted[phone] = number
        try:
            self._not_too_often(line, what)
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
        if not self._welcome(line, d):
            return
        line.away.discard(phone)
        if len(line.counted) > 200:                              # a new start for all of them, so that old numbers count for nothing
            line.counted, self.boot = {}, secrets.token_hex(8)
        if "pin" in self._known(line) and not line.come_back(phone):
            return self._ask_pin(line, phone)
        self._tell_state(line)
        if (name := line.watched.get(phone)) and any(t["id"] == name for t in self._talks()):
            self._send_chat(name, line)                      # FOUND: an answer that ended while the phone had no signal stayed half written there

    @staticmethod
    def _not_too_often(line, what):
        """A phone in the wrong hands, or a page gone mad, must not keep this PC busy for ever."""
        if what in OFTEN:
            most, seconds = OFTEN[what]
            times, now = line.times.setdefault(what, deque()), time.monotonic()
            while times and now - times[0] > seconds:
                times.popleft()
            if len(times) >= most:
                raise CommandError("That was a lot in a short time. Wait a few minutes.")
            times.append(now)

    # ------------------------------------------------------------ the PIN
    def _do_pin(self, line, phone, d):
        known = self._known(line)
        if "pin" not in known:
            return self._tell_state(line)
        if not self._right(line, d.get("code", "")):
            if self._known(line):
                self._ask_pin(line, phone, True)
            return
        self._let_see(line, phone)

    def _do_proof(self, line, phone, d):
        """The phone saw the right face or finger."""
        known, asked = self._known(line), line.asked.pop(phone, "")
        if "pin" not in known:
            return self._tell_state(line)
        if not known.get("face") or not phone_pin.proven(known["face"], asked, self.server, d):
            return self._ask_pin(line, phone)
        self._let_see(line, phone)

    def _let_see(self, line, phone):
        with line.lock:
            if len(line.opened) > 50:
                line.opened = {p: away for p, away in line.opened.items() if away is None}
            line.opened[phone] = None
        line.asked.pop(phone, None)
        self._tell_state(line)

    def _do_change(self, line, phone, d):
        """Another PIN, the first one, or none. Who wants to change it has to know it."""
        known, code = self._known(line), str(d.get("code", ""))
        new = phone_pin.made(code) if code else None
        if "pin" in known:
            if wait := phone_pin.rest(known["pin"]):
                raise CommandError(f"Wait {wait} seconds.")
            if not self._right(line, d.get("old", "")):
                raise CommandError("That is not the PIN you have now.")
        with self.lock:
            known.pop("pin", None)
            if new:
                known["pin"] = new
            else:
                known.pop("face", None)
            self._keep()
            line.opened = {phone: None} if new else {}
        line.say("answer", phone=phone, ask=str(d.get("ask", ""))[:32], data={})
        self._tell_state(line)
        self.show()

    def _do_face(self, line, phone, d):
        """The key with which the phone says that it saw the right face or finger. Nothing: not any more."""
        known = self._known(line)
        if "pin" not in known:
            raise CommandError("Choose a PIN first.")
        face = phone_pin.face(d["id"], d["key"]) if d.get("id") else None
        with self.lock:
            known.pop("face", None)
            if face:
                known["face"] = face
            self._keep()
        line.say("answer", phone=phone, ask=str(d.get("ask", ""))[:32], data={})
        self._tell_state(line)

    def _do_away(self, line, phone, d):
        """The page is not looked at any more, and may fall asleep."""
        line.away.add(phone)
        line.leave(phone)

    def _do_back(self, line, phone, d):
        line.away.discard(phone)
        if "pin" in self._known(line):                           # it heard nothing while it was away
            if not line.come_back(phone):
                return self._ask_pin(line, phone)
            self._tell_state(line)
            if line.watched.get(phone):
                self._send_chat(self._mine(line.watched[phone]), line)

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
        key = str(d.get("key", ""))[:32]
        if key and (name := line.sent.get(key)) and any(t["id"] == name for t in self._talks()):      # it is here already, only the phone did not hear that
            line.watched[phone] = name
            line.say("sent", phone=phone, id=name, key=key)
            return self._send_chat(name, line)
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
        if key:
            line.sent[key] = found["id"]
            while len(line.sent) > 50:
                line.sent.pop(next(iter(line.sent)))
        line.say("sent", phone=phone, id=found["id"], key=key)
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
            if not isinstance(end, (int, float)) or not -LATE < end - time.time() <= LONGEST_TIMER or len(line.timers) >= MOST_TIMERS:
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

    def _movers(self):
        return [{"key": k, "name": p.name, "seconds": list(p.seconds), "begins": p.begins} for k, p in config.PICTURE_MODELS.items() if p.makes == "video" and p.ready()] if self.easel else []

    def _painting(self):
        now = self.easel.now
        return {"queued": [{"key": q["key"], "prompt": q["prompt"][:300]} for q in list(self.easel.queue)], "working": self.easel.working, "status": self.easel.status or "", "problem": self.easel.problem, "step": now.get("step", 0), "steps": now.get("steps", 0), "prompt": now.get("prompt", "")[:300]}

    def _send_pictures(self):
        rows = self.easel.pictures()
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
        film, more = d.get("makes") == "video", {}
        if d.get("model") not in [p["key"] for p in (self._movers() if film else self._painters())]:
            raise CommandError("That model is not there any more.")
        shape = str(d.get("shape", "square"))
        if film:
            more = {"makes": "video", "seconds": float(d.get("seconds") or 0)}
            if d.get("start"):
                try:
                    photo = base64.b64decode(str(d["start"]).split(",", 1)[-1], validate=True)
                    more["start"] = "data:image/png;base64," + base64.b64encode(shrink.png(photo, *size_of(shape, "small", True))).decode()
                except (ValueError, OSError):
                    raise CommandError("That photo cannot be used.") from None
        line.gallery.add(phone)
        self.easel.make(str(d.get("prompt", "")), d["model"], shape, 1, wait=True, **more)
        line.waits[phone] = "pictures"

    def _do_unqueue(self, line, phone, d):
        """Only what waits in Image."""
        self._easel()
        self.easel.unqueue(str(d.get("key", "")))

    def _do_halt(self, line, phone, d):
        self._easel()
        if self.easel.working:
            self.easel.halt()

    def _do_see(self, line, phone, d):
        self._easel()
        name = str(d["name"])
        if name.endswith(".webm"):
            still = webm.poster(self.easel.data(name))
            return line.say("seen", phone=phone, name=name, big=bool(d.get("big")), data="data:image/webp;base64," + base64.b64encode(still).decode() if 0 < len(still) < MOST_PIECE else "")
        line.say("seen", phone=phone, name=name, big=bool(d.get("big")), data=_sent(self.easel.data(name), 1600 if d.get("big") else 420))

    def _do_film(self, line, phone, d):
        """A video, piece by piece: the phone asks for the next one when it has the last."""
        self._easel()
        name, at = str(d["name"]), max(0, int(d.get("at", 0)))
        if not name.endswith(".webm"):
            raise CommandError("That is no video.")
        data = self.easel.data(name)
        if len(data) > MOST_FILM:
            raise CommandError("That video is too big for the phone. See it on your PC.")
        line.say("film", phone=phone, name=name, at=at, size=len(data), data=base64.b64encode(data[at:at + MOST_PIECE]).decode())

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
                "models": [{**{k: m[k] for k in ("key", "name", "about", "thinks")}, "sees": bool(m["sees"] or self.talk.eye())} for m in self.talk.choices() if m["ready"]], "files": True, "tools": extras.choices(), "painters": self._painters(), "movers": self._movers(), "work": self._work(), "sender": push.public(self.saved["sender"])}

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
            if self.until and not self._open():                  # nobody looks at the code any more
                self.shut_door()
            if any(time.monotonic() > m["until"] for m in list(self.moved.values())):
                self.moved = {}
                self.watch()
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
