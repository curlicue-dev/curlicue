"""Keeps chats and pictures the same on all computers of one person: over the small server of Curlicue, where everything is locked and
only text goes (vault.py), or through a private git repository of their own, with pictures.

Only five things can ever be sent. collect() is the one place that reads four of them: saved chats, the memory, the custom
instructions, and the pictures of the Image section. The fifth is what this computer can do, with its test results (devices.py). Private mode, jobs, logs and settings are not among them.

There are three versions of everything: the one here, the one in the cloud, and the one that both agreed on last time.
So it can tell a change from a deletion. When the same chat was changed on two computers, both are kept.
"""
import base64
import binascii
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import threading
import time
import uuid
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import config
from harness import devices, vault
from harness.easel import ImageRoom
from harness.files import CommandError
from harness.room import pictures_of, with_pictures
from harness.sandbox import NO_WINDOW

CHAT = re.compile(r"[0-9a-f]{16}")
PICTURE = re.compile(r"[\w .()+-]{1,120}\.png", re.A)
BLOB = re.compile(r"([0-9a-f]{64})\.(png|jpeg|webp|gif)")
INSIDE = re.compile(r"data:image/(png|jpeg|jpg|webp|gif);base64,", re.I)
EVERY, LOOK = 300, 15                # seconds: between two visits to the cloud, and between two looks at what changed here
BIGGEST = 45 * 2**20                 # bytes: GitHub takes no files over 100 MB
ABOUT = "The chats and pictures of Curlicue, kept here by the app. Better not to change anything by hand.\n"


class Offline(Exception):
    """No connection. It is tried again later."""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def tidy(address):
    """Checks the address of the repository. For GitHub it puts the owner in front, so that git asks for the right one of several accounts."""
    address = str(address).strip()
    if Path(address).is_absolute() and Path(address).is_dir():                                   # a folder, for example on a network disk
        return address
    parts = urlsplit(address if "://" in address else f"https://{address}")
    if parts.scheme != "https" or not parts.hostname or parts.path.count("/") < 2 or parts.query or parts.fragment or re.search(r"\s", address):
        raise CommandError("That is not the address of a repository. It looks like https://github.com/you/your-data")
    if parts.password:
        raise CommandError("There is a password in that address. Leave it out: a sign-in window will ask for it.")
    host = parts.netloc
    if parts.hostname == "github.com" and not parts.username:
        host = f"{parts.path.split('/')[1]}@{host}"
    return urlunsplit(("https", host, parts.path.rstrip("/"), "", ""))


class Sync:
    def __init__(self, talk, tell, folder, name=""):
        self.talk, self.tell, self.folder, self.closing = talk, tell, Path(folder), threading.Event()
        self.file, self.trash = self.folder / "agreed.json", self.folder / "removed"
        self.name = re.sub(r"[^\w -]", "", name or platform.node())[:30] or "PC"
        self.lock, self.state, self.known = threading.Lock(), {"state": "off", "problem": "", "last": 0}, {}
        self.long, self.sizes = [], {}                           # chats that are too long for the server, and {file: (stamp, bytes there)}
        self.gone = set()                                        # computers to take off the list in the next round
        self.unsure, self.kept, self.sent = set(), set(), None   # things that could not be read just now, chats that stay on this PC, and how it looked after the last visit
        self.turn = ""                                           # the mark of this copy of the app, see replaced()
        self.answers = None                                      # (sign, contents) of the tests, when the user wants to send them along once
        self.hurry, self.news = threading.Event(), lambda: None  # another computer sent something, and this one did (direct.py)
        self.report = None                                       # answers what this computer can do, for the others
        self.way = None                                          # vault.Vault, when the server of Curlicue is used
        self._choose(self.address())
        self.git_program = str(config.GIT) if config.GIT.exists() else shutil.which("git")

    # ------------------------------------------------------------ small things
    @property
    def mirror(self):
        """The folder that is the same as the cloud."""
        return self.folder / ("vault" if self.way else "cloud")

    def _choose(self, address):
        self.way = vault.Vault(address, self.folder / "vault") if address.startswith(vault.MARK) else None

    def git(self, *words, ask=False, seconds=60, data=None):
        quiet = {} if ask else {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
        done = subprocess.run([self.git_program, "-c", "core.autocrlf=false", "-c", "core.symlinks=false", "-c", "core.hooksPath=", *words], cwd=self.mirror, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=seconds, env={**os.environ, **quiet, "GIT_TERMINAL_PROMPT": "0"}, creationflags=NO_WINDOW, input=data or "")
        if done.returncode:
            text = done.stderr.strip()
            if re.search(r"resolve host|Failed to connect|timed out|Connection was|unable to access.*(reset|closed)", text, re.I):
                raise Offline
            raise OSError(text[-300:] or f"git {words[0]} did not work")
        return done.stdout.strip()

    def _agreed(self):
        try:
            return json.loads(self.file.read_text("utf-8"))
        except (OSError, ValueError):
            return {"address": "", "items": {}}

    def _agree(self, address, items):
        self.folder.mkdir(parents=True, exist_ok=True)
        fresh = self.file.with_suffix(".new")
        fresh.write_text(json.dumps({"address": address, "items": items}), "utf-8")
        fresh.replace(self.file)

    def _show(self, **data):
        self.state = {**self.state, **data}
        self.tell({"type": "sync", **self.state})

    def address(self):
        return self._agreed()["address"]

    def view(self):
        address = self.address()
        own = address.startswith(vault.MARK)                     # the address holds the key then, and stays here
        return {**self.state, "state": self.state["state"] if address else "off", "address": "Curlicue" if own else re.sub(r"//[^/@]+@", "//", address), "locked": own, "possible": bool(config.PHONE_SERVER), "name": self.name}

    def synced(self):
        """The chats that are the same in the cloud as here, or None when nothing is synced. For the sign beside each chat."""
        agreed, found = self._agreed(), []
        if not agreed["address"]:
            return None
        for file in config.TALKS_DIR.glob("*.json") if config.TALKS_DIR.exists() else ():
            sent = agreed["items"].get(f"chats/{file.name}")
            try:
                info = file.stat()
            except OSError:
                continue
            stamp, packed = self.known.get(file.name, (None, None))
            if sent and packed and stamp == (info.st_mtime_ns, info.st_size) and digest(packed[0]) == sent:
                found.append(file.stem)
        return found

    # ------------------------------------------------------------ what is here
    def collect(self):
        """{name in the cloud: contents} of everything that may be sent. Nothing else in this file reads the user's things."""
        found, self.unsure, self.kept, self.long = {}, set(), set(), []
        for file in sorted(config.TALKS_DIR.glob("*.json")) if config.TALKS_DIR.exists() else ():
            if CHAT.fullmatch(file.stem) and file.stem not in self._busy():
                try:
                    info = file.stat()
                    stamp = (info.st_mtime_ns, info.st_size)
                    if self.known.get(file.name, (None,))[0] != stamp:
                        self.known[file.name] = (stamp, self.pack(json.loads(file.read_text("utf-8"))))
                    packed = self.known[file.name][1]
                except (OSError, ValueError, KeyError, TypeError, AttributeError):
                    self.unsure.add(f"chats/{file.name}")        # it is there, so it was not deleted
                    continue
                if packed and self.way and self._size(file.name, stamp, packed[0]) > vault.ONE:
                    self.unsure.add(f"chats/{file.name}")        # it stays as it is, here and there, and does not stop the others
                    self.long.append(json.loads(packed[0])["title"])
                elif packed:
                    found[f"chats/{file.name}"] = packed
                else:
                    self.kept.add(f"chats/{file.name}")
        for name in ("memory", "instructions"):
            file = config.TALKS_DIR / f"{name}.txt"
            if file.is_file() and (text := file.read_text("utf-8", "replace").strip()):
                found[f"{name}.txt"] = ((text + "\n").encode(), {})
        for file in sorted(config.PICTURES_DIR.glob("*.png")) if config.PICTURES_DIR.exists() and not self.way else ():
            try:
                info = file.stat()
                if not PICTURE.fullmatch(file.name) or info.st_size > BIGGEST or time.time() - info.st_mtime < 3:      # it may still be written
                    self.unsure.add(f"pictures/{file.name}")
                    continue
                stamp = (info.st_mtime_ns, info.st_size)
                if self.known.get(file.name, (None,))[0] != stamp:
                    self.known[file.name] = (stamp, digest(file.read_bytes()))
                about = file.with_suffix(".json")
                words = json.loads(about.read_text("utf-8")) if about.is_file() else {}
                found[f"pictures/{file.name}"] = (json.dumps({"sha": self.known[file.name][1], **words}, sort_keys=True, ensure_ascii=False).encode(), {file.name: file})
            except (OSError, ValueError):
                self.unsure.add(f"pictures/{file.name}")
        return found

    def _size(self, name, stamp, data):
        if self.sizes.get(name, (None,))[0] != stamp:
            self.sizes[name] = (stamp, self.way.size(f"chats/{name}", data))
        return self.sizes[name][1]

    def _busy(self):
        """Chats that are being written to now. They wait for the next time."""
        busy = {q["id"] for q in self.talk.queue}
        if self.talk.working and self.talk.open:
            busy.add(self.talk.open["id"])
        return busy

    @staticmethod
    def pack(talk):
        """A chat as it is sent: pictures come out and become files of their own, so that a new message does not send them all again. None: this one stays here."""
        if talk.get("here_only") or not talk.get("entries"):
            return None
        blobs, talk = {}, json.loads(json.dumps(talk))
        for entry in talk["entries"]:
            out = []
            for image in pictures_of(entry):
                if isinstance(image, str) and (start := INSIDE.match(image)):
                    try:
                        data = base64.b64decode(image[start.end():], validate=True)
                        name = f"{digest(data)}.{start[1].lower().replace('jpg', 'jpeg')}"
                        blobs[name], image = data, f"blob:{name}"
                    except (binascii.Error, ValueError):
                        pass
                out.append(image)
            away = entry.pop("away", None)                       # pictures that are only on another computer: their names go back to where they were
            for at in sorted(away, key=int) if away else ():
                out.insert(int(at), away[at])
            if out:
                entry.pop("images", None)
                entry.update(with_pictures(out))
        return json.dumps(talk, sort_keys=True, ensure_ascii=False, indent=0).encode(), blobs

    def unpack(self, name, data, own=()):
        """A chat from the cloud, checked before it goes into the app: it came from outside. own: {name: contents} of the pictures that the chat has here already."""
        talk = json.loads(data)
        if not isinstance(talk, dict) or talk.get("id") != name or not isinstance(talk.get("entries"), list) or not isinstance(talk.get("title"), str) or not isinstance(talk.get("updated"), (int, float)):
            raise ValueError("no chat")
        for entry in talk["entries"]:
            if not isinstance(entry, dict) or entry.get("who") not in ("you", "model") or not isinstance(entry.get("text", ""), str):
                raise ValueError("no chat")
            out, away = [], {}
            for at, image in enumerate(pictures_of(entry)):
                kind = BLOB.fullmatch(str(image).removeprefix("blob:"))
                file = self.mirror / "blobs" / kind[0] if kind else None
                picture = own[kind[0]] if kind and kind[0] in own else file.read_bytes() if file and file.is_file() else None      # its own first: the folder may never have had them
                if picture is not None and digest(picture) == kind[1]:
                    out.append(f"data:image/{kind[2]};base64,{base64.b64encode(picture).decode()}")
                elif kind:
                    away[str(at)] = f"blob:{kind[0]}"
            for old in ("image", "images", "away"):
                entry.pop(old, None)
            entry.update(with_pictures(out))
            if away:
                entry["away"] = away
            seen = entry.get("seen")
            if seen is not None and not (isinstance(seen, dict) and isinstance(seen.get("by"), str) and isinstance(seen.get("told"), list) and all(isinstance(t, str) for t in seen["told"])):
                entry.pop("seen")
        return talk

    # ------------------------------------------------------------ for direct.py
    def _packed(self):
        """[(file, chat as it is sent, its pictures)] of the chats that are as they were in the last round, and may be sent."""
        rows = []
        for name, (stamp, packed) in list(self.known.items()):
            file = config.TALKS_DIR / name
            try:
                info = file.stat() if packed and name.endswith(".json") else None
            except OSError:
                continue
            if info and stamp == (info.st_mtime_ns, info.st_size):
                rows.append((file, *packed))
        return rows

    def blobs(self):
        return {name: data for _, _, own in self._packed() for name, data in own.items()}

    def lacking(self):
        """Names of the pictures in chats that are only on another computer."""
        found = {}
        for file, data, own in self._packed():
            if b'"blob:' in data and len(own) < len(set(BLOB.findall(data.decode()))):
                for entry in json.loads(data)["entries"]:
                    for image in pictures_of(entry):
                        name = str(image).removeprefix("blob:")
                        if BLOB.fullmatch(name) and name not in own:
                            found[name] = None
        return list(found)

    def fill(self, blob, contents):
        """Puts a picture that came from another computer into the chats that lack it. False: a chat was in use, so it has to wait."""
        target, done = self.mirror / "blobs" / blob, False
        with self.lock:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(contents)
            for file, data, own in self._packed():
                if blob not in own and f"blob:{blob}".encode() in data:
                    done = self._take(f"chats/{file.name}", data, data) or done
            self.collect()                                       # so that it is known at once what is still missing
        return done

    # ------------------------------------------------------------ what is in the cloud
    def _cloud(self):
        found = {}
        for pattern in ("chats/*.json", "pictures/*.png.json", "memory.txt", "instructions.txt"):
            for file in self.mirror.glob(pattern):
                name = file.relative_to(self.mirror).as_posix()
                if name.startswith("chats/") and not CHAT.fullmatch(file.stem):
                    continue
                if name.startswith("pictures/"):
                    name = name.removesuffix(".json")
                    if not PICTURE.fullmatch(name.removeprefix("pictures/")):
                        continue
                found[name] = file.read_bytes()
        return found

    def _put(self, name, item):
        """Writes one thing into the folder that is sent, or with None takes it out."""
        file = self.mirror / (name + ".json" if name.startswith("pictures/") else name)
        if item is None:
            file.unlink(missing_ok=True)
            if name.startswith("pictures/"):
                (self.mirror / name).unlink(missing_ok=True)
            return
        data, more = item
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
        for blob, content in more.items():
            target = self.mirror / ("pictures" if name.startswith("pictures/") else "blobs") / blob
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, Path):
                shutil.copyfile(content, target)
            elif not target.exists():
                target.write_bytes(content)

    # ------------------------------------------------------------ changing what is here
    def _take(self, name, data, before):
        """Puts one thing from the cloud in place here, or with None removes it. before is what was here when the round began: if that changed meanwhile, it waits. True if it is done."""
        with self.talk.lock:
            now = self.collect().get(name)
            if (now and now[0]) != before or name.removeprefix("chats/").removesuffix(".json") in self._busy():
                return False
            if name.startswith("chats/"):
                key = Path(name).stem
                file = config.TALKS_DIR / f"{key}.json"
                if data is None:
                    self.talk.throw(file)                        # it can be brought back in the Chat section
                else:
                    talk = self.unpack(key, data, now[1] if now else ())
                    file.parent.mkdir(parents=True, exist_ok=True)
                    self.talk._save(talk)
                if self.talk.open and self.talk.open["id"] == key:      # the copy in memory is old now
                    self.talk.open, self.talk.entries = None, []
            elif name.startswith("pictures/"):
                file = config.PICTURES_DIR / name.removeprefix("pictures/")
                if data is None:
                    self._throw(file)
                    self._throw(file.with_suffix(".json"))
                else:
                    about, picture = json.loads(data), (self.mirror / name).read_bytes()
                    if digest(picture) != about.pop("sha", ""):
                        raise ValueError("damaged picture")
                    file.parent.mkdir(parents=True, exist_ok=True)
                    if about:
                        file.with_suffix(".json").write_text(json.dumps(about, ensure_ascii=False), "utf-8")
                    saving = file.with_suffix(".saving")
                    saving.write_bytes(picture)
                    os.utime(saving, (time.time() - 10,) * 2)
                    saving.replace(file)
            else:
                text = (data or b"").decode("utf-8", "replace")
                (self.talk.set_memory(text.splitlines()) if name == "memory.txt" else self.talk.set_instructions(text))
        return True

    def _throw(self, file):
        """What another computer deleted stays in a folder here for 30 days, in case that was a mistake."""
        if file.exists():
            self.trash.mkdir(parents=True, exist_ok=True)
            os.utime(file)
            file.replace(self.trash / file.name)

    def _empty_trash(self):
        for file in self.trash.glob("*") if self.trash.exists() else ():
            if time.time() - file.stat().st_mtime > 30 * 86400:
                file.unlink(missing_ok=True)

    # ------------------------------------------------------------ one round
    def _merge(self, name, here, there):
        """The same thing was changed on both sides. Answers (what both get, a copy to keep beside it or None)."""
        if name == "memory.txt":
            lines = dict.fromkeys(there.decode("utf-8", "replace").splitlines() + here[0].decode("utf-8", "replace").splitlines())
            return ("\n".join(lines) + "\n").encode(), None
        if not name.startswith("chats/"):
            return here[0], None                                 # instructions and what is known about a picture: the last computer to speak wins
        mine, theirs = json.loads(here[0]), json.loads(there)
        a, b = mine["entries"], theirs.get("entries", [])
        same = lambda x, y: [(e.get("who"), e.get("text")) for e in x] == [(e.get("who"), e.get("text")) for e in y]
        if len(a) >= len(b) and same(a[:len(b)], b):             # one simply went on from the other
            return here[0], None
        if same(b[:len(a)], a):
            return there, None
        newer, older = (here[0], theirs) if mine["updated"] >= theirs["updated"] else (there, mine)
        older = {**older, "id": digest(json.dumps(older, sort_keys=True).encode())[:16], "title": f"{older['title'][:60]} (other version)", "pinned": False}      # the same id every time, so that trying again makes no second copy
        return newer, json.dumps(older, sort_keys=True, ensure_ascii=False, indent=0).encode()

    def _fetch(self, address, ask):
        """Makes the folder the same as the cloud. False: there is nothing yet."""
        if self.way:
            return self.way.pull()
        if not (self.mirror / ".git").exists():
            self.mirror.mkdir(parents=True, exist_ok=True)
            self.git("init", "-q", "-b", "main")
        for lock in (self.mirror / ".git").glob("*.lock"):       # left by a round that was cut off
            if time.time() - lock.stat().st_mtime > 60:
                lock.unlink(missing_ok=True)
        self.git("config", "user.name", "Curlicue")
        self.git("config", "user.email", "curlicue@localhost")
        branches = self.git("ls-remote", "--heads", address, ask=ask, seconds=300 if ask else 40)
        there = "refs/heads/main" in branches
        if there:
            self.git("fetch", "-q", "--depth", "1", address, "+refs/heads/main:refs/remotes/cloud/main", seconds=900)
            self.git("checkout", "-q", "-f", "-B", "main", "refs/remotes/cloud/main", seconds=300)
        else:
            for part in self.mirror.iterdir():                   # an empty repository, maybe a new one: everything is sent
                if part.name != ".git":
                    shutil.rmtree(part) if part.is_dir() else part.unlink()
            self.git("update-ref", "-d", "HEAD")
        self.git("clean", "-q", "-f", "-d")
        return there

    def _round(self, address, ask):
        agreed = self._agreed()
        self._choose(address)
        old = agreed["items"] if self._fetch(address, ask) and agreed["address"] == address else {}
        here, cloud, blocked = self.collect(), self._cloud(), {f"chats/{key}.json" for key in self._busy()}
        blocked |= self.unsure
        for name in self.kept & set(cloud):                      # "keep on this PC only" takes it out of the cloud, and leaves it here
            self._put(name, None)
        blocked |= self.kept
        meant = {**self._meant(here), **{n: round(time.time()) for n in self.kept & set(old)}}
        gone = lambda side: sum(name not in side and name not in blocked and name not in meant for name in old)
        # Half of everything vanished at once: that is a lost folder or a new repository, not somebody cleaning up. Then it is brought back
        if old and gone(here) > max(8, len(old) / 2):
            old = {n: s for n, s in old.items() if n in here}
        if old and gone(cloud) > max(8, len(old) / 2):
            old = {n: s for n, s in old.items() if n in cloud}
        new, changed = {n: s for n, s in old.items() if n in blocked - self.kept}, 0
        for name in sorted({*here, *cloud, *old} - blocked):
            mine, theirs, before = here.get(name), cloud.get(name), old.get(name)
            a, b = mine and digest(mine[0]), theirs and digest(theirs)
            try:
                if a == b:
                    result = a
                elif a == before:                                # changed or deleted elsewhere
                    result = b if self._take(name, theirs, mine and mine[0]) else before
                    changed += 1
                elif b == before:                                # changed or deleted here
                    self._put(name, mine)
                    result = a
                elif not mine:                                   # deleted on one side and changed on the other: the change is worth more
                    result = b if self._take(name, theirs, None) else before
                    changed += 1
                elif not theirs:
                    self._put(name, mine)
                    result = a
                elif name.startswith("pictures/") and json.loads(mine[0]).get("sha") != json.loads(theirs).get("sha"):      # two computers drew in the same second
                    file = config.PICTURES_DIR / name.removeprefix("pictures/")
                    other = file.with_stem(f"{file.stem} {self.name}")
                    file.replace(other)
                    if file.with_suffix(".json").exists():
                        file.with_suffix(".json").replace(other.with_suffix(".json"))
                    self._take(name, theirs, None)
                    result, changed = b, changed + 1
                else:
                    both, copy = self._merge(name, mine, theirs)
                    blobs = {**mine[1]}
                    if copy:
                        key = json.loads(copy)["id"]
                        spare = f"chats/{key}.json"
                        self._put(spare, (copy, blobs))
                        self._take(spare, copy, None)
                        new[spare] = digest(copy)
                    self._put(name, (both, blobs))
                    if both != mine[0] and not self._take(name, both, mine[0]):
                        self._put(name, None if theirs is None else (theirs, {}))
                        both = None
                    result, changed = digest(both) if both else before, changed + 1
            except (ValueError, KeyError, TypeError, AttributeError):      # something in the cloud that is no chat and no picture: leave it alone, on both sides
                result = before
            if result:
                new[name] = result
        self._sweep()
        meant = {n: t for n, t in meant.items() if n not in new}
        if meant:
            (self.mirror / "deleted.json").write_text(json.dumps(meant, sort_keys=True, indent=0), "utf-8")
        else:
            (self.mirror / "deleted.json").unlink(missing_ok=True)
        (self.mirror / "README.md").write_text(ABOUT, "utf-8")
        self._tell_device()
        self._send(address, ask)
        self.gone.clear()
        self.answers = None
        self._agree(address, new)
        return changed

    def _send(self, address, ask):
        if self.way:
            if self.way.push(lambda: not self.replaced()):
                self.news()
            return
        self.git("add", "-A", seconds=300)
        if self.git("status", "--porcelain"):
            if self.public(address):
                raise CommandError("That repository is public: everybody could read your chats. Make it private first. Nothing was sent.")
            self.git("commit", "-q", "-m", f"From {self.name}", seconds=120)
            if self.replaced():
                raise CommandError("A newer copy of Curlicue is running. This one sends nothing any more.")
            self.git("push", "-q", address, "main:main", ask=ask, seconds=1800)

    def _device(self):
        """This computer's own file: (sign, contents), or None."""
        try:
            said = self.report and self.report()
        except (OSError, ValueError, KeyError, TypeError):
            return None                                          # the chats are worth more than this
        return said and (said["id"], json.dumps(said, sort_keys=True, ensure_ascii=False, indent=0).encode())

    def _tell_device(self):
        if said := self._device():
            file = self.mirror / "devices" / f"{said[0]}.json"
            file.parent.mkdir(exist_ok=True)
            file.write_bytes(said[1])
        if self.answers and not self.way:
            file = self.mirror / "answers" / f"{self.answers[0]}.json"
            file.parent.mkdir(exist_ok=True)
            file.write_bytes(self.answers[1])
        for key in self.gone:
            for folder in ("devices", "answers"):
                (self.mirror / folder / f"{key}.json").unlink(missing_ok=True)

    def others(self):
        """The user's other computers, as they were in the last round."""
        own, found = self._device(), []
        for file in sorted((self.mirror / "devices").glob("*.json"))[:50] if self.address() else ():
            try:
                other = devices.read(file.read_bytes())
            except OSError:
                continue
            if other and other["id"] == file.stem and own and other["id"] != own[0]:
                found.append(other)
        return found

    def forget_device(self, key):
        """A computer that is gone. If it is not, it writes itself down again."""
        if not devices.SIGN.fullmatch(str(key)):
            raise CommandError("There is no such computer.")
        self.gone.add(key)
        self.run()

    def _meant(self, here):
        """{chat or picture: when} of those that somebody deleted on purpose. Many at once would otherwise look like a lost folder, here and on the other computers."""
        try:
            found = json.loads((self.mirror / "deleted.json").read_text("utf-8"))
            found = {str(n): float(t) for n, t in found.items() if (re.fullmatch(r"chats/[0-9a-f]{16}\.json", str(n)) or (str(n).startswith("pictures/") and PICTURE.fullmatch(str(n)[9:]))) and time.time() - float(t) < 90 * 86400}
        except (OSError, ValueError, TypeError, AttributeError):
            found = {}
        for row in self.talk.deleted():
            if f"chats/{row['id']}.json" not in here:
                found.setdefault(f"chats/{row['id']}.json", round(row["when"]))
        for name, when in () if self.way else ImageRoom.deleted().items():
            if f"pictures/{name}" not in here:
                found.setdefault(f"pictures/{name}", round(when))
        return found

    def _sweep(self):
        """Pictures that belong to no chat any more."""
        used = set()
        for file in (self.mirror / "chats").glob("*.json") if (self.mirror / "chats").exists() else ():
            used |= {m[0] for m in BLOB.finditer(file.read_text("utf-8", "replace"))}
        for file in (self.mirror / "blobs").glob("*") if (self.mirror / "blobs").exists() else ():
            if file.name not in used:
                file.unlink()

    @staticmethod
    def public(address):
        """Can anybody read this repository without signing in?"""
        if "://" not in address:
            return False
        plain = re.sub(r"//[^/@]+@", "//", address)
        plain = plain if plain.endswith(".git") else plain + ".git"
        try:
            with urllib.request.urlopen(f"{plain}/info/refs?service=git-upload-pack", timeout=20) as answer:
                return answer.status == 200
        except urllib.error.HTTPError as error:
            if error.code in (401, 403, 404):
                return False
            raise Offline from None                              # not sure: then nothing is sent
        except OSError:
            raise Offline from None

    def run(self, address="", ask=False):
        """One whole round. Answers whether it worked."""
        address = address or self.address()
        if not address or self.replaced():
            return False
        if not self.git_program and not address.startswith(vault.MARK):
            raise CommandError("This needs Git for Windows: git-scm.com")
        with self.lock:
            if self.replaced():                                  # it started while this one waited for its turn
                return False
            self._show(state="working", problem="", detail="")
            try:
                for turn in range(4):
                    try:
                        changed = self._round(address, ask)
                        break
                    except OSError as error:                     # another computer sent something in the same moment
                        if turn == 3 or not re.search(r"rejected|fetch first|non-fast-forward|cannot lock ref|failed to push", str(error)):
                            raise
                self._empty_trash()
                self.sent = self._signs()
                self._show(state="ok", last=time.time(), changed=changed, crowded=False, long=self.long, **(self.way.sizes if self.way else {}))
                return True
            except vault.Closed as error:
                self._forget()
                self._show(state="off", problem=str(error))
            except (Offline, vault.Unreachable, subprocess.TimeoutExpired):
                self._show(state="waiting", problem="No connection. It goes on by itself later.")
            except CommandError as error:
                self._show(state="failed", problem=str(error), crowded=isinstance(error, vault.Full))
            except OSError as error:
                text = str(error)
                refused = re.search(r"Authentication|could not read (Username|Password)|terminal prompts disabled|Repository not found|403|Cannot prompt|user interactivity", text, re.I)
                self._show(state="failed", problem="It cannot get into that repository. Check the address, and press Connect to sign in again." if refused else "It did not work just now. Nothing is lost, and it is tried again by itself.", detail=" ".join(text.split())[-500:])
            return False

    # ------------------------------------------------------------ what the user does
    def connect(self, address):
        """The first time, with a sign-in window if git needs one. "new": a place on the server of Curlicue. A code: the place of another computer."""
        if address == "new" or not re.search(r"[/:\\]", address):
            try:
                address = vault.new_address() if address == "new" else vault.accept(address)
            except vault.Unreachable:
                raise CommandError("There is no connection just now. Try again later.") from None
            if not self.run(address):
                self._choose(self.address())
                raise CommandError(self.state["problem"] or "That did not work. Try it once more.")
            return
        address = tidy(address)
        try:
            if self.public(address):
                raise CommandError("That repository is public: everybody could read your chats. Make it private first. Nothing was sent.")
        except Offline:
            raise CommandError("There is no connection to that address.") from None
        if not self.run(address, ask=True):
            raise CommandError(self.state["problem"])

    def disconnect(self):
        """Stops syncing here. What is here stays, and so does the cloud."""
        with self.lock:
            self._forget()
            self._show(state="off", problem="")

    def _forget(self):
        def writable(work, path, _):                             # git writes its files read-only
            os.chmod(path, 0o600)
            work(path)
        for folder in ("cloud", "vault"):
            try:
                shutil.rmtree(self.folder / folder, onexc=writable)
            except OSError:
                pass                                             # what is left is cleaned when it is connected again
        self.file.unlink(missing_ok=True)

    def _own(self):
        """The address on the server of Curlicue."""
        address = self.address()
        if not address.startswith(vault.MARK):
            raise CommandError("This is only for sync with the server of Curlicue.")
        return address

    def code(self):
        """Lets one more computer in."""
        try:
            return vault.offer(self._own())
        except vault.Unreachable:
            raise CommandError("There is no connection just now. Try again later.") from None

    def recovery(self):
        return vault.recovery(self._own())

    def email(self, said=None):
        """Links the place on the server to an address for mail, see vault.py."""
        try:
            vault.Vault(self._own(), self.folder / "vault").email(said)
        except vault.Unreachable:
            raise CommandError("There is no connection just now. Try again later.") from None
        if not said or "code" in said:
            self._show(email=bool(said))

    def make_room(self, sure=False):
        """The oldest chats stay on this PC only, until a third of the place is free. First it only says which."""
        self._own()
        full, out = self.state.get("full") or 10 * 2**20, []
        with self.lock:
            here = {name: data for name, (data, _) in self.collect().items()}
            sizes = {name: self.way.size(name, data) for name, data in here.items()}
            chats = sorted((t for n, d in here.items() if n.startswith("chats/") for t in [json.loads(d)]), key=lambda t: (bool(t.get("pinned")), t.get("updated", 0)))
            left = sum(sizes.values())
            while chats[1:] and left > full * 2 / 3:             # the last one that was used is never among them
                out.append(chats.pop(0))
                left -= sizes[f"chats/{out[-1]['id']}.json"]
        if sure:
            for talk in out:
                self.talk.keep_here(talk["id"], True)
            self.run()
        return {"chats": len(out), "until": max((t.get("updated", 0) for t in out), default=0)}

    def delete_all(self):
        """Nothing stays on the server. The chats stay on every computer, and the other ones stop as well."""
        with self.lock:
            try:
                vault.Vault(self._own(), self.folder / "vault").delete()
            except vault.Unreachable:
                raise CommandError("There is no connection just now, so nothing was deleted. Try again later.") from None
            self._forget()
            self._show(state="off", problem="")

    def forget_history(self):
        """Old versions and deleted chats stay in the history of a repository. This leaves only what there is now."""
        if self.address().startswith(vault.MARK):
            raise CommandError("There is no history here: the server keeps only what there is now.")
        if not self.run():
            raise CommandError(self.state["problem"] or "Connect a repository first.")
        with self.lock:
            try:
                now = self.git("rev-parse", "HEAD")
                alone = self.git("commit-tree", "HEAD^{tree}", "-m", f"From {self.name}")
                self.git("push", "-q", f"--force-with-lease=main:{now}", self.address(), f"{alone}:refs/heads/main", seconds=600)
                self.git("update-ref", "refs/heads/main", alone)
            except (Offline, OSError, subprocess.SubprocessError) as error:
                raise CommandError("There is no connection just now. Try again later." if isinstance(error, Offline) else "The history could not be cleaned just now. Nothing was changed. Try again in a minute.") from None

    # ------------------------------------------------------------ by itself
    def _signs(self):
        """Changes when something here changed. Cheap enough to look at all the time."""
        signs = []
        for folder, pattern in ((config.TALKS_DIR, "*.json"), (config.TALKS_DIR, "*.txt"), *(() if self.address().startswith(vault.MARK) else ((config.PICTURES_DIR, "*.png"),))):
            for file in folder.glob(pattern) if folder.exists() else ():
                try:
                    info = file.stat()
                    signs.append((file.name, info.st_mtime_ns, info.st_size))
                except OSError:
                    pass
        return hash((tuple(sorted(signs)), self._device(), self.answers))

    def replaced(self):
        """Whether a newer copy of the app has started on the same data. Then what this one knows is old, and it must not send anything any more."""
        try:
            return bool(self.turn) and (self.folder / "turn").read_text("utf-8") != self.turn
        except OSError:
            return False

    def watch(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        self.turn = uuid.uuid4().hex
        (self.folder / "turn").write_text(self.turn, "utf-8")

        def look():
            seen, visited = None, 0.0
            while not self.closing.is_set() and not self.replaced():                     # after an update the old program waits for the new one: its results are old
                try:
                    if self.address():
                        signs = self._signs()
                        if (signs != seen and not self.talk.working) or time.time() - visited > EVERY or self.hurry.is_set():
                            self.hurry.clear()
                            self.run()
                            seen, visited = self._signs(), time.time()
                except (CommandError, OSError, subprocess.SubprocessError) as error:
                    self._show(state="failed", problem=str(error))
                    visited = time.time()
                self.hurry.wait(LOOK)
        threading.Thread(target=look, daemon=True).start()

    def last_call(self, seconds=10):
        """When the app closes: sends what is new, but never keeps the computer waiting for long."""
        self.closing.set()
        self.hurry.set()
        if self.address() and self._signs() != self.sent:
            thread = threading.Thread(target=self.run, daemon=True)
            thread.start()
            thread.join(seconds)
