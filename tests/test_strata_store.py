"""Installing Strata with one button, against a made-up download. Nothing goes online, and no real Strata is touched."""
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parents[1]))
import config
from harness import strata, strata_store
from harness.files import CommandError

FAKE = r'''
import json, os, sys, time
from pathlib import Path
home = Path(__file__).parents[1]
with open(home / "calls.txt", "a", encoding="utf-8") as f:
    f.write(json.dumps({"args": sys.argv[1:], "engines": os.environ.get("STRATA_COMPONENTS_DIR"), "key": os.environ.get("STRATA_API_KEY")}) + "\n")
mode = os.environ.get("MADE_UP", "")
if sys.argv[1] == "--version":
    print("strata 1"); sys.exit(1 if mode == "broken" else 0)
if mode == "slow": time.sleep(60)
for n in (10, 60): print(json.dumps({"event": "progress", "percent": n}), flush=True)
print(json.dumps({"event": "done"})); sys.exit(5 if mode == "unsigned" else 7 if mode == "serving" else 0)
'''


def packed(inside=""):
    box = io.BytesIO()
    with zipfile.ZipFile(box, "w") as z:
        z.writestr(inside + "bin/strata.cmd", f'@echo off\r\n"{sys.executable}" "%~dp0made_up.py" %*\r\n')
        z.writestr(inside + "bin/made_up.py", FAKE)
        z.writestr(inside + "/".join(["a_long_name_for_a_folder"] * 12) + "/deep.txt", "x")      # deeper than 260 letters
    return box.getvalue()


class Install(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.apps, self.said, self.busy = Path(holder.name).resolve() / "apps", [], False
        self.addCleanup(lambda: strata_store.shutil.rmtree(strata.longer(self.apps), ignore_errors=True))
        self.store = strata_store.StrataStore(self.said.append, lambda: self.busy)
        self.data = packed()
        for patch in (mock.patch.object(strata, "HOME", self.apps / "strata"), mock.patch.object(strata.shutil, "which", lambda name: None), mock.patch.object(strata_store, "ROOM_GB", 0.01),
                      mock.patch.dict("os.environ", {"STRATA_DATA_DIR": str(self.apps / "nobody"), "STRATA_API_KEY": "not-ours"}), mock.patch.object(strata_store.StrataStore, "_fetch", lambda _: io.BytesIO(self.data))):
            patch.start()
            self.addCleanup(patch.stop)

    def known(self, data=None):
        """The made-up file is the one that we expect."""
        self.data = data or self.data
        patch = mock.patch.dict(strata_store.PACKED, {"bytes": len(self.data), "sha256": hashlib.sha256(self.data).hexdigest()})
        patch.start()
        self.addCleanup(patch.stop)

    def done(self, seconds=30):
        end = time.monotonic() + seconds
        while self.store.doing and time.monotonic() < end:
            time.sleep(0.05)
        self.assertIsNone(self.store.doing)

    def calls(self):
        return [json.loads(line) for line in (strata.HOME / "terminal" / "calls.txt").read_text("utf-8").splitlines()]

    def nothing_left(self):
        self.assertEqual([p.name for p in self.apps.iterdir()] if self.apps.exists() else [], [])

    def test_in_renewed_and_out_again(self):
        self.known()
        self.assertEqual((self.store.view("AMD Radeon RX 1")["here"], self.store.view("AMD Radeon RX 1")["engine"]), (False, "about 0.9 GB"))
        self.store.install()
        with self.assertRaises(CommandError):                    # not twice at once
            self.store.install()
        self.done()
        self.assertEqual(self.store.problem, "")
        view = self.store.view()
        self.assertTrue(view["here"] and view["ours"])
        self.assertEqual(strata.program(), strata.HOME / "terminal" / "bin" / "strata.cmd")
        first, second = self.calls()
        self.assertEqual((first["args"], second["args"]), (["--version"], ["update", "--yes", "--output", "jsonl", "--no-engine"]))
        self.assertEqual((second["engines"], second["key"]), (str(strata.HOME / "components"), None))      # a place of our own, and no key of somebody else
        self.store.renew()
        self.done()
        self.assertNotIn("--no-engine", self.calls()[-1]["args"])
        self.assertIn(0.6, [s["doing"]["part"] for s in self.said if s["doing"]])
        self.store.remove()
        self.nothing_left()

    def test_a_folder_more_inside(self):
        self.known(packed("strata-control/"))
        self.store.install()
        self.done()
        self.assertEqual((self.store.problem, self.store.view()["ours"]), ("", True))

    def test_what_is_not_the_file_we_know_is_thrown_away(self):
        self.store.install()
        self.done()
        self.assertIn("damaged", self.store.problem)
        self.nothing_left()

    def test_one_that_does_not_start_is_not_kept(self):
        self.known()
        with mock.patch.dict("os.environ", {"MADE_UP": "broken"}):
            self.store.install()
            self.done()
        self.assertIn("does not start", self.store.problem)
        self.nothing_left()

    def test_without_its_newest_version_the_known_one_does(self):
        self.known()
        with mock.patch.dict("os.environ", {"MADE_UP": "unsigned"}):
            self.store.install()
            self.done()
            self.assertEqual((self.store.problem, self.store.view()["ours"]), ("", True))
            self.store.renew()
            self.done()
            self.assertIn("not signed", self.store.problem)

    def test_stop(self):
        self.known()
        with mock.patch.dict("os.environ", {"MADE_UP": "slow"}):
            self.store.install()
            end = time.monotonic() + 20
            while (self.store.doing or {}).get("doing") != "Looking for a newer one" and time.monotonic() < end:
                time.sleep(0.05)
            time.sleep(0.5)
            self.store.stop()
            self.done(10)

    def test_one_installed_by_hand_is_left_alone(self):
        self.known()
        own = self.apps / "nobody" / "terminal" / "current" / "bin" / "strata.cmd"
        own.parent.mkdir(parents=True)
        own.write_text("@exit /b 0")
        self.assertEqual((strata.program(), self.store.view()["ours"]), (own, False))
        for press in (self.store.install, self.store.renew, self.store.remove):
            with self.assertRaises(CommandError):
                press()
        self.assertTrue(own.exists())

    def test_not_while_a_model_runs(self):
        self.known()
        self.store.install()
        self.done()
        self.busy = True
        for press in (self.store.renew, self.store.remove):
            with self.assertRaises(CommandError):
                press()

    def test_the_real_file_is_written_down_whole(self):
        self.assertRegex(strata_store.PACKED["sha256"], r"^[0-9a-f]{64}$")
        self.assertIn(strata_store.VERSION, strata_store.PACKED["url"])
        self.assertEqual([strata_store.engine_size(c) for c in ("NVIDIA GeForce", "Intel Arc", "")], ["0.7 to 1.3 GB", "about 0.1 GB", "0.1 to 1.3 GB"])


PAGE = r'''
import json, sys
from pathlib import Path
import config
from main import Harness
from harness import monitor, strata, strata_store
from harness.finder import Finder
from harness.pages import PageResult, _Browser, _Tab
box, shots = Path(sys.argv[1]), sys.argv[2:]
strata.shutil.which = lambda name: None
monitor.own_card = lambda: 16000
monitor.graphics = lambda: [("AMD Radeon RX 1", 16000)]
Finder._experts = lambda self, key: True
strata.runs = lambda path: True
harness = Harness(box / "h.db", port=0)
harness.start()
centre = harness.centre
centre.shop.size_of = centre.shop.card_size = lambda path: 30000
pick = {"kind": "all", "name": "Good One", "maker": "a maker", "about": "Good at most things", "repo": "a/b", "files": ["b.gguf"], "bytes": 5 * 2**30, "sees": True, "quicker": True, "have": True, "fits_here": "good"}
centre.shop.starters = lambda gb=0, roomy=False: {"picks": [pick], "chip": "AMD Radeon RX 1", "free": 10**12, "program": True, "room": 20000, "cards": [8, 16], "gb": 0, "own": True, "checked": ""}
asked = []
centre.strata.install = lambda: asked.append("install")
centre.finder.start = lambda *a: asked.append(list(a[-2:]))
harness.store.set_settings({"toured": True, "simple": False})
class Site:
    origin = f"http://{centre.address}"
result = PageResult()
browser = _Browser(Site.origin, (1200, 900))
tab = _Tab(browser, result, Site)
js = lambda code: tab.evaluate(code, 20)
press = lambda where, name: js("[...document.querySelectorAll('%s')].find((b) => b.textContent.trim() === '%s').click()" % (where, name))
def look(name):
    tab.pump(0.6)
    if shots: tab.screenshot(Path(shots[0]) / f"strata-{name}.png")
said = {}
try:
    tab.open(centre.launch_address())
    tab.pump(1)
    js("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Models').click()")
    tab.pump(1)
    js("[...document.querySelectorAll('.shop-room button')].find((b) => b.textContent === 'Install Strata').scrollIntoView({ block: 'center' })")
    look("card")
    press(".shop-room button", "Install Strata")
    look("sheet")
    said["sheet"] = js("document.querySelector('#sheet').innerText")
    press("#sheet button", "Install Strata")
    tab.pump(0.5)
    centre.strata.doing = {"doing": "Downloading", "part": 0.4}; centre.strata._show()
    look("doing")
    said["doing"] = js("document.querySelector('.shop-room').innerText.includes('Downloading')")
    centre.strata.doing, centre.strata.problem = None, "The download arrived damaged."; centre.strata._show()
    tab.pump(0.6)
    said["problem"] = js("document.querySelector('.shop-room').innerText.includes('arrived damaged')")
    js("document.querySelector('.shop-room').scrollTo(0, 0)")
    press(".finder button", "Find my best model")
    js("document.querySelector('.goal').click()")
    look("finder")
    said["finder"] = js("document.querySelector('.finder').innerText")
    js("[...document.querySelectorAll('.finder label')].find((l) => l.textContent.includes('Strata')).querySelector('input').click()")
    press(".finder button", "Make it fast")
    tab.pump(0.5)
finally:
    browser.close()
    harness.stop()
print("SAID" + json.dumps({"said": said, "asked": asked, "errors": result.errors}))
'''


@unittest.skipUnless(config.EDGE.exists(), "needs Edge")
class InTheWindow(unittest.TestCase):
    def test_the_button_and_the_tick(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            home, model = Path(folder), Path(folder) / "models" / "big.gguf"
            model.parent.mkdir()
            (home / "data").mkdir()
            model.write_bytes(b"x" * 1000)
            (home / "machine.toml").write_text(f"[folders]\nhome = '{folder}'\n[models.big]\nname = 'Big One'\npath = '{model}'\ncontext = 16384\nabout = 'Good'\nchat_about = 'Good'\nflags = ['--n-cpu-moe', '20', '--cpu-moe']\n", "utf-8")
            world = {**os.environ, "CURLICUE_MACHINE": str(home / "machine.toml"), "CURLICUE_DATA": str(home / "data"), "PYTHONPATH": str(config.PROJECT_DIR), "PYTHONIOENCODING": "utf-8", "STRATA_DATA_DIR": str(home / "nobody")}
            world.pop("CURLICUE_MODELS", None)
            done = subprocess.run([sys.executable, "-c", PAGE, folder, *([os.environ["SHOT"]] if os.environ.get("SHOT") else [])], cwd=config.PROJECT_DIR, env=world, capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertIn("SAID", done.stdout, done.stderr[-2000:])
        found = json.loads(done.stdout.split("SAID")[1])
        self.assertEqual(found["errors"], [])
        said = found["said"]
        self.assertIn("about 0.9 GB", said["sheet"])
        self.assertIn("64 MB", said["sheet"])
        self.assertTrue(said["doing"] and said["problem"])
        self.assertIn("Big One with Strata", said["finder"])
        self.assertEqual(found["asked"], ["install", [True, False]], "Strata was ticked, and the build for the card was not")


if __name__ == "__main__":
    unittest.main()
