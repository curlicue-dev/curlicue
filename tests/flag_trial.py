"""Tries a few sets of llama-server flags on one model, about half a minute each. Usage: python tests/flag_trial.py <key> "name: flags" ...
The flags replace everything from --spec-type on in machine.toml. "none" means no extra flags.
PROGRAM=<folder in the apps folder> tries another llama-server, FILE=<path in the models folder> another file of the same model.
Words like NAME=value among the flags are settings for the program (environment); NAME= takes one away. CONTEXT=32768 tries another context size."""
import os
import re
import sys
import time
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
import config                                               # noqa: E402
from harness import monitor                                 # noqa: E402
from harness.models import ModelError, ModelManager         # noqa: E402

model = {**config.MODELS, **config.PRIVATE_MODELS}[sys.argv[1]]
if os.environ.get("PROGRAM"):
    model = replace(model, program=config.APPS_DIR / os.environ["PROGRAM"] / "llama-server.exe")
if os.environ.get("FILE"):
    model = replace(model, path=config.MODELS_DIR / os.environ["FILE"])
start = model.flags[:model.flags.index("--spec-type")] if "--spec-type" in model.flags else model.flags
PUZZLE = ("A snake game: the board is 6 by 4, the snake is at 4,0 3,0 2,0 with its head first and moves right. There is food at 5,0 and 5,2. The keys are down, down, left. "
          "The tail moves away before the head arrives. Where is the snake after each move, and what is the score?")
CODE = "import json\n\n\nclass Shelf:\n    def __init__(self, name, size):\n        self.name, self.size, self.items = name, size, {}\n" + "".join(
    f"\n    def {verb}_{thing}(self, {thing}, amount=1):\n        \"\"\"{verb.title()} some {thing} on this Shelf.\"\"\"\n        now = self.items.get({thing!r}, 0)\n        self.items[{thing!r}] = {how}\n        return self\n"
    for verb, thing, how in (("add", "books", "min(self.size, now + amount)"), ("take", "boxes", "max(0, now - amount)"), ("count", "jars", "now + len(str(amount))"))) + "\n\ndef load(path):\n    return [Shelf(**row) for row in json.load(open(path))]\n"
for wish in sys.argv[2:]:
    name, _, flags = wish.partition(":")
    words = [] if flags.strip() == "none" else flags.split()
    more, settings = [w for w in words if not re.match(r"[A-Z][A-Z0-9_]+=", w)], dict(model.environment or {})
    settings.update(w.split("=", 1) for w in words if w not in more)
    settings = {k: v for k, v in settings.items() if v}
    base = list(start)
    for flag in ("-ub", "-ctk", "-ctv"):                     # given again: the new one counts
        if flag in more and flag in base:
            del base[base.index(flag):base.index(flag) + 2]
    models = ModelManager(lambda *_: None)
    models.catalogue = {model.key: replace(model, flags=(*base, *more), environment=settings, context=int(os.environ.get("CONTEXT", model.context)))}
    try:
        models.load(model.key)
        ask = lambda text, n: models.chat([{"role": "user", "content": text}], max_tokens=n, temperature=0.2)
        ask("Say hi.", 8)                                    # the first one builds the graphics programs
        begun = time.time()
        ask("\n".join(f"Item {i}: shelf {i * 7 % 50}, weight {i * 13 % 90} kg." for i in range(60)) + "\nSay ok.", 4)
        read = time.time() - begun
        reply = ask("Write a Python class LRUCache with get and put, without imports. Only code.", 150)
        # thinking is most of the work and harder to guess ahead than code
        mind = models.chat([{"role": "user", "content": PUZZLE}], thinking=True, budget=450, max_tokens=30)
        edit = models.chat([{"role": "user", "content": f"Here is a file:\n```python\n{CODE}\n```\nRename the class Shelf to Rack everywhere and send the whole file back. Only code."}], max_tokens=420, temperature=0.2)
        print(f"{name:28} edit {edit.speed}, thinking {mind.speed} tokens/s, reading 1,050 tokens {read:5.1f} s, writing {reply.speed} tokens/s, {monitor.free_mb()} MB free")
    except ModelError as error:
        print(f"{name:28} FAILED {str(error)[:200]}")
    finally:
        models.unload()
