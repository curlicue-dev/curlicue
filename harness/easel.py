"""The Image section: describe a picture or a video and get it, or change a picture. They are saved in PICTURES_DIR, the same folder as the picture maker's."""
import base64
import binascii
import json
import random
import re
import tempfile
import time
from pathlib import Path

import config
from harness.files import CommandError, inside, real
from harness.models import ModelError
from harness.room import Room

SIZES = {"small": {"square": (512, 512), "wide": (768, 512), "tall": (512, 768)},
         "medium": {"square": (768, 768), "wide": (1024, 768), "tall": (768, 1024)},
         "large": {"square": (1024, 1024), "wide": (1216, 832), "tall": (832, 1216)}}      # never more dots than 1024 by 1024: that is what fits in memory

VIDEO_SIZES = {"small": {"square": (448, 448), "wide": (640, 384), "tall": (384, 640)},
               "medium": {"square": (640, 640), "wide": (832, 480), "tall": (480, 832)},
               "large": {"square": (960, 960), "wide": (1280, 704), "tall": (704, 1280)}}
KINDS = {".png": "image/png", ".webm": "video/webm"}
MOST = 12_000_000                                                # bytes of a picture to change


def size_of(shape, size="small", video=False):
    if shape == "large":                                         # how older pictures were saved
        shape, size = "square", "large"
    try:
        return (VIDEO_SIZES if video else SIZES)[size][shape]
    except (KeyError, TypeError):
        raise CommandError("Unknown shape or size.") from None


def painters():
    return [{"key": k, "name": p.name, "about": p.about, "ready": p.ready(), "makes": p.makes, "edit": p.edit, "strength": p.strength, "begins": p.begins, "seconds": list(p.seconds)} for k, p in config.PICTURE_MODELS.items()]


def check_picture(prompt, model, shape, size, count):
    """What a request for a picture must be, here and in private mode. Without a model it takes the first one."""
    prompt, model = " ".join(str(prompt).split()), model or config.PICTURES
    if not 3 <= len(prompt) <= 2000:
        raise CommandError("Describe the picture in a sentence or two.")
    size_of(shape, size)
    kind = config.PICTURE_MODELS.get(model)
    if not kind:
        raise CommandError("Pick a model first.")
    if not kind.ready():
        raise CommandError(config.LINK_ONE if config.NO_MODELS else f"{kind.name} is not downloaded yet.")
    return prompt, model, 1 if kind.makes == "video" else max(1, min(4, int(count)))


def _png(data, what):
    """A picture from the window, which makes a PNG of the right size out of whatever the user picked."""
    try:
        raw = base64.b64decode(str(data).removeprefix("data:image/png;base64,"), validate=True)
    except (binascii.Error, ValueError):
        raw = b""
    if not raw.startswith(b"\x89PNG\r\n\x1a\n") or len(raw) > MOST:
        raise CommandError(f"That {what} cannot be used.")
    return raw


def check_more(kind, start="", mask="", strength=None, seconds=0):
    """What comes with the words: a picture to change or to begin a video with, the part of it that may change, how much, and for how long."""
    more = {}
    if start:
        if kind.begins == "words" if kind.makes == "video" else not kind.edit:
            raise CommandError(f"{kind.name} cannot start from a picture.")
        more["start"] = _png(start, "picture")
    elif kind.makes == "video" and kind.begins == "picture":
        raise CommandError(f"{kind.name} needs a picture to begin with.")
    if kind.makes == "video":
        more["seconds"] = min(kind.seconds, key=lambda s: abs(s - float(seconds or kind.seconds[0])))
    elif start and kind.edit == "start":
        more["strength"] = max(0.1, min(1.0, float(strength) if strength is not None else max(kind.strength, 0.9) if mask else kind.strength))
        if mask:
            more["mask"] = _png(mask, "selection")
    return more


def draw(models, prompt, file, shape, size, seed, stop, kind, more, folder):
    """Makes one. What it starts from is only in this folder, and only while it is needed."""
    more, waste = dict(more), []
    try:
        for name in ("start", "mask"):
            if name in more:
                waste.append(Path(folder) / f"{name}-{file.stem}.png")
                waste[-1].write_bytes(more[name])
                more[name] = waste[-1]
        return models.make_image(prompt, file, *size_of(shape, size, kind.makes == "video"), seed=seed, stop=stop, kind=kind, **more)
    finally:
        for path in waste:
            path.unlink(missing_ok=True)


def told(kind, more):
    """What is kept about how it was made."""
    return {**({"seconds_long": more["seconds"]} if "seconds" in more else {}), **({"edited": True} if "start" in more and kind.makes == "picture" else {})}


# What makes a description better, for each way to use it
BETTER = {"draw": "Rewrite the description of a picture below, for a program that draws it. Keep everything the user asked for: the same subject, number, names, colours and style, and words in quotation marks letter by letter. "
                  "Add what is missing: where it is, how the picture is composed, the light, the colours and the materials. Write one paragraph of 40 to 90 words of plain, exact description.",
          "edit": "Rewrite the wish below for a program that changes a picture. Keep exactly what the user wants and add no other changes. Say clearly what changes, how it then looks, and that everything else stays as it is. One to three sentences.",
          "video": "Rewrite the description of a short video below, for a program that makes it. Keep everything the user asked for. Add what moves and how, what the camera does, the place and the light. It lasts a few seconds, so only one thing happens. "
                   "Write one paragraph of 40 to 90 words of plain, exact description."}


def writers():
    """The models that can improve a description, the smallest first: it is quick work."""
    ready = [m for m in config.MODELS.values() if m.chat_about and m.path.exists()]
    return [{"key": m.key, "name": m.name, "about": m.chat_about} for m in sorted(ready, key=lambda m: m.path.stat().st_size)]


def writer(wanted=""):
    keys = [w["key"] for w in writers()]
    if not keys:
        raise CommandError("This needs a model to talk to. Get one under Models.")
    return wanted if wanted in keys else keys[0]


def check_words(prompt):
    prompt = " ".join(str(prompt).split())
    if not 3 <= len(prompt) <= 2000:
        raise CommandError("Write a few words first.")
    return prompt


def improved(models, prompt, mode, model, stop):
    """A better description by a text model. It leaves the memory again, because the picture model needs it."""
    try:
        models.load(model, stop=stop)
        said = models.chat([{"role": "user", "content": f"{BETTER.get(mode, BETTER['draw'])} Write in English, no list and no title. Give only the new text.\n\nTHE USER WROTE\n{prompt}"}], max_tokens=600, temperature=0.7, stop=stop).text
    finally:
        models.unload()
    said = re.sub(r"^(?:here(?:'s| is)[^\n:]*:|(?:new |improved |rewritten )?(?:description|prompt|text):)\s*", "", said.strip(), flags=re.I).strip()
    if said and said[:1] in "\"“" and said[-1:] in "\"”" and said.count(said[0]) <= 2:
        said = said[1:-1]
    said = " ".join(said.split())[:1990]
    if len(said) < 3:
        raise ModelError("The model gave no answer. Try it again, or pick another model for this.")
    return said


class ImageRoom(Room):
    kind = "easel"

    def __init__(self, tell=lambda message: None, agent=None):
        super().__init__(tell, agent, config.MODELS)
        self.now, self.problem, self.better = {}, "", None       # better: the last improved description, {"text", "of"}

    def _from_model(self, kind, data):
        if kind == "model" and data["state"] in ("loading", "drawing"):
            self.now.update(step=data.get("step", 0), steps=data.get("steps", 0))
        super()._from_model(kind, data)

    @staticmethod
    def pictures():
        found = []
        for file in sorted((f for f in config.PICTURES_DIR.iterdir() if f.suffix in KINDS), reverse=True)[:300] if config.PICTURES_DIR.exists() else []:
            try:
                about = json.loads(file.with_suffix(".json").read_text("utf-8"))
            except (OSError, ValueError):
                about = {}
            found.append({**about, "name": file.name})
        return found

    def view(self):
        with self.lock:
            return {"pictures": self.pictures(), "working": self.working, "status": self.status, "meter": self.meter, "now": dict(self.now), "problem": self.problem, "better": self.better, "writers": writers(), "folder": str(config.PICTURES_DIR), "models": painters(), "sizes": SIZES, "video_sizes": VIDEO_SIZES}

    def make(self, prompt, model="", shape="square", count=1, seed=None, size="small", **more):
        prompt, model, count = check_picture(prompt, model, shape, size, count)
        kind = config.PICTURE_MODELS[model]
        more = check_more(kind, **more)
        seed = random.randrange(2**31) if seed is None else int(seed) % 2**31
        with self.lock:
            self.check_free()
            self.problem, self.now = "", {"prompt": prompt, "shape": shape, "size": size, "count": count, "number": 1, "begun": time.time(), "started": time.time(), "step": 0, "steps": kind.steps}
            self._begin(self._draw, prompt, kind, shape, size, count, seed, more)
        self._show(changed=True)

    def improve(self, prompt, mode="draw", model=""):
        """Lets a text model write a better description. The window puts it in place of the old one."""
        prompt, model = check_words(prompt), writer(model)
        with self.lock:
            self.check_free()
            self.problem, self.now, self.better = "", {"improving": True, "started": time.time()}, None
            self._begin(self._improve, prompt, mode, model)
        self._show(changed=True)

    def _improve(self, visit, stop, prompt, mode, model):
        self.better = {"text": improved(self.models, prompt, mode, model, stop), "of": prompt}

    def _draw(self, visit, stop, prompt, kind, shape, size, count, seed, more):
        for number in range(count):
            self.now.update(number=number + 1, step=0, started=time.time())
            name = stamp = time.strftime("%Y-%m-%d %H.%M.%S")
            for again in range(2, 100):
                if not any(config.PICTURES_DIR.glob(f"{name}.*")):
                    break
                name = f"{stamp} ({again})"
            file = config.PICTURES_DIR / f"{name}.{'webm' if kind.makes == 'video' else 'png'}"
            with tempfile.TemporaryDirectory(prefix="curlicue-") as folder:
                made = draw(self.models, prompt, file, shape, size, (seed + number) % 2**31, stop, kind, more, folder)
            file.with_suffix(".json").write_text(json.dumps({"prompt": prompt, "shape": shape, "size": size, "seed": (seed + number) % 2**31, "seconds": made["seconds"], "model": kind.name, **told(kind, more)}), "utf-8")
            self._show(changed=True)

    def _note(self, text):
        self.problem = "" if text == "Stopped." else text

    def _clear(self, work):
        self.problem = ""
        self.now.update(number=1, started=time.time())

    def _file(self, name):
        file = real(config.PICTURES_DIR / str(name))
        if file.suffix not in KINDS or not inside(file, real(config.PICTURES_DIR)) or not file.is_file():
            raise CommandError("That picture is gone.")
        return file

    def data(self, name):
        return self._file(name).read_bytes()

    def delete(self, name):
        file = self._file(name)
        file.unlink()
        file.with_suffix(".json").unlink(missing_ok=True)

    def close(self):
        self.stop.set()
        self._join()
