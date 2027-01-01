"""Both speeds of a model, optimised and not, and a list of models that is there at once."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness import speeds

PAGE = r'''
import json, sys, threading, time
from pathlib import Path
import config
from main import Harness
from harness.pages import PageResult, _Browser, _Tab
box, shots = Path(sys.argv[1]), sys.argv[2:]
harness = Harness(box / "h.db", port=0)
harness.store.set_settings({"toured": True, "simple": False})
harness.start()
centre = harness.centre
key = next(iter(config.MODELS))
name = config.MODELS[key].name
quick = {"right": 7, "of": 8, "writing": 30, "reading": 300, "answers": []}
centre.workshop.results[key] = {"quick": quick, "tuned": {"better": None, "plain": {"gain": 1.8, "writing": 1.84}, "trials": [{"name": "Plain llama.cpp, nothing set", "writing": 62, "seconds": 20}]}}
class Site:
    origin = f"http://{centre.address}"
result = PageResult()
browser = _Browser(Site.origin, (1200, 900))
tab = _Tab(browser, result, Site)
js = lambda code: tab.evaluate(code, 20)
go = lambda name: js("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === '%s').click()" % name)
card = lambda: js("[...document.querySelectorAll('.model-card')].map((c) => c.innerText).join('\\n')")
def look(name):
    if shots: tab.screenshot(Path(shots[0]) / f"speeds-{name}.png")
said = {}
try:
    tab.open(centre.launch_address())
    tab.pump(1)
    js("document.querySelector('.composer .pick, .pick').click()")
    tab.pump(0.3)
    look("menu")
    said["menu"] = js("[...document.querySelectorAll('.menu-list:not([hidden]) .menu-about')].map((n) => n.textContent)")
    go("Models")
    tab.pump(1.5)
    look("card")
    said["card"] = card()
    # opened again, and the real list takes long: the old one is there
    real, gate = centre.shop.view, threading.Event()
    centre.shop.view = lambda results: (gate.wait(15), {**real(results), "models": []})[1]
    tab.open(centre.launch_address())
    tab.pump(1)
    go("Models")
    tab.pump(1)
    said["old"], said["checks"] = card(), js("!document.querySelector('.checking').hidden")
    gate.set()
    tab.pump(1)
    said["new"] = [card(), js("document.querySelector('.checking').hidden")]
    js("document.querySelector('#nav .view-switch [data-simple=true]').click()")
    tab.pump(0.8)
    js("[...document.querySelectorAll('#nav button')].find((b) => b.title === 'Settings').click()")
    tab.pump(0.5)
    look("settings")
    said["thought"] = harness.store.settings()["thinking"]
    said["pressed"] = js("[...document.querySelectorAll('#sheet .views button')].map((b) => b.getAttribute('aria-pressed'))")
    said["rows"] = js("[...document.querySelectorAll('#sheet .setting')].filter((r) => !r.closest('details:not([open])')).length")
    js("document.querySelector('#sheet .more-settings summary').click()")
    tab.pump(0.3)
    js("document.querySelector('#sheet [aria-label=\"Let models think\"]').click()")
    tab.pump(0.3)
    said["thinks"] = harness.store.settings()["thinking"]
    look("more")
    said["more"] = js("[...document.querySelectorAll('#sheet .setting')].filter((r) => !r.closest('details:not([open])')).length")
    said["name"] = name
finally:
    browser.close()
    harness.stop()
print("SAID" + json.dumps({**said, "errors": [str(e) for e in result.errors]}))
'''


class Both(unittest.TestCase):
    def ask(self, found):
        key = next(iter(config.MODELS))
        with mock.patch.object(speeds, "results", lambda k: found if k == key else None):
            self.assertIsNone(speeds.writing("nobody"))
            return speeds.writing(key)

    def test_what_is_known(self):
        flat = {"writing": 2, "thinking": 2, "editing": 2}
        plain, flags = [{"name": speeds.PLAINLY, "writing": 50, "thinking": 50, "editing": 50}], list(config.MODELS[next(iter(config.MODELS))].flags)
        self.assertIsNone(self.ask(None))
        self.assertIsNone(self.ask({"quick": {}}))
        self.assertEqual(self.ask({"quick": {"writing": 30}}), {"now": 30, "plain": None})
        self.assertEqual(self.ask({"quick": {"writing": 30}, "tuned": {"better": None, "trials": plain, "plain": flat}}), {"now": 100, "plain": 50})
        self.assertEqual(self.ask({"quick": {"writing": 30}, "tuned": {"better": {"flags": flags}, "trials": plain, "plain": flat}}), {"now": 100, "plain": 50})
        # better settings were found, and nobody has pressed Use them yet
        self.assertEqual(self.ask({"quick": {"writing": 30}, "tuned": {"better": {"flags": ["--other", "1"]}, "trials": plain, "plain": flat}}), {"now": 30, "plain": 50})
        # a helper is quick with thinking and changed text, and not with new text: all three count
        self.assertEqual(self.ask({"tuned": {"better": None, "trials": plain, "plain": {"writing": 1, "thinking": 2, "editing": 4}}}), {"now": 85.7, "plain": 50})
        # the plain one ran and its answers went wrong, so nothing was compared with it: no second number
        self.assertEqual(self.ask({"quick": {"writing": 30}, "tuned": {"better": None, "trials": plain, "plain": {"note": "The answers went wrong with this"}}}), {"now": 30, "plain": None})
        # it did not run without settings
        self.assertEqual(self.ask({"quick": {"writing": 30}, "tuned": {"better": None, "trials": [{"name": speeds.PLAINLY, "writing": None}], "plain": {"note": "It did not fit"}}}), {"now": 30, "plain": None})


@unittest.skipUnless(config.EDGE.exists(), "needs Edge")
class InTheWindow(unittest.TestCase):
    def test_both_speeds_and_the_old_list(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            (Path(folder) / "data").mkdir()
            model = Path(folder) / "models" / "one" / "big.gguf"
            model.parent.mkdir(parents=True)
            model.write_bytes(b"x" * 1000)
            (Path(folder) / "machine.toml").write_text(f"[folders]\nhome = '{folder}'\n[models.big]\nname = 'Big One'\npath = '{model}'\ncontext = 16384\nabout = 'Good'\nchat_about = 'Good at many things'\ncan_think = true\n", "utf-8")
            world = {**os.environ, "CURLICUE_MACHINE": str(Path(folder) / "machine.toml"), "CURLICUE_DATA": str(Path(folder) / "data"), "PYTHONPATH": str(config.PROJECT_DIR), "PYTHONIOENCODING": "utf-8"}
            world.pop("CURLICUE_MODELS", None)
            done = subprocess.run([sys.executable, "-c", PAGE, folder, *([os.environ["SHOT"]] if os.environ.get("SHOT") else [])], cwd=config.PROJECT_DIR, env=world, capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertIn("SAID", done.stdout, done.stderr[-2000:])
        said = json.loads(done.stdout.split("SAID")[1])
        both = "114 tokens/s optimised, 62 not optimised"
        self.assertEqual(said["errors"], [])
        self.assertTrue(any("114 tokens/s" in line for line in said["menu"]), said["menu"])
        self.assertFalse(any("not optimised" in line for line in said["menu"]), "the menu in Chat is short")
        self.assertIn(both, said["card"])
        self.assertIn(both, said["old"])
        self.assertTrue(said["checks"], "it says that it is still looking")
        self.assertEqual(said["new"], ["", True])
        self.assertEqual(said["pressed"], ["true", "false"])
        self.assertLessEqual(said["rows"], 6)
        self.assertGreater(said["more"], said["rows"], "a press in a sheet does what it always does")
        self.assertEqual(said["thinks"], not said["thought"])


if __name__ == "__main__":
    unittest.main()
