"""Private mode: the corner switch of Chat and Image. Works with every model and keeps everything in memory only.

Nothing here writes to the job store, to a chat file or to a log, and nothing goes online. It does not read the user's memory or instructions either.
The one file that must exist for a moment is a picture that is just made: it goes into PRIVATE_DIR, is read into memory and is deleted at once.
fire() forgets everything. Leaving private mode and closing the app do the same.
"""
import random
import secrets
import time
from collections import ChainMap

import config
from harness import contexts, effort, extras
from harness.easel import LETTERS, SIZES, VIDEO_SIZES, check_more, check_picture, check_wish, draw, improved, painters, told, writers
from harness.files import CommandError
from harness.room import FAILED, Room, with_pictures
from harness.talk import FILE_LETTERS, TalkRoom

CHAT = "private"                                                 # the window knows the one private conversation by this name


class PrivateRoom(Room):
    kind = "private"
    told = False

    def __init__(self, tell=lambda message: None, agent=None):
        super().__init__(tell, agent, ChainMap(contexts.Catalogue(), config.PRIVATE_MODELS))
        self.models.private = True                               # see ModelManager._strata
        self.pictures, self.data = [], {}                        # what is known about each picture, newest first, and the pictures themselves
        self.trouble = {}
        self.drawing, self.now, self.problem, self.better = False, {}, "", None
        self._empty_folder()                                     # left behind if the computer went off in the middle of a picture

    @staticmethod
    def choices():
        """Every model of the Chat section, and those that are linked for private mode only."""
        return [c for c in TalkRoom.choices() if not config.MODELS[c["key"]].engine] + [{"key": k, "name": m.name, "about": m.about, "sees": m.mmproj is not None, "context": m.context, "room": m.context - config.REPLY_ROOM.get(k, 4096),
                                      "thinks": m.can_think, "effort": effort.choices(m), "ready": m.path.exists() and (m.program or config.LLAMA_SERVER).exists(), "only": True} for k, m in config.PRIVATE_MODELS.items()]

    def view(self):
        with self.lock:
            talk = {"id": CHAT, "title": "Private chat", "updated": self.visit, "entries": [dict(e) for e in self.entries]}
            return {"tools": extras.choices(private=True), "eye": self.eye(), "talks": [], "models": self.choices(), "talk": talk, "working": self.working and not self.drawing, "busy": self.working, "status": self.status, "meter": self.meter, "holds": bool(self.entries or self.pictures)}

    def easel(self):
        with self.lock:
            return {"pictures": [dict(p) for p in self.pictures], "working": self.working and self.drawing, "status": self.status, "meter": self.meter, "now": dict(self.now), "problem": self.problem, "trouble": self.trouble, "better": self.better, "letters": LETTERS, "writers": writers(), "models": painters(), "sizes": SIZES, "video_sizes": VIDEO_SIZES,
                    "holds": bool(self.entries or self.pictures)}

    def check_free(self):
        """What was begun outside goes on to its end: nothing of it gives way to a private question."""
        if any(room.working for room in self.others):
            raise CommandError("Something from outside private mode is still running, and it is not cut off for this. Wait until it is ready, or leave private mode and stop it there.")
        super().check_free()

    # ------------------------------------------------------------ talking
    def _choice(self, model):
        choice = next((c for c in self.choices() if c["key"] == model), None)
        if not choice or not choice["ready"]:
            raise CommandError(config.LINK_ONE if config.NO_MODELS else "Pick a model first.")
        return choice

    def _answer(self, choice, thinking, tools=()):
        """Call this with the lock held. The question is the last entry."""
        last = self.entries[-1]
        TalkRoom.mark_long(last.get("files", []), sum(len(e.get("text", "")) + sum(len(f["text"]) for f in e.get("files", []) if not f.get("long")) for e in self.entries[:-1]) // 4, choice["room"])
        if (len(last.get("text", "")) + sum(len(f["text"]) for f in last.get("files", []) if not f.get("long"))) // 4 > choice["room"]:
            raise CommandError("That is too long for this model. Send less, or pick one with more room.")
        self.entries.append({"who": "model", "model": choice["name"], "text": ""})
        self.drawing, self.tools = False, tuple(t for t in extras.valid(tools) if t in extras.TOOLS and t not in extras.NOT_PRIVATE)
        self._begin(self._talk, choice["key"], effort.chosen(thinking, self.models.catalogue[choice["key"]]))

    def send(self, text, model, thinking=False, image="", files=(), images=(), tools=()):
        text, images = str(text).strip(), [i for i in (image, *images) if i]
        files = [{"name": str(f["name"])[:120], "text": str(f["text"])} for f in files]
        if sum(len(f["text"]) for f in files) > FILE_LETTERS:
            raise CommandError(f"That is too much text for the model at once. {FILE_LETTERS:,} letters fit.")
        if not text and not images and not files:
            raise CommandError("Type something first.")
        choice = self._choice(model)
        TalkRoom.check_pictures(self, images, choice)
        with self.lock:
            self.check_free()
            self.entries.append({"who": "you", "text": text, **with_pictures(images), **({"files": files} if files else {})})
            try:
                self._answer(choice, thinking, tools)
            except CommandError:
                self.entries.pop()
                raise
        self._show(changed=True)
        return {"id": CHAT}

    def again(self, model, thinking=False, tools=()):
        choice = self._choice(model)
        with self.lock:
            self.check_free()
            if not any(e["who"] == "you" for e in self.entries):
                raise CommandError("There is nothing to answer.")
            while self.entries[-1]["who"] == "model":
                self.entries.pop()
            self._answer(choice, thinking, tools)
        self._show(changed=True)

    def edit(self, index, text, model="", thinking=False, tools=()):
        """The same as in the Chat section: the user's own message is answered again, the model's stays as it now is."""
        text, index = str(text).strip(), int(index)
        if not text:
            raise CommandError("The message cannot be empty.")
        with self.lock:
            if self.working:
                raise CommandError("It is still busy. Press Stop first.")
            if not 0 <= index < len(self.entries):
                raise CommandError("That message is gone.")
            entry = self.entries[index]
            if entry["who"] == "model" or entry.get("summary"):
                entry.update(text=text, edited=True)
                entry.pop("thinking", None)
                for part in FAILED:
                    entry.pop(part, None)
            else:
                choice = self._choice(model)
                self.check_free()
                entry["text"] = text
                entry.pop("seen", None)
                del self.entries[index + 1:]
                self._answer(choice, thinking, tools)
        self._show(changed=True)

    def cut(self, index, after=False, back=False):
        with self.lock:
            if self.working:
                raise CommandError("It is still busy. Press Stop first.")
            self._uncut(CHAT, self.entries) if back else self._cut(CHAT, self.entries, index, after)
        self._show(changed=True)

    def carry_on(self, entries):
        """Goes on with a copy of a saved chat. The saved one stays as it is."""
        with self.lock:
            if self.working:
                raise CommandError("It is still busy. Press Stop first.")
            self.entries = [e for e in entries if e.get("text") or e.get("image") or e.get("files")]
        self._show(changed=True)

    # ------------------------------------------------------------ drawing
    def make(self, prompt, model="", shape="square", count=1, seed=None, size="small", **more):
        prompt, model, count = check_picture(prompt, model, shape, size, count)
        kind = config.PICTURE_MODELS[model]
        more = check_more(kind, **more)
        seed = random.randrange(2**31) if seed is None else int(seed) % 2**31
        with self.lock:
            self.check_free()
            self.drawing, self.problem = True, ""
            self.now = {"prompt": prompt, "shape": shape, "size": size, "count": count, "number": 1, "begun": time.time(), "started": time.time()}
            self._begin(self._draw, prompt, kind, shape, size, count, seed, more)
        self._show(changed=True)

    def improve(self, prompt, mode="draw", model="", painter="", photo="", marked=""):
        wish = check_wish(prompt, mode, model, painter, photo, marked)
        with self.lock:
            self.check_free()
            self.drawing, self.problem, self.now, self.better = True, "", {"improving": True, "started": time.time()}, None
            self._begin(self._improve, *wish)
        self._show(changed=True)

    def _improve(self, visit, stop, *wish):
        text = improved(self.models, *wish, stop)
        with self.lock:
            if visit == self.visit:
                self.better = {"text": text, "of": wish[0]}

    def _draw(self, visit, stop, prompt, kind, shape, size, count, seed, more):
        for number in range(count):
            name, turn = f"{secrets.token_hex(8)}.{'webm' if kind.makes == 'video' else 'png'}", (seed + number) % 2**31
            with self.lock:
                if visit != self.visit:
                    return
                self.now.update(number=number + 1, started=time.time())
            config.PRIVATE_DIR.mkdir(parents=True, exist_ok=True)
            file = config.PRIVATE_DIR / name
            try:
                made = draw(self.models, prompt, file, shape, size, turn, stop, kind, more, config.PRIVATE_DIR)
                data = file.read_bytes()
            finally:
                self._empty_folder()
            with self.lock:
                if visit != self.visit:
                    return
                self.data[name] = data
                self.pictures.insert(0, {"name": name, "prompt": prompt, "shape": shape, "size": size, "seed": turn, "seconds": made["seconds"], "model": kind.name, **told(kind, more)})
            self._show(changed=True)

    def delete(self, name):
        with self.lock:
            self.pictures = [p for p in self.pictures if p["name"] != name]
            self.data.pop(name, None)

    # ------------------------------------------------------------ what the shared part says
    def _show(self, **data):
        super()._show(id=CHAT, **data)

    def _note(self, text):
        if self.drawing:
            self.problem, self.trouble = "" if text == "Stopped." else text, {}
        else:
            super()._note(text)

    def _why(self, why):
        if self.drawing:
            self.trouble = why
        else:
            super()._why(why)

    def _clear(self, work):
        if self.drawing:
            self.problem = ""
            self.now.update(number=1, started=time.time())
        else:
            super()._clear(work)

    def fire(self):
        """Forgets everything and closes the model, so that its memory is gone too. Says honestly if something is left."""
        with self.lock:
            self.visit += 1
            self.stop.set()
            self.short = self.taken = None
            self.entries, self.pictures, self.data, self.now, self.better = [], [], {}, {}, None
            self.working, self.drawing, self.status, self.problem = False, False, "", ""
        ended = self._join()
        self.models.unload()
        left = self._empty_folder()
        self._show(changed=True)
        if left or not ended:
            raise CommandError("Not everything could be wiped yet. Press Wipe again.")

    @staticmethod
    def _empty_folder():
        """Overwrites and deletes what is in the folder. Returns how many files would not go."""
        left = 0
        for file in config.PRIVATE_DIR.glob("*") if config.PRIVATE_DIR.exists() else ():
            for _ in range(20):
                try:
                    size = file.stat().st_size
                    with open(file, "r+b") as out:
                        out.write(b"\0" * size)
                    file.unlink()
                    break
                except FileNotFoundError:
                    break
                except OSError:
                    time.sleep(0.1)
            left += file.exists()
        return left
