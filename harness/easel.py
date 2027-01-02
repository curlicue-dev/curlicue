"""The Image section: describe a picture or a video and get it, or change a picture. They are saved in PICTURES_DIR, the same folder as the picture maker's."""
import base64
import binascii
import contextlib
import json
import os
import random
import re
import secrets
import tempfile
import time
from pathlib import Path

import config
from harness.files import CommandError, inside, real, swap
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
BIN_DAYS = 30                                                    # so long a deleted picture can be brought back


def size_of(shape, size="small", video=False):
    if shape == "large":                                         # how older pictures were saved
        shape, size = "square", "large"
    try:
        return (VIDEO_SIZES if video else SIZES)[size][shape]
    except (KeyError, TypeError):
        raise CommandError("Unknown shape or size.") from None


def painters():
    return [{"key": k, "name": p.name, "about": p.about, "ready": p.ready(), "makes": p.makes, "edit": p.edit, "strength": p.strength, "begins": p.begins, "seconds": list(p.seconds)} for k, p in config.PICTURE_MODELS.items()]


WAITING = 30                                                     # a picture to begin with is held in memory meanwhile
LETTERS, TO_IMPROVE = 2000, 12_000                                # about 500 tokens. A longer text can be made shorter by a text model first


def _too_long(prompt, most, what):
    return CommandError(f"That is {len(prompt):,} characters, and {what} takes at most {most:,}. {'Press Improve the words, and a model makes it shorter.' if most == LETTERS and len(prompt) <= TO_IMPROVE else 'Make it shorter.'}")


def check_picture(prompt, model, shape, size, count):
    """What a request for a picture must be, here and in private mode. Without a model it takes the first one."""
    prompt, model = " ".join(str(prompt).split()), model or config.PICTURES
    if len(prompt) < 3:
        raise CommandError("Describe the picture in a sentence or two.")
    if len(prompt) > LETTERS:
        raise _too_long(prompt, LETTERS, "a picture model")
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


def check_more(kind, start="", mask="", strength=None, seconds=0, makes=""):
    """What comes with the words: a picture to change or to begin a video with, the part of it that may change, how much, and for how long."""
    more = {}
    if makes and makes != kind.makes:                            # never a picture for somebody who asked for a video
        raise CommandError(f"{kind.name} makes {kind.makes}s. Choose a model for {makes}s.")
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


# What makes a description better, for each way to use it. Small models write it and small models draw it, so it says exactly what to do, in order, with an example
KEEP = "First find what must not change: who or what it shows, how many, what they do, and every name, colour, style and word in quotation marks. All of that is in your text, exactly."
BETTER = {"draw": "Rewrite the description of a picture below, for a program that draws it. " + KEEP + " If the user gives only an idea or a task, such as a logo or a birthday card, decide on one finished picture and describe that.\n"
                  "Then write one paragraph of 60 to 110 words in this order:\n1. The kind of picture (photo, oil painting, flat drawing...) and the main subject, with what it looks like and what it does. Without a wish for a style it is a photo.\n"
                  "2. Where everything is: in the front, in the middle, behind; left or right; how near we are and from where we look.\n3. The light: where it comes from and its colour.\n4. The main colours, and what things are made of.\n"
                  "Example. The user wrote: a cat in a bookshop\nYour text: A photo of a grey tabby cat with green eyes, lying on a stack of three old books on a wooden counter. The cat fills the middle of the picture and looks straight at us, seen from close by at the height of its eyes. "
                  "Behind it, tall shelves full of worn leather books go out of focus. Warm light from a brass lamp on the left falls on its fur, and the right side is in soft shadow. The colours are brown, dark red and gold.",
          # for a model that is told what to change
          "edit": "You see a picture. Rewrite the user's wish below for a program that changes it. Keep exactly what the user wants and add no other changes. Name what is changed by how it looks and where it is, say how it then looks so that it fits the light, the colours and the style "
                  "of the picture, and say that everything else stays as it is. One to three sentences.",
          # for one that paints over it, and wants to know how the whole picture looks in the end
          "repaint": "You see a picture. A program paints over it, and needs a description of the whole picture as it looks after the change that the user wants below. It does not know the picture or the old words: what you leave out may come out different.\n"
                     "Write one paragraph of 60 to 110 words in this order:\n1. The kind of picture (photo, drawing...).\n2. What the user wants, as if it had always been there: how it looks, how big it is, where in the picture, and what it touches.\n"
                     "3. The rest as you see it: the subject, what is left, right and behind, and from where we look.\n4. The light, the colours and the style that you see.\nNever mention the change itself, or how it was before. Add nothing else that is not in the picture.",
          "video": "Rewrite the description of a short video below, for a program that makes it. " + KEEP + " It lasts a few seconds, so only one thing happens. Write one paragraph of 50 to 100 words in this order: the subject and where it is; the one movement, from how it begins to how it ends; "
                   "what the camera does, or that it stands still; the light and the colours."}
EXACT = "\nWrite only what an eye can see. No comparisons, no feelings, no praise such as beautiful or stunning, and no words such as 8K or masterpiece."
WORDS = " Words that stand in the picture go in quotation marks, letter by letter, with where they stand and how the letters look. Write only the words that the user gave."
WANTS_WORDS = re.compile(r"[\"“”]|\b(?:says?|saying|reads?|reading|text|words?|letters?|lettering|written|writing|signs?|title[ds]?|titled|logo|poster|captions?|slogan|label(?:led|ed|s)?|names?|named|called|card|cover|banner|meme|quote|neon)\b", re.I)
WRITING = re.compile(r'["“”]|\b(?:the (?:words?|text|caption|title|letters)|text (?:appears|reads|says)|captions?)\b', re.I)
# Models that draw in a few steps do not weigh what is unwanted: "no people" puts people in the picture
QUICK = " The program knows only what is there, not what is missing. So never write no, not or without: say what is there in its place, such as an empty street for a street with no people. Say clearly which colour belongs to which thing, and give each thing its place."
MISSING = re.compile(r"\b(?:no|not|without|none|never|nothing|isn't|aren't|doesn't|don't)\b", re.I)
QUOTED = re.compile(r'["“]([^"“”]{1,80})["”]')


MARKED = (" You get the picture twice. The first one only shows WHERE: a red line was drawn around the part that may change, and the rest was made paler. The last one is the real picture: take the colours, the light and the style from that one only. "
          "Put what the user wants in the place of what is inside the red line, and let it fit what is around it. The rest stays exactly as it is. The red line is not in the real picture: never mention it, or anything pale.")


def writers():
    """The models that can improve a description, the smallest first: it is quick work. sees: it can look at the picture too."""
    ready = [m for m in config.MODELS.values() if m.chat_about and m.path.exists()]
    return [{"key": m.key, "name": m.name, "about": m.chat_about, "sees": bool(m.mmproj and m.mmproj.exists())} for m in sorted(ready, key=lambda m: m.path.stat().st_size)]


def writer(wanted="", sees=False):
    """sees: only one that can look at the picture will do."""
    found = writers()
    if not found:
        raise CommandError("This needs a model to talk to. Get one under Models.")
    keys = [w["key"] for w in found if w["sees"] or not sees]
    if not keys:
        raise CommandError("To improve this it has to look at the picture, and none of your models can see. Get one that sees pictures under Models.")
    return wanted if wanted in keys else keys[0]


def check_wish(prompt, mode, model, painter, photo, marked):
    """What a request for better words must be, here and in private mode. Answers what improved() needs: (prompt, kind of work, model, pictures, whether the painter draws in a few steps)."""
    prompt, kind = check_words(prompt), config.PICTURE_MODELS.get(painter)
    if mode == "edit" and not photo:
        raise CommandError("Choose a picture first.")
    pictures = [f"data:image/png;base64,{base64.b64encode(_png(p, 'picture')).decode()}" for p in ((marked, photo) if photo and mode != "draw" else ()) if p]
    return prompt, "repaint" if mode == "edit" and kind and kind.edit == "start" else mode if mode in BETTER else "draw", writer(model, bool(pictures)), pictures, bool(kind and quick(kind))


def quick(kind):
    """Models that were taught to draw in a few steps, such as those with Turbo in their name. They follow words more loosely, and cannot be told what to leave out."""
    flags = [str(f) for f in kind.flags]
    return kind.steps <= 12 or any(f == "--cfg-scale" and float(after) <= 1 for f, after in zip(flags, flags[1:]))


def check_words(prompt):
    prompt = " ".join(str(prompt).split())
    if len(prompt) < 3:
        raise CommandError("Write a few words first.")
    if len(prompt) > TO_IMPROVE:
        raise _too_long(prompt, TO_IMPROVE, "this")
    return prompt


def improved(models, prompt, mode, model, pictures, few_steps, stop):
    """A better description by a text model. It leaves the memory again, because the picture model needs it."""
    few_steps = few_steps and mode != "edit"                     # an instruction may say what stays as it is
    ask = BETTER[mode] + (" The picture is what the video begins with: describe how it goes on from there." if pictures and mode == "video" else "") + (MARKED if len(pictures) > 1 else "") + EXACT + (WORDS if (words := mode == "edit" or bool(WANTS_WORDS.search(prompt))) else "") + (QUICK if few_steps else "")
    if len(prompt) > LETTERS:
        ask += "\nThe text of the user is too long for the picture model. Keep what can be seen and matters most, in at most 200 words."
    ask += f"\nWrite in English, no list and no title. Give only the new text.\n\nTHE USER WROTE\n{prompt}"
    talk = [{"role": "user", "content": [*({"type": "image_url", "image_url": {"url": p}} for p in pictures), {"type": "text", "text": ask}] if pictures else ask}]
    try:
        models.load(model, stop=stop)
        said = _plain(models.chat(talk, max_tokens=700, temperature=0.6, stop=stop).text)
        if wrong := _wrong(said, prompt, few_steps):             # once more, with what was wrong: small models forget such rules, and mend them when told
            again = _plain(models.chat([*talk, {"role": "assistant", "content": said}, {"role": "user", "content": f"{wrong} Write the whole text again with that put right, and change nothing else. Give only the new text."}],
                                       max_tokens=700, temperature=0.3, stop=stop).text)
            if len(again) > 40 and len(_wrong(again, prompt, few_steps)) < len(wrong):
                said = again
        if not words and (kept := [s for s in re.split(r"(?<=[.!?])\s+", said) if not WRITING.search(s)]):
            said = " ".join(kept)                                # small models like to make up signs and captions, and the picture then has them
        if few_steps:                                            # it stays without what was wanted away, which is better than naming it
            said = " ".join(re.sub(r",?\s*\b(?:(?:and|but|with)\s+)*(?:no|without)\b[^,.;]*(?=[,.;]|$)", "", piece) for piece in re.split(r"(?<=[.!?])\s+", said) if not re.search(r"\b(?:empty|free|devoid) of\b", piece)).strip() if not QUOTED.search(said) else said
    finally:
        models.unload()
    if len(said) < 3:
        raise ModelError("The model gave no answer. Try it again, or pick another model for this.")
    return said


def _wrong(said, prompt, few_steps):
    """What a program can see is wrong with the new words, told to the model. "" if nothing."""
    if len(said) < 3:
        return ""
    lost = [w for w in QUOTED.findall(prompt) if w.lower() not in said.lower()]
    missing = sorted({m.lower() for m in MISSING.findall(QUOTED.sub("", said))}) if few_steps else []
    return " ".join(([f"These words of the user are missing or changed: {', '.join(chr(34) + w + chr(34) for w in lost)}."] if lost else [])
                    + ([f"You wrote {', '.join(missing)}. Leave out what is not in the picture, or say what is there in its place."] if missing else []))


def _plain(said):
    said = re.sub(r"^(?:here(?:'s| is)[^\n:]*:|(?:your |new |improved |rewritten )?(?:description|prompt|text):)\s*", "", said.strip(), flags=re.I).strip()
    if said and said[:1] in "\"“" and said[-1:] in "\"”" and said.count(said[0]) <= 2:
        said = said[1:-1]
    return " ".join(said.split())[:1990]


class ImageRoom(Room):
    kind = "easel"

    def __init__(self, tell=lambda message: None, agent=None):
        super().__init__(tell, agent, config.MODELS)
        self.trouble, self.now, self.problem, self.better = {}, {}, "", None       # better: the last improved description, {"text", "of"}

    def _from_model(self, kind, data):
        if kind == "model" and data["state"] in ("loading", "drawing", "finishing"):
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
            return {"pictures": self.pictures(), "queued": [{"key": q["key"], "prompt": q["prompt"], "count": q["count"], "video": q["kind"].makes == "video"} for q in self.queue], "working": self.working, "status": self.status, "meter": self.meter, "now": dict(self.now), "problem": self.problem, "trouble": self.trouble, "better": self.better, "letters": LETTERS, "writers": writers(), "folder": str(config.PICTURES_DIR), "models": painters(), "sizes": SIZES, "video_sizes": VIDEO_SIZES}

    def make(self, prompt, model="", shape="square", count=1, seed=None, size="small", wait=False, **more):
        """wait: when something else is running, it begins after that. Answers {"queued": key} then."""
        prompt, model, count = check_picture(prompt, model, shape, size, count)
        kind = config.PICTURE_MODELS[model]
        item = {"key": secrets.token_hex(6), "prompt": prompt, "kind": kind, "shape": shape, "size": size, "count": count,
                "seed": random.randrange(2**31) if seed is None else int(seed) % 2**31, "more": check_more(kind, **more)}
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
        kind = item["kind"]
        if not kind.ready():
            self.problem, self.trouble = f"{kind.name} is not here any more, so this was not made: {item['prompt'][:80]}", {}
            return self._show(changed=True)
        self.now = {"prompt": item["prompt"], "shape": item["shape"], "size": item["size"], "count": item["count"], "number": 1, "begun": time.time(), "started": time.time(), "step": 0, "steps": kind.steps}
        self._begin(self._draw, item["prompt"], kind, item["shape"], item["size"], item["count"], item["seed"], item["more"])
        return None

    def improve(self, prompt, mode="draw", model="", painter="", photo="", marked=""):
        """Lets a model write a better description. To change a picture it looks at that picture, and at a marked one that shows which part may change. The window puts the answer in place of the old words."""
        wish = check_wish(prompt, mode, model, painter, photo, marked)
        with self.lock:
            self.check_free()
            self.problem, self.now, self.better = "", {"improving": True, "started": time.time()}, None
            self._begin(self._improve, *wish)
        self._show(changed=True)

    def _improve(self, visit, stop, *wish):
        self.better = {"text": improved(self.models, *wish, stop), "of": wish[0]}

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
        self.problem, self.trouble = "" if text == "Stopped." else text, {}

    def _why(self, why):
        self.trouble = why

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

    def delete(self, names):
        """Puts pictures away for 30 days, in case it was a mistake."""
        folder = config.PICTURES_DIR / "deleted"
        for file in [self._file(name) for name in names]:        # first all of them are looked at
            folder.mkdir(exist_ok=True)
            for part in (file.with_suffix(".json"), file):
                with contextlib.suppress(FileNotFoundError):     # another window was quicker
                    os.utime(part)                               # the 30 days start now
                    swap(part, folder / part.name)

    def restore(self, names):
        for name in names:
            file = config.PICTURES_DIR / "deleted" / Path(str(name)).name
            if file.suffix not in KINDS or not file.is_file():
                raise CommandError("That picture is not there any more.")
            for part in (file.with_suffix(".json"), file):       # the picture last: only then it is shown
                if not (config.PICTURES_DIR / part.name).exists():
                    with contextlib.suppress(FileNotFoundError):
                        swap(part, config.PICTURES_DIR / part.name)

    @staticmethod
    def deleted():
        """{name: when} of the pictures that were put away. What is older than 30 days goes for good here."""
        found = {}
        for file in (config.PICTURES_DIR / "deleted").glob("*.*"):
            try:
                when = file.stat().st_mtime
                if time.time() - when > BIN_DAYS * 86400:
                    file.unlink()
                elif file.suffix in KINDS:
                    found[file.name] = when
            except OSError:
                continue
        return found

    def close(self):
        self.closing = True
        self.stop.set()
        self._join()
