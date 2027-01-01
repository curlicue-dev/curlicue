"""Plain words: nothing technical in the simple view, a first step for somebody without a model, and errors that say what helps."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness import models, running
from harness.models import LowMemory, ModelError, NeedsUser
from harness.room import Room

HARD = re.compile(r"\b(V?RAM|tokens?|GGUF|quant\w*|context|repositor\w+|MCP|llama\S*|tun(ed|ing)|predictor|flags|sandbox|harness|machine\.toml|\d+k)\b", re.I)
PAGE = r'''
import json, os, sys
assert os.environ.get("CURLICUE_DATA"), "never with the chats of whoever runs this"
from pathlib import Path
import config
from main import Harness
from harness.pages import PageResult, _Browser, _Tab
box, ready = Path(sys.argv[1]), sys.argv[2] == "ready"
harness = Harness(box / "h.db", port=0)
harness.start()
centre = harness.centre
centre.shop.starters = lambda gb=0, roomy=False: {"picks": [{"kind": "all", "name": "Good One", "maker": "a maker", "about": "Good at most things", "repo": "a/b", "files": ["b.gguf"], "bytes": 5 * 2**30, "sees": True, "quicker": True, "have": False, "fits_here": "good"}], "chip": "Chip", "free": 10**12, "program": True, "cards": [8, 16], "gb": 0, "room": 8000, "own": True, "checked": ""}
harness.store.set_settings({"toured": True, "simple": True})
if ready:
    key = next(iter(config.MODELS))
    centre.workshop.results[key] = {"quick": {"right": 7, "of": 8, "writing": 30, "answers": []}, "tuned": {"better": {"context": 32768, "flags": []}, "gain": 1.0}}
    centre.talk._save({"id": "a" * 16, "title": "Tides", "created": 1, "updated": 2e9, "entries": [{"who": "you", "text": "Why?"}, {"who": "model", "model": "Big One", "text": "The Moon.", "speed": 31.2, "note": "Big One stopped before it was done.", "help": ["again", "models"], "detail": "WinError 10054"}]})
    asked = []
    centre.talk.again = lambda *a, **k: asked.append(a[0])
class Site:
    origin = f"http://{centre.address}"
result = PageResult()
browser = _Browser(Site.origin, (1200, 900))
tab = _Tab(browser, result, Site)
js = lambda code: tab.evaluate(code, 20)
seen = {}
def look(name):
    tab.pump(0.6)
    if len(sys.argv) > 3:
        tab.screenshot(Path(sys.argv[3]) / f"{sys.argv[2]}-{name}.png")
    seen[name] = js("""document.body.innerText + '\\n' + [...document.querySelectorAll('[title],[aria-label],[placeholder]')].filter((e) => e.offsetWidth).map((e) => [e.title, e.getAttribute('aria-label'), e.placeholder].join('\\n')).join('\\n')""")
def go(name):
    js("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === '%s').click()" % name)
press = lambda where, name: js("[...document.querySelectorAll('%s')].find((b) => b.textContent.trim() === '%s').click()" % (where, name))
said = {}
try:
    tab.open(centre.launch_address())
    tab.pump(1)
    look("chat")
    said["first"] = js("document.querySelector('.first-step')?.innerText || ''")
    if ready:
        js("[...document.querySelectorAll('#nav button')].find((b) => b.textContent.includes('Tides')).click()")
        look("answer")
        said["folded"] = js("!document.querySelector('.trouble details').open")
        press(".trouble button", "Try again")
        tab.pump(0.4)
        said["asked"] = asked
        js("document.querySelector('.ring').click()")
        look("room in the chat")
        js("[...document.querySelectorAll('#sheet button')].find((b) => b.textContent === 'Close').click()")
        press(".trouble button", "Choose another model")
        tab.pump(0.4)
    else:
        press(".first-step button", "Find my model")
        tab.pump(0.4)
    said["there"] = js("document.querySelector('.shop-room h1')?.textContent || ''")
    look("models")
    if ready:
        if js("Boolean([...document.querySelectorAll('.finder button')].find((b) => b.textContent.trim() === 'Find my best model'))"):
            press(".finder button", "Find my best model")
        js("document.querySelector('.finder').scrollIntoView()")
        look("finder")
        said["helper"] = js("(() => { const box = document.querySelector('.finder details.more-engines'), label = [...document.querySelectorAll('.finder label')].filter((l) => l.textContent.includes('guesses ahead')); return [label.length, Boolean(box && label[0] && box.contains(label[0])), Boolean(box?.open), Boolean(label[0]?.querySelector('input').checked)]; })()")
    go("Image")
    look("image")
    if ready:
        from harness import easel
        brush = lambda key, makes="picture": {"key": key, "name": key.title(), "ready": True, "makes": makes, "edit": ""}
        plain = easel.painters
        parts = lambda: js("[...document.querySelectorAll('.easel-room .composer [aria-label], .easel-inner > div > [role=group]')].map((e) => e.getAttribute('aria-label')).filter((l) => ['Model', 'Shape', 'Size', 'How many'].includes(l))")
        kinds = lambda: js("[...document.querySelectorAll('[aria-label=\"What to do\"] button')].map((b) => b.textContent)")
        easel.painters = lambda *a: [brush("one")]
        centre.easel._show(changed=True); tab.pump(0.5)
        said["one"] = [parts(), kinds()]
        press(".easel-room button", "More"); tab.pump(0.2)
        said["more"] = parts()
        easel.painters = lambda *a: [brush("one"), brush("two"), brush("film", "video")]
        centre.easel._show(changed=True); tab.pump(0.5)
        said["two"] = [parts(), kinds()]
        easel.painters = plain
    go("Toys")
    look("toys")
    js("document.querySelector('[aria-label=Settings]').click()")
    tab.pump(0.6)
    js("document.querySelector('.more-settings').open = true")
    look("settings")
finally:
    browser.close()
    harness.stop()
print("SAID" + json.dumps({"seen": seen, "said": said, "errors": result.errors}))
'''


@unittest.skipUnless(config.EDGE.exists(), "needs Edge")
class SimpleView(unittest.TestCase):
    def walk(self, ready):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            home, model = Path(folder), Path(folder) / "models" / "big.gguf"
            model.parent.mkdir()
            (home / "data").mkdir()
            if ready:
                model.write_bytes(b"x" * 1000)
            (home / "machine.toml").write_text(f"[folders]\nhome = '{folder}'\n[models.big]\nname = 'Big One'\npath = '{model}'\ncontext = 16384\nabout = 'Good'\nchat_about = 'Good at many things'\ncan_think = true\n", "utf-8")
            environment = {**os.environ, "CURLICUE_MACHINE": str(home / "machine.toml"), "CURLICUE_DATA": str(home / "data"), "PYTHONPATH": str(config.PROJECT_DIR), "PYTHONIOENCODING": "utf-8"}
            environment.pop("CURLICUE_MODELS", None)
            done = subprocess.run([sys.executable, "-c", PAGE, folder, "ready" if ready else "none", *([os.environ["SHOT"]] if os.environ.get("SHOT") else [])], cwd=config.PROJECT_DIR, env=environment, capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertIn("SAID", done.stdout, done.stderr[-2000:])
        found = json.loads(done.stdout.split("SAID")[1])
        self.assertEqual(found["errors"], [])
        for place, text in found["seen"].items():
            text = text.replace(str(model), "").replace("big.gguf", "")      # the name of the file, when the mouse rests on it
            self.assertEqual(sorted({line.strip() for line in text.split("\n") if HARD.search(line)}), [], f"hard words under {place}")
        return found["said"]

    def test_somebody_without_a_model(self):
        said = self.walk(False)
        self.assertIn("get a model", said["first"])
        self.assertEqual(said["there"], "Models")

    def test_an_answer_that_failed_offers_what_helps(self):
        said = self.walk(True)
        self.assertEqual((said["first"], said["folded"], said["asked"], said["there"]), ("", True, ["a" * 16], "Models"))
        self.assertEqual(said["helper"], [1, True, False, True], "the technical choice is folded away, and stays on")


class Names(unittest.TestCase):
    def test_a_download_has_a_readable_name(self):
        for repo, name in (("maker/Good-One-12b-it-GGUF", "Good One 12b it"), ("maker/small_one.gguf", "small one"), (None, "")):
            self.assertEqual(running._called(repo), name)


class WhatWentWrong(unittest.TestCase):
    def fail(self, error):
        room = Room()
        room.entries = [{"who": "you", "text": "x"}, {"who": "model", "text": ""}]

        def work(visit, stop):
            raise error
        with room.lock:
            room._begin(work)
        room.thread.join(5)
        return room, room.entries[-1]

    def test_the_words_of_a_program_stand_apart(self):
        room, last = self.fail(ModelError("Big One stopped before it was done.", ConnectionResetError(10054, "reset by peer")))
        self.assertEqual((last["note"], last["help"]), ("Big One stopped before it was done.", ["again", "models"]))
        self.assertIn("reset by peer", last["detail"])
        room._clear(None)
        self.assertEqual(last, {"who": "model", "text": ""})      # nothing of it is left for the next try

    def test_who_can_help(self):
        self.assertEqual(self.fail(NeedsUser("The file is gone.", "C:\\x"))[1]["help"], ["models", "again"])
        self.assertEqual(self.fail(LowMemory("Too little. Then press Resume.", "Big One"))[1]["help"], ["again", "models"])
        last = self.fail(PermissionError(13, "Access is denied"))[1]
        self.assertEqual((last["note"], last["help"]), ("Something on this computer got in the way.", ["again"]))
        self.assertIn("Access is denied", last["detail"])

    def test_no_raw_error_in_a_message(self):
        """A message of the models says in words what happened. What the program said goes into the detail."""
        text = Path(models.__file__).read_text("utf-8")
        self.assertEqual(re.findall(r'Error\(f"[^"]*\{(?:error|detail)', text), [])


if __name__ == "__main__":
    unittest.main()
