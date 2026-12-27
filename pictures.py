"""The picture maker: type what you want to see and get a picture. Started by C:\\AI\\make-pictures.bat.

Uses the same model manager as the agent, so it never runs next to a chat model.
"""
import json
import random
import sys
import threading
import time

import config
from harness import monitor
from harness.files import CommandError, inside, real
from harness.local_site import LocalHandler, LocalSite
from harness.models import ModelManager, Stopped

STEPS = config.PICTURE_MODELS[config.PICTURES].steps if config.PICTURES else 0
SHAPES = {"square": (512, 512), "wide": (768, 512), "tall": (512, 768), "large": (1024, 1024)}


class PictureMaker(LocalSite):
    first_page = "pictures/index.html"

    def __init__(self, port=config.PICTURES_PORT, models=None):
        super().__init__(Handler, port)
        self.models = models or ModelManager(self._progress)
        self.stop, self.now = threading.Event(), {"state": "idle"}
        self.lock = threading.Lock()

    def _progress(self, kind, data):
        if kind == "model" and data["state"] in ("loading", "drawing"):
            self.now = {**self.now, "state": data["state"], "step": data.get("step", 0), "steps": data.get("steps", STEPS)}

    def make(self, prompt, shape, seed):
        prompt = " ".join(prompt.split())
        if len(prompt) < 3 or len(prompt) > 2000:
            raise CommandError("Describe the picture in a sentence or two.")
        if shape not in SHAPES:
            raise CommandError("Unknown shape.")
        with self.lock:
            if self.now["state"] in ("loading", "drawing"):
                raise CommandError("A picture is already being made.")
            self.stop.clear()
            self.now = {"state": "loading", "prompt": prompt, "shape": shape, "started": time.time(), "step": 0, "steps": STEPS}
        seed = random.randrange(2**31) if seed is None else int(seed) % 2**31
        threading.Thread(target=self._work, args=(prompt, shape, seed), daemon=True).start()

    def _work(self, prompt, shape, seed):
        name = time.strftime("%Y-%m-%d %H.%M.%S")
        file = config.PICTURES_DIR / f"{name}.png"
        try:
            done = self.models.make_image(prompt, file, *SHAPES[shape], seed=seed, stop=self.stop)
            file.with_suffix(".json").write_text(json.dumps({"prompt": prompt, "shape": shape, "seed": seed, "seconds": done["seconds"]}), "utf-8")
            self.now = {"state": "idle", "made": file.name}
        except Stopped:
            self.now = {"state": "idle"}
        except Exception as error:
            self.now = {"state": "failed", "error": str(error)}

    @staticmethod
    def pictures():
        found = []
        for file in sorted(config.PICTURES_DIR.glob("*.png"), reverse=True)[:200] if config.PICTURES_DIR.exists() else []:
            try:
                about = json.loads(file.with_suffix(".json").read_text("utf-8"))
            except (OSError, ValueError):
                about = {}
            found.append({"name": file.name, **about})
        return found


class Handler(LocalHandler):
    server: PictureMaker
    special = {"/api/picture": "_picture"}

    def _picture(self, query):
        file = real(config.PICTURES_DIR / query.get("name", ""))
        if file.suffix != ".png" or not inside(file, real(config.PICTURES_DIR)) or not file.is_file():
            return self._send(404, b"not found", "text/plain")
        self._send(200, file.read_bytes(), "image/png")

    def get_everything(self, _):
        return {"token": self.server.token, "now": self.server.now, "pictures": self.server.pictures(), "ready": self.server.models.images_ready(),
                "folder": str(config.PICTURES_DIR), "free": monitor.free_mb()}

    def get_now(self, _):
        return {"now": self.server.now, "free": monitor.free_mb(), "clock": time.time()}

    def post_make(self, d):
        self.server.make(d["prompt"], d.get("shape", "square"), d.get("seed"))

    def post_stop(self, _):
        self.server.stop.set()


def main():
    others = monitor.model_programs()
    if others:
        sys.exit("A model is already running: " + ", ".join(sorted({name for _, name in others})) +
                 ".\nOnly one fits in memory. Close its window first (or Curlicue), then start this again.")
    if not ModelManager(lambda *_: None).images_ready():
        sys.exit("No picture model is ready. Check [pictures] in machine.toml.")
    try:
        site = PictureMaker()
    except OSError:
        sys.exit("The picture maker is already open.")
    threading.Thread(target=site.serve_forever, daemon=True).start()
    from main import open_edge
    window = open_edge(site.launch_address())
    print("The picture maker is open. Close its window, or this one, to end it.")
    print(f"Pictures are saved in {config.PICTURES_DIR}")
    try:
        while window.poll() is None:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    site.stop.set()
    while site.now["state"] in ("loading", "drawing"):
        time.sleep(0.2)
    site.shutdown()


if __name__ == "__main__":
    main()
