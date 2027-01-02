"""The Other section: music from a description and words to sing, and 3D models from a picture. On the PC only.

Each kind has a program and a model of its own, one version that was tried out, which count only with the right fingerprint. They are fetched when somebody asks for them.
"""
import contextlib
import base64
import json
import os
import random
import re
import secrets
import shutil
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path

import config
from harness import monitor, speeds
from harness.ears import EarStore
from harness.easel import BIN_DAYS, WAITING, _png
from harness.files import CommandError, inside, real, swap, read as read_file
from harness.makers import MAKERS
from harness.room import Room

KINDS = {".wav": "audio/wav", ".glb": "model/gltf-binary"}
WORDS, SONG = 1000, 4000                                         # letters: what the music is like, and what is sung


class OtherStore(EarStore):
    """Fetches the program and the model for one kind of thing."""
    TYPE = "makers"

    def ready(self, kind=""):
        return MAKERS[kind].ready() if kind else all(m.ready() for m in MAKERS.values())

    def install(self, kind=""):
        if kind not in MAKERS:
            raise CommandError("There is no such thing to fetch.")
        if MAKERS[kind].ready():
            raise CommandError("That is ready already.")
        self._begin(kind)

    def _install(self, kind):
        maker = MAKERS[kind]
        files = [f for f in (maker.engine, *maker.files) if not (maker.program if f is maker.engine else maker.folder / f["name"]).exists()]
        whole, before, begun = sum(f["size"] for f in files), 0, time.monotonic()
        maker.folder.mkdir(parents=True, exist_ok=True)
        config.APPS_DIR.mkdir(parents=True, exist_ok=True)
        have = sum(p.stat().st_size for f in files if (p := maker.folder / f"{f['name']}.part").exists())
        for place, needed in ((maker.folder, whole - have + 2**30), (config.APPS_DIR, 2**30)):
            if (free := shutil.disk_usage(place).free) < needed:
                raise CommandError(f"There is too little room on the drive. This needs {needed / 1e9:.0f} GB, and {free / 1e9:.0f} GB is free.")
        for file in files:
            if file is maker.engine:
                box = config.APPS_DIR / f"{maker.program.parent.name}.new"
                box.mkdir(exist_ok=True)
                self._fetch(file, box / file["name"], before, whole, begun)
                self._engine(maker, box / file["name"], box)
            else:
                self._fetch(file, maker.folder / file["name"], before, whole, begun)
            before += file["size"]

    def _engine(self, maker, packed, box):
        target = maker.program.parent
        if target.exists() and any(target.iterdir()):            # something of the user's own
            raise CommandError(f"There is a folder {target} already, without {maker.program.name} in it. Move it away first.")
        with tempfile.TemporaryDirectory(dir=box, ignore_cleanup_errors=True) as folder:
            with zipfile.ZipFile(packed) as z:
                z.extractall(folder)                             # leaves out ".." and drive letters by itself
            program = next(Path(folder).rglob(maker.program.name), None)
            if not program:
                raise CommandError("The download does not hold the program, so it was not used.")
            ran = subprocess.run([str(program), "--help"], capture_output=True, stdin=subprocess.DEVNULL, timeout=60, creationflags=subprocess.CREATE_NO_WINDOW)
            if len(ran.stdout + ran.stderr) < 200:               # not every program says 0 after its help
                raise CommandError("The program was downloaded but does not start. Run the installer of Curlicue again: it brings a part of Windows that may be missing.")
            if target.exists():
                target.rmdir()
            self._move(program.parent, target)
        shutil.rmtree(box, ignore_errors=True)


def _clean(text, most, what):
    text = "\n".join(line.rstrip() for line in str(text).replace("\0", "").replace("\r", "").strip().split("\n"))
    if len(text) > most:
        raise CommandError(f"That is {len(text):,} characters, and {what} takes at most {most:,}. Make it shorter.")
    return text


class OtherRoom(Room):
    kind = "other"

    def __init__(self, tell=lambda message: None, agent=None):
        super().__init__(tell, agent, config.MODELS)
        self.trouble, self.now, self.problem = {}, {}, ""

    @staticmethod
    def things():
        found, made = [], {}
        for maker in MAKERS.values():
            for file in maker.made.glob(f"*{maker.ending}") if maker.made.exists() else ():
                try:
                    about = read_file(file.with_suffix(".json"))
                except (OSError, ValueError):
                    about = {}
                made[file.name] = file.stat().st_mtime_ns
                found.append({**about, "name": file.name, "kind": maker.key, "mb": round(file.stat().st_size / 1e6, 1), "picture": file.with_suffix(".png").exists()})
        number = lambda name: int(m[1]) if (m := re.search(r" \((\d+)\)\.\w+$", name)) else 1      # the second of the same moment
        return sorted(found, key=lambda t: (t["name"][:19], number(t["name"]), made[t["name"]]), reverse=True)[:300]      # FOUND: a song and a 3D model of the same second, and the window never showed the newer one

    def view(self):
        card = monitor.own_card()
        with self.lock:
            return {"things": self.things(), "makers": [{"key": m.key, "ready": m.ready(), "gb": round(m.size() / 1e9, 1), "lengths": list(m.lengths), "levels": list(m.levels), "fits": m.fits(card), "licence": m.licence} for m in MAKERS.values()],
                    "queued": [{"key": q["key"], "title": q["prompt"]} for q in self.queue], "working": self.working, "status": self.status, "meter": self.meter, "now": self.now,
                    "problem": self.problem, "trouble": self.trouble, "words": WORDS, "song": SONG}

    def make(self, kind, prompt="", lyrics="", seconds=0, picture="", level="", seed=None, wait=False):
        """wait: when something else is running, it begins after that. Answers {"queued": key} then."""
        maker = MAKERS.get(kind)
        if not maker:
            raise CommandError("Pick what to make first.")
        if not maker.ready():
            raise CommandError("What this needs is not downloaded yet.")
        item = {"key": secrets.token_hex(6), "kind": kind, "prompt": " ".join(_clean(prompt, WORDS, "this").split()), "seed": random.randrange(2**31) if seed is None else int(seed) % 2**31}
        if kind == "music":
            if len(item["prompt"]) < 3:
                raise CommandError("Say what the music is like first.")
            item |= {"lyrics": _clean(lyrics, SONG, "a song"), "seconds": min(maker.lengths, key=lambda s: abs(s - float(seconds or maker.lengths[0])))}
        else:
            if not picture:
                raise CommandError("Choose a picture first.")
            item |= {"start": _png(picture, "picture"), "level": level if level in maker.levels else maker.levels[0]}
        with self.lock:
            try:
                if self.queue:
                    raise CommandError("A model is still busy. Press Stop first.")
                self.check_free()
            except CommandError:
                if not wait:
                    raise
                if len(self.queue) >= WAITING:
                    raise CommandError(f"{WAITING} are waiting already. Take one out, or wait for the next.") from None
                self._line_up(item)
            else:
                item["key"], self.problem = "", ""
                self._serve(item)
        self._show(changed=True)
        return {"queued": item["key"]}

    def _serve(self, item):
        """What the one before could not do stays to be read, so the problem is not wiped here."""
        maker = MAKERS[item["kind"]]
        if not maker.ready():
            self.problem, self.trouble = f"What this needs is not here any more, so this was not made: {item['prompt'][:80] or maker.noun}", {}
            return self._show(changed=True)
        self.now = {"kind": item["kind"], "prompt": item["prompt"], "begun": time.time()}
        self._begin(self._make, item)
        return None

    def _make(self, visit, stop, item):
        maker, begun = MAKERS[item["kind"]], time.monotonic()
        maker.made.mkdir(parents=True, exist_ok=True)
        name = stamp = time.strftime("%Y-%m-%d %H.%M.%S")
        for again in range(2, 100):
            if not any(maker.made.glob(f"{name}.*")):
                break
            name = f"{stamp} ({again})"
        what = maker.measure(item)
        usual = speeds.finishing(what)                           # how long it took the last time, all in all

        def hear(words, part):
            self.status, self.meter = words, {"phase": "making", "part": round(part, 3), **({"left": max(1, round(usual - (time.monotonic() - begun)))} if usual and usual > time.monotonic() - begun else {})}
            self._show(status=self.status, meter=self.meter)
        with tempfile.TemporaryDirectory(prefix="curlicue-") as folder:
            file = Path(folder) / f"made{maker.ending}"
            if "start" in item:
                (Path(folder) / "start.png").write_bytes(item["start"])
            self.models.make_other(maker, item, file, Path(folder), stop, hear)
            took = time.monotonic() - begun
            about = {"prompt": item["prompt"], "seed": item["seed"], "seconds": round(took, 1), **{k: item[k] for k in ("lyrics", "level") if item.get(k)}, **({"seconds_long": item["seconds"]} if "seconds" in item else {})}
            try:
                (maker.made / f"{name}.json").write_text(json.dumps(about), "utf-8")
                if "start" in item:
                    (maker.made / f"{name}.png").write_bytes(item["start"])
                shutil.move(file, maker.made / f"{name}.part")
                (maker.made / f"{name}.part").replace(maker.made / f"{name}{maker.ending}")      # last: only then it is shown
            except OSError:                                      # a full drive: half a song is not shown as a whole one
                for end in (".json", ".png", ".part"):
                    with contextlib.suppress(OSError):
                        (maker.made / f"{name}{end}").unlink(missing_ok=True)
                raise
        speeds.note_finishing(what, took)
        self._show(changed=True)

    def _from_model(self, kind, data):
        """What it says about loading and unloading is for the other rooms. Here the program tells its own steps."""

    def _note(self, text):
        self.problem, self.trouble = "" if text == "Stopped." else text, {}

    def _why(self, why):
        self.trouble = why

    def _clear(self, work):
        self.problem = ""
        self.now["begun"] = time.time()

    @staticmethod
    def _place(name):
        maker = next((m for m in MAKERS.values() if str(name).endswith(m.ending)), None)
        if not maker or Path(str(name)).name != str(name):
            raise CommandError("That is gone.")
        return maker.made

    def _file(self, name):
        folder = self._place(name)
        file = real(folder / str(name))
        if not inside(file, real(folder)) or not file.is_file():
            raise CommandError("That is gone.")
        return file

    def data(self, name):
        return self._file(name).read_bytes()

    def picture(self, name):
        """The picture that a 3D model was made from."""
        return self._file(name).with_suffix(".png").read_bytes()

    def delete(self, names):
        """Puts them away for 30 days, in case it was a mistake."""
        for file in [self._file(name) for name in names]:        # first all of them are looked at
            bin_ = file.parent / "deleted"
            bin_.mkdir(exist_ok=True)
            for part in (file.with_suffix(".json"), file.with_suffix(".png"), file):
                with contextlib.suppress(FileNotFoundError):     # another window was quicker
                    os.utime(part)                               # the 30 days start now
                    swap(part, bin_ / part.name)
        self.tidy()
        self._show(changed=True)

    def restore(self, names):
        for name in names:
            folder = self._place(name)
            file = folder / "deleted" / str(name)
            if not file.is_file():
                raise CommandError("That is not there any more.")
            for part in (file.with_suffix(".json"), file.with_suffix(".png"), file):
                if part.exists() and not (folder / part.name).exists():
                    swap(part, folder / part.name)
        self._show(changed=True)

    @staticmethod
    def tidy():
        """What was put away more than 30 days ago goes for good."""
        for maker in MAKERS.values():
            for file in (maker.made / "deleted").glob("*.*"):
                try:
                    if time.time() - file.stat().st_mtime > BIN_DAYS * 86400:
                        file.unlink()
                except OSError:
                    continue

    def close(self):
        self.closing = True
        self.stop.set()
        self._join()
