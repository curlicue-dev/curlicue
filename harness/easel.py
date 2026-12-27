"""The Image section: describe a picture and get it. Pictures are saved in PICTURES_DIR, the same folder as the picture maker's."""
import json
import random
import time

import config
from harness.files import CommandError, inside, real
from harness.room import Room

SIZES = {"small": {"square": (512, 512), "wide": (768, 512), "tall": (512, 768)},
         "medium": {"square": (768, 768), "wide": (1024, 768), "tall": (768, 1024)},
         "large": {"square": (1024, 1024), "wide": (1216, 832), "tall": (832, 1216)}}      # never more dots than 1024 by 1024: that is what fits in memory


def size_of(shape, size="small"):
    if shape == "large":                                         # how older pictures were saved
        shape, size = "square", "large"
    try:
        return SIZES[size][shape]
    except (KeyError, TypeError):
        raise CommandError("Unknown shape or size.") from None


def painters():
    return [{"key": k, "name": p.name, "about": p.about, "ready": p.ready()} for k, p in config.PICTURE_MODELS.items()]


def check_picture(prompt, model, shape, size, count):
    """What a request for a picture must be, here and in private mode. Without a model it takes the first one."""
    prompt, model = " ".join(str(prompt).split()), model or next(iter(config.PICTURE_MODELS), "")
    if not 3 <= len(prompt) <= 2000:
        raise CommandError("Describe the picture in a sentence or two.")
    size_of(shape, size)
    kind = config.PICTURE_MODELS.get(model)
    if not kind:
        raise CommandError("Pick a model first.")
    if not kind.ready():
        raise CommandError(config.LINK_ONE if config.NO_MODELS else f"{kind.name} is not downloaded yet.")
    return prompt, model, max(1, min(4, int(count)))


class ImageRoom(Room):
    kind = "easel"

    def __init__(self, tell=lambda message: None, agent=None):
        super().__init__(tell, agent, {})
        self.now, self.problem = {}, ""

    def _from_model(self, kind, data):
        if kind == "model" and data["state"] in ("loading", "drawing"):
            self.now.update(step=data.get("step", 0), steps=data.get("steps", 0))
        super()._from_model(kind, data)

    @staticmethod
    def pictures():
        found = []
        for file in sorted(config.PICTURES_DIR.glob("*.png"), reverse=True)[:300] if config.PICTURES_DIR.exists() else []:
            try:
                about = json.loads(file.with_suffix(".json").read_text("utf-8"))
            except (OSError, ValueError):
                about = {}
            found.append({**about, "name": file.name})
        return found

    def view(self):
        with self.lock:
            return {"pictures": self.pictures(), "working": self.working, "status": self.status, "meter": self.meter, "now": dict(self.now), "problem": self.problem, "folder": str(config.PICTURES_DIR), "models": painters()}

    def make(self, prompt, model="", shape="square", count=1, seed=None, size="small"):
        prompt, model, count = check_picture(prompt, model, shape, size, count)
        kind = config.PICTURE_MODELS[model]
        seed = random.randrange(2**31) if seed is None else int(seed) % 2**31
        with self.lock:
            self.check_free()
            self.problem, self.now = "", {"prompt": prompt, "shape": shape, "size": size, "count": count, "number": 1, "started": time.time(), "step": 0, "steps": kind.steps}
            self._begin(self._draw, prompt, kind, shape, size, count, seed)
        self._show(changed=True)

    def _draw(self, visit, stop, prompt, kind, shape, size, count, seed):
        for number in range(count):
            self.now.update(number=number + 1, step=0, started=time.time())
            name = time.strftime("%Y-%m-%d %H.%M.%S")
            file = config.PICTURES_DIR / f"{name}.png"
            made = self.models.make_image(prompt, file, *size_of(shape, size), seed=(seed + number) % 2**31, stop=stop, kind=kind)
            file.with_suffix(".json").write_text(json.dumps({"prompt": prompt, "shape": shape, "size": size, "seed": (seed + number) % 2**31, "seconds": made["seconds"], "model": kind.name}), "utf-8")
            self._show(changed=True)

    def _note(self, text):
        self.problem = "" if text == "Stopped." else text

    def _file(self, name):
        file = real(config.PICTURES_DIR / str(name))
        if file.suffix != ".png" or not inside(file, real(config.PICTURES_DIR)) or not file.is_file():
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
