"""The computers of one person talk to each other while they are on: who sent something new to the server says so, and the others fetch it at once.
And when the user wants it, pictures go straight from one to the other. The small server (cloud/vault.js) only passes the pieces on:
they are locked (lock.py) with a key that only these computers have, and nothing of them is kept there.

Whoever lacks a picture asks for it, piece by piece; whoever has it answers, and remembers nothing. So a connection that breaks costs one piece.
Two kinds: "blob:<sha>.<kind>" is a picture inside a synced chat, "picture:<name>" one of the Image section. What was deleted here is not fetched again."""
import hashlib
import json
import os
import secrets
import threading
import time
from pathlib import Path

import config
from harness import lock
from harness.easel import ImageRoom
from harness.sync import BIGGEST, BLOB, EVERY, PICTURE, digest
from harness.wire import Wire

PIECE = 700_000                       # bytes: the server passes on a million at once
PATIENCE = 30                         # seconds without an answer, then the picture waits for the next look
MOST = 3000                           # pictures in one list
ABOUT = 20_000                        # letters that may be known about one picture
AGAIN = (5, 15, 60, 300)              # seconds until the next try, when there is no connection
HEADS = {"png": b"\x89PNG\r\n\x1a\n", "jpeg": b"\xff\xd8\xff", "webp": b"RIFF", "gif": b"GIF8"}


class Direct:
    def __init__(self, sync, wanted=lambda: False):
        self.sync, self.wanted = sync, wanted                    # wanted: did the user switch pictures on?
        sync.news = self.news
        self.me, self.file = secrets.token_hex(8), Path(sync.folder) / "had.json"
        self.lock, self.wire, self.others = threading.Lock(), None, 0
        self.theirs, self.stamps, self.now, self.tired = {}, {}, None, {}     # {computer: {name: (sha, size)}}, {file: (stamp, sha)}, what is being fetched, {name: not before}
        try:
            self.had = set(json.loads(self.file.read_text("utf-8")))     # every picture of the Image section that was ever here
        except (OSError, ValueError, TypeError):
            self.had = set()

    # ------------------------------------------------------------ what is here
    def mine(self):
        """{name: (sha, size)} of the Image section."""
        found = {}
        for file in config.PICTURES_DIR.glob("*.png") if config.PICTURES_DIR.exists() else ():
            try:
                info = file.stat()
                if not PICTURE.fullmatch(file.name) or not 0 < info.st_size <= BIGGEST or time.time() - info.st_mtime < 3:      # it may still be written
                    continue
                stamp = (info.st_mtime_ns, info.st_size)
                if self.stamps.get(file.name, (None,))[0] != stamp:
                    self.stamps[file.name] = (stamp, digest(file.read_bytes()))
                found[file.name] = (self.stamps[file.name][1], info.st_size)
            except OSError:
                continue
        fresh = {sha for sha, _ in found.values()} - self.had
        if fresh:
            self.had |= fresh
            self._keep()
        return found

    def _keep(self):
        self.file.parent.mkdir(parents=True, exist_ok=True)
        fresh = self.file.with_suffix(".new")
        fresh.write_text(json.dumps(sorted(self.had)), "utf-8")
        fresh.replace(self.file)

    def _find(self, name):
        """(contents, what is known about it), or None. Only what sync may send at all."""
        kind, _, rest = name.partition(":")
        if kind == "blob" and BLOB.fullmatch(rest):
            data = self.sync.blobs().get(rest)
            return data and (data, {})
        if kind == "picture" and rest in self.mine():
            file = config.PICTURES_DIR / rest
            try:
                about = json.loads(file.with_suffix(".json").read_text("utf-8"))
            except (OSError, ValueError):
                about = {}
            return file.read_bytes(), about
        return None

    def news(self):
        """Something new is on the server."""
        try:
            self.say(t="news")
        except OSError:
            pass                                                 # they look by themselves now and then

    # ------------------------------------------------------------ what is missing
    def lacks(self):
        """[(name, sha, size or 0, from whom or "")]"""
        rows = [(f"blob:{name}", name.partition(".")[0], 0, "") for name in self.sync.lacking()]
        if self.theirs:
            here, gone, seen = self.mine(), ImageRoom.deleted(), set()
            have = {sha for sha, _ in here.values()} | self.had
            for who, list_ in list(self.theirs.items()):
                for name, (sha, size) in list_.items():
                    if sha not in have and name not in gone and sha not in seen:
                        seen.add(sha)
                        rows.append((f"picture:{name}", sha, size, who))
        return [r for r in rows if self.tired.get(r[0], 0) < time.time()]

    # ------------------------------------------------------------ talking
    def say(self, _data=b"", **head):
        wire = self.wire
        if wire:
            wire.send(self.key.close(json.dumps({**head, "from": self.me}).encode() + b"\n" + _data))

    def greet(self, answer):
        """What this computer has. answer: the others say the same."""
        if not self.wanted():
            return self.say(t="here", answer=answer, pictures=None)
        newest = sorted(self.mine().items(), key=lambda p: p[0], reverse=True)[:MOST]
        self.say(t="here", answer=answer, pictures=[[name, sha, size] for name, (sha, size) in newest])

    def step(self):
        """Asks for the next thing that is missing, if nothing is on its way."""
        if self.now and time.time() - self.now["asked"] > PATIENCE:
            self.tired[self.now["name"]] = time.time() + EVERY
            self.now = None
        if self.now or not self.others or not self.wanted():
            return
        rows = self.lacks()
        self._show(len(rows))
        if rows:
            name, sha, size, who = rows[0]
            self.now = {"name": name, "sha": sha, "size": size, "from": who, "got": bytearray(), "about": {}, "asked": time.time()}
            self.say(t="want", to=who, name=name, at=0)

    def heard(self, data):
        """One message of another computer. What makes no sense is passed over: it may come from a newer version."""
        try:
            head, rest = self.key.open(data).split(b"\n", 1)
            head = json.loads(head)
            who, kind = head["from"], head["t"]
            if who == self.me or head.get("to") not in (None, "", self.me) or not isinstance(who, str) or len(who) > 32:
                return
            if kind == "news":
                self.sync.hurry.set()
            elif kind == "here" and head["pictures"] is None:    # it wants none and gives none
                self.theirs.pop(who, None)
                if head.get("answer"):
                    self.greet(False)
                self._show(0)
            elif kind == "here":
                self.theirs[who] = {n: (s, z) for n, s, z in head["pictures"][:MOST] if isinstance(n, str) and PICTURE.fullmatch(n) and isinstance(s, str) and len(s) == 64 and isinstance(z, int) and 0 < z <= BIGGEST}
                if head.get("answer"):
                    self.greet(False)
                self.step()
            elif kind == "want":
                self._give(who, head["name"], head["at"], bool(head.get("to")))
            elif kind == "none" and self.now and head["name"] == self.now["name"]:
                self.now["asked"] = 0
                self.step()
            elif kind == "part":
                self._part(who, head, rest)
        except (lock.Broken, ValueError, KeyError, TypeError, AttributeError):
            pass

    def _give(self, who, name, at, asked_me):
        found = self._find(name) if isinstance(name, str) and self.wanted() else None
        if not found:
            if asked_me:
                self.say(t="none", to=who, name=name)
            return
        data, about = found
        if isinstance(at, int) and 0 <= at < len(data):
            self.say(data[at:at + PIECE], t="part", to=who, name=name, at=at, size=len(data), **({"about": about} if about and not at and len(json.dumps(about)) < ABOUT else {}))

    def _part(self, who, head, data):
        now = self.now
        if not now or head["name"] != now["name"] or head["at"] != len(now["got"]) or now["from"] not in ("", who) or not data or not 0 < head["size"] <= BIGGEST or len(now["got"]) + len(data) > head["size"]:
            return
        now["from"], now["asked"] = who, time.time()
        now["got"] += data
        if not head["at"] and isinstance(head.get("about"), dict):
            now["about"] = head["about"]
        if len(now["got"]) < head["size"]:
            return self.say(t="want", to=who, name=now["name"], at=len(now["got"]))
        self.now = None
        if hashlib.sha256(now["got"]).hexdigest() != now["sha"] or not self._store(now["name"], bytes(now["got"]), now["sha"], now["about"]):
            self.tired[now["name"]] = time.time() + EVERY
        self.step()

    def _store(self, name, data, sha, about):
        kind, _, rest = name.partition(":")
        if not data.startswith(HEADS[rest.rpartition(".")[2]]):
            return False
        if kind == "blob":
            return self.sync.fill(rest, data)
        file = config.PICTURES_DIR / rest
        if file.exists():                                        # another picture has this name here
            file = file.with_stem(f"{file.stem} {sha[:6]}")
        file.parent.mkdir(parents=True, exist_ok=True)
        if about:
            file.with_suffix(".json").write_text(json.dumps(about, ensure_ascii=False), "utf-8")
        saving = file.with_suffix(".saving")
        saving.write_bytes(data)
        os.utime(saving, (time.time() - 10,) * 2)
        saving.replace(file)
        self.had.add(sha)
        self._keep()
        return True

    def _show(self, left):
        now = {"others": len(self.theirs), "left": left}         # others: with the same switch on
        if self.sync.state.get("direct") != now:
            self.sync._show(direct=now)

    # ------------------------------------------------------------ the connection
    def ready(self):
        """The way to the server, when there is one."""
        return self.sync.way if self.sync.address() and not self.sync.replaced() else None

    def _line(self, way):
        """One connection, as long as it lasts."""
        self.key, self.theirs, self.now, self.others = lock.Lock(way.direct), {}, None, 0
        told, looked, on = None, time.time(), self.wanted()
        self.wire = Wire(f"{config.PHONE_SERVER}{way.path}/live", ("curlicue.v1", way.word))
        try:
            while not self.sync.closing.is_set() and (now := self.ready()) and now.path == way.path:
                try:
                    said = self.wire.read(15)
                except TimeoutError:
                    self.wire.send("ping")
                    said = self.wire.read(15)                    # no answer: it is over
                if isinstance(said, bytes):
                    self.heard(said)
                elif said != "pong":
                    before, self.others = self.others, int(json.loads(said)["others"])
                    if self.others != before:                    # somebody came or went: who is there now?
                        self.theirs = {}
                        self.greet(True)
                        told = set(self.mine()) if on else None
                    if not self.others:
                        self.now = None
                    self._show(0)
                if on != self.wanted():                          # the switch was moved
                    on, self.now = not on, None
                    self.greet(True)
                if on and time.time() - looked > 60:                    # something new may have been drawn
                    looked = time.time()
                    if self.others and set(self.mine()) != told:
                        self.greet(False)
                        told = set(self.mine())
                self.step()
        finally:
            wire, self.wire, self.others, self.theirs = self.wire, None, 0, {}
            wire.close()
            self._show(0)

    def watch(self):
        def run():
            tries = 0
            while not self.sync.closing.is_set() and not self.sync.replaced():
                way = self.ready()
                if way:
                    began = time.time()
                    try:
                        self._line(way)
                    except (OSError, ValueError, KeyError, TypeError):
                        pass                                     # sync itself says when there is no connection
                    tries = 0 if time.time() - began > 60 else tries + 1
                self.sync.closing.wait(AGAIN[min(tries, len(AGAIN)) - 1] if way and tries else 5)
        threading.Thread(target=run, daemon=True).start()
