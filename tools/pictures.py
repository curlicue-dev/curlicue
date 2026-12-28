"""Takes the pictures of the app for the README: docs/art/chat.png, cooking.png, agent.png and toys.png. Everything in them is made up, and it uses a
data folder of its own, so no real chat can be in them. Usage: python tools/pictures.py"""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HOME))
WIDE, HIGH = 1280, 800

TIDES = """The Moon pulls on the ocean, and it pulls hardest on the side that faces it. That water bulges towards the Moon. On the far side there is a second bulge, because the Moon pulls the Earth itself a little more than the water behind it.

As the Earth turns, a coast passes through both bulges, so most places have **two high tides a day**, about 12 hours and 25 minutes apart.

```chart
title: Height of the tide
type: line
unit: m
labels: 0:00, 3:00, 6:00, 9:00, 12:00, 15:00, 18:00, 21:00
Height: 1.1, 3.4, 4.8, 3.0, 1.0, 3.2, 4.6, 2.9
```
"""
SOUP = """This one is quick, and it needs a single pot.

```recipe
title: Tomato and lentil soup
serves: 4
time: 25 min
ingredient: 1 | onion
ingredient: 2 | cloves of garlic
ingredient: 200 g | red lentils
ingredient: 800 g | tinned tomatoes
ingredient: 700 ml | vegetable stock
ingredient: 1 tsp | ground cumin
step: 5 | Fry the chopped onion and garlic in a little oil until they are soft.
step: 15 | Stir in the cumin, lentils, tomatoes and stock. Let it simmer with the lid on, and stir now and then.
step: - | Blend half of it, so that it gets thick but keeps some bite.
```
"""
TALKS = [("How do tides work?", "Why are there two high tides a day?", TIDES), ("Soup for a rainy day", "Something warm with lentils?", SOUP), ("Names for a sailing boat", "Ideas?", "Sure."),
         ("Practise French words", "Ten words?", "Sure."), ("Plan a weekend by the sea", "Two days?", "Sure.")]


def main():
    box = Path(os.environ["CURLICUE_DATA"])
    import config
    config.PROJECTS_DIR = config.PROJECTS_DIR / f"_pictures-{os.getpid()}"      # the demo does not work in a temp folder. Thrown away at the end
    config.PROJECTS_DIR.mkdir(parents=True)
    for folder in ("TALKS_DIR", "PICTURES_DIR", "PRIVATE_DIR"):
        place = box / folder.lower()
        place.mkdir()
        setattr(config, folder, place)
    from dataclasses import replace
    there = box / "model.gguf"
    there.write_bytes(b"x")
    for key, model in config.MODELS.items():
        config.MODELS[key] = replace(model, path=there)          # so that the window shows them as ready
    from harness import monitor
    from harness.pages import PageResult, _Browser, _Tab
    from main import Harness
    real = monitor.reading
    monitor.reading = lambda: {**real(), "ram_total": 32500, "ram_free": 19800, "gpu_own": True, "gpu_used": 9900, "gpu_total": 16304, "disk_free": 412.0, "battery": None, "plugged": True}
    monitor.users = lambda many=5: {"gpu": [["The model", 8300], ["Browser", 420]], "ram": [["Browser", 2400], ["The model", 1300], ["Music", 420]]}
    now = time.time()
    for i, (title, asked, said) in enumerate(TALKS):
        (config.TALKS_DIR / f"{i:016x}.json").write_text(json.dumps({"id": f"{i:016x}", "title": title, "created": now - i * 9000, "updated": now - i * 9000, "pinned": False,
                                                                    "entries": [{"who": "you", "text": asked}, {"who": "model", "text": said, "model": "Big model"}]}), "utf-8")
    harness = Harness(box / "h.db", port=0, demo_delay=0.012)
    harness.start()
    harness.centre.loaded = lambda: next(iter(config.MODELS.values())).name
    harness.store.set_settings({"theme": "dark", "toured": True, "simple": False, "news": config.VERSION})
    site = type("Site", (), {"origin": f"http://{harness.centre.address}"})
    result = PageResult()
    browser = _Browser(site.origin, (WIDE, HIGH))
    tab = _Tab(browser, result, site)

    def js(code):
        return tab.evaluate(code, 20)

    def press(text, where="button"):
        if not js("(() => { const b = [...document.querySelectorAll(%s)].find((b) => b.textContent.trim().startsWith(%s)); if (b) b.click(); return Boolean(b); })()" % (json.dumps(where), json.dumps(text))):
            sys.exit(f"There is no “{text}”")

    def take(name, wait):
        tab.pump(wait)
        js("document.activeElement?.blur()")
        shown = js("document.body.innerText")
        if any(word.lower() in shown.lower() for word in (os.environ["USERNAME"], "users\\", "a problem of its own")):
            sys.exit(f"{name} would show something about this computer, so it was not taken.")
        (HOME / "docs" / "art" / name).write_bytes(base64.b64decode(tab.call("Page.captureScreenshot", format="png")["data"]))
    try:
        tab.open(harness.centre.launch_address())
        tab.call("Emulation.setDeviceMetricsOverride", width=WIDE, height=HIGH, deviceScaleFactor=1.5, mobile=False)
        tab.pump(1.5)
        press("How do tides", ".talk .open, .talk button, .talk .name")
        take("chat.png", 1.5)
        press("Agent", ".link")
        tab.pump(0.6)
        press("Watch a demo")
        end = time.time() + 25
        while time.time() < end and (harness.engine.current() or {}).get("state") != "approval":
            tab.pump(0.2)
        press("Approve")
        take("agent.png", 7)
        press("Toys", ".link")
        take("toys.png", 2)
        press("Chat", ".link")
        tab.pump(0.8)
        press("Soup for", ".talk .open, .talk button, .talk .name")
        tab.pump(1)
        press("Start cooking")
        tab.pump(0.5)
        press("Next")
        tab.pump(0.4)
        press("Next")
        tab.pump(0.4)
        press("Start")
        take("cooking.png", 1.2)
        print("errors:", result.errors)
    finally:
        browser.close()
        harness.stop()
        shutil.rmtree(config.PROJECTS_DIR, ignore_errors=True)


if __name__ == "__main__":
    if "CURLICUE_DATA" in os.environ:
        main()
    else:                                                    # once more with made-up models and folders
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            sys.exit(subprocess.run([sys.executable, __file__], cwd=HOME, env={**os.environ, "CURLICUE_DATA": folder, "CURLICUE_MODELS": str(HOME / "profiles" / "example.toml")}).returncode)
