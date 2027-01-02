"""The very first start: which models it offers for which graphics memory, and the way from the quick start through the tour to the first chat."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import config
from harness import monitor, shop
from harness.shop import Shop, verdict
from tests.test_plain import HARD

# On a made-up computer without any model, in a hidden browser. Downloads are only written down
FIRST = r'''
import json, sys
from pathlib import Path
import config
from main import Harness
from harness.pages import PageResult, _Browser, _Tab
box = Path(sys.argv[1])
harness = Harness(box / "h.db", port=0)
harness.first_view()
harness.start()
class Site:
    origin = f"http://{harness.centre.address}"
result, asked, again = PageResult(), [], []
browser = _Browser(Site.origin, (1200, 800))
tab = _Tab(browser, result, Site)
js = lambda code: tab.evaluate(code, 20)
def press(text):
    for _ in range(40):                                          # a busy computer takes longer to draw it
        if js("[...document.querySelectorAll('#sheet button')].some((b) => b.textContent.trim() === %s && !b.disabled)" % json.dumps(text)):
            break
        tab.pump(0.25)
    found = js("(() => { const b = [...document.querySelectorAll('#sheet button')].find((b) => b.textContent.trim() === %s && !b.disabled); if (b) b.click(); return Boolean(b); })()" % json.dumps(text))
    assert found, text
    tab.pump(0.3)
last = "[...document.querySelectorAll('.tour-foot button')].at(-1)"
shop = harness.centre.shop
def download(repo, files, setup=''):
    asked.append([repo, files])
    shop._show(state="running", repo=repo, done=0, total=1000, speed=0, file="")
shop.download = download
real = shop.starters
shop.starters = lambda gb=0, roomy=False: {**real(gb, roomy), 'program': True}             # nothing is installed in this made-up home
harness.centre.open_again = lambda: again.append(1)
harness.centre.engines.install = lambda kind: asked.append(kind)          # the program is missing here, and a test fetches nothing
harness.centre.engines.missing = lambda: False
click = lambda what: js(f"document.querySelector({json.dumps(what)}).click()")
said = {"unlinked": config.NO_MODELS}
try:
    tab.open(harness.centre.launch_address())
    tab.pump(1.5)
    said["ways"] = js("[...document.querySelectorAll('#sheet .goal b')].map((b) => b.textContent)")
    click("#sheet .goal")                                        # Simple: one suggestion, one button, and nothing to click through
    tab.pump(0.9)
    sheet = lambda: js("document.querySelector('#sheet').innerText")
    said["short"] = [sheet(), js("document.querySelectorAll('#sheet .dots').length"), js("[...document.querySelectorAll('#sheet .finder .row.wrap button')].map((b) => b.textContent)")]
    press("Set it up")
    tab.pump(0.4)
    said["setting"] = sheet()
    press("Pause")
    for _ in range(40):                                          # the page shows it once the PC has answered, and that takes longer while other tests run
        if "Paused" in sheet():
            break
        tab.pump(0.25)
    said["paused"] = sheet()
    press("Go on")
    tab.open(f"{Site.origin}/")                                     # the window is closed and opened again: no question twice, and the setup is there
    tab.pump(1.5)
    said["back"] = sheet()
    press("Pause")
    press("Start over")
    asked.clear()
    shop.load = {"state": "idle"}
    harness.store.set_settings({"picked": False})
    tab.open(f"{Site.origin}/")
    tab.pump(1.5)
    js("document.querySelectorAll('#sheet .goal')[1].click()")
    tab.pump(0.8)
    said["goals"] = js("document.querySelectorAll('#sheet .goal').length")
    js("document.querySelector('#sheet .goal').click()")
    tab.pump(0.8)
    press("Show others")
    said["cards"] = js("document.querySelectorAll('#sheet .firsts .first-card').length")
    press("Get this one")
    said["asked"] = asked
    for _ in range(40):                                          # as above: the next page comes once the PC has answered
        said["page"] = js("document.querySelector('#sheet h2').textContent")
        if said["page"] == "Just ask":
            break
        tab.pump(0.25)
    for _ in range(5):
        press("Next")
    said["waits"] = js(last + ".disabled")
    (box / "a.gguf").write_bytes(b"x")
    config.LINKED_FILE.write_text(json.dumps({"models": {"a": {"name": "A", "path": str(box / "a.gguf"), "context": 4096, "flags": [], "can_think": False}}}), "utf-8")
    shop._show(state="done", key="a")
    shop.tell({"type": "shop", "changed": True})
    tab.pump(0.6)
    press("Start chatting")
    tab.pump(0.3)
    js("document.querySelector('.view-switch [data-simple=true]').click()")
    tab.pump(0.8)
    # the same card under Models, from the first step to the result
    finder = harness.centre.finder
    js("[...document.querySelectorAll('#nav button')].find((b) => b.textContent.includes('Models')).click()")
    tab.pump(0.6)
    card = lambda: js("document.querySelector('.finder h2').textContent")
    finder.workshop.results = {"a": {"quick": {"right": 8, "of": 8, "writing": 27}, "tuned": {"better": {"x": 1}, "gain": 2.6}}}
    finder.saved = {"state": "on", "goal": "all", "now": False, "models": [{"key": "a", "name": "A", "done": ["check"]}]}
    finder.waits = "away"
    finder._changed()
    for _ in range(50):                                          # a busy computer once needed longer than 0.6 seconds
        tab.pump(0.2)
        if card() != "Getting your model ready":
            break
    said["usable"] = card()
    finder.saved.update(state="done", chosen={"chat": "a", "code": "a", "quick": "a"})
    finder.saved["models"][0]["done"].append("tune")
    finder._changed()
    tab.pump(0.6)
    said["result"] = [card(), js("document.querySelector('.find-gain').textContent")]
    # somebody new has the simple view, and the switch in the corner brings the rest
    names = lambda: js("[...document.querySelectorAll('#nav .link')].map((b) => b.getAttribute('aria-label'))")
    look = lambda: [names(), js("document.querySelectorAll('#nav .memory').length"), js("Boolean(document.querySelector('.shop-search'))"), harness.store.settings()["simple"]]
    copied = "[...document.querySelectorAll('.finder button')].find((b) => b.textContent.trim() === 'Copy result')"
    js("navigator.clipboard.writeText = async (text) => { window.copied = text; }; " + copied + ".click()")
    tab.pump(0.2)
    said["copied"] = js("window.copied")
    said["simple"] = look()
    js("document.querySelector('.view-switch [data-simple=false]').click()")
    tab.pump(1.2)
    said["full"] = look()
    js("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Agent').click()")
    tab.pump(0.5)
    js("document.querySelector('.view-switch [data-simple=true]').click()")
    tab.pump(0.8)
    said["left"] = js("document.querySelector('#nav .link[aria-current]').getAttribute('aria-label')")
    said.update(again=again, toured=harness.store.settings()["toured"], errors=[str(e) for e in result.errors])
finally:
    browser.close()
    harness.stop()
print("SAID" + json.dumps(said))
'''


class AModelAlone(unittest.TestCase):
    def test_the_first_download_brings_the_program_along(self):
        """FOUND by walking through as somebody new: Download fetched gigabytes, and nothing could run them until a second button was pressed."""
        from harness.server import Handler
        for missing, doing, wanted in ((True, None, ["model", "vulkan"]), (True, {"kind": "vulkan"}, ["model"]), (False, None, ["model"])):
            asked = []
            page = mock.Mock()
            page.server.shop.download = lambda *what: asked.append("model")
            page.server.engines.missing = lambda: missing
            page.server.engines.doing = doing
            page.server.engines.install = asked.append
            Handler.post_shop_download(page, {"repo": "a/b", "files": ["c.gguf"]})
            self.assertEqual(asked, wanted)


class FirstModels(unittest.TestCase):
    def test_every_size_of_card_gets_something_that_fits(self):
        with mock.patch.object(monitor, "model_room", return_value=(9000, False)):
            for gb in (*Shop.starters()["cards"], 0):
                room, found = monitor.card_room(gb * 1024) if gb else 9000, Shop.starters(gb)["picks"]
                self.assertTrue(found, gb)
                self.assertEqual(len({p["kind"] for p in found}), len(found))
                self.assertFalse({p["files"][0] for p in found} & {m["files"][0] for m in Shop.starters(gb)["rest"]})
                for p in found:
                    self.assertTrue(p.get("shared") and p["experts"] or verdict(Shop.needs(p), room) != "big", (gb, p["name"]))
                    self.assertTrue(Shop.repo_in(p["repo"]) and all(Shop._safe(f) for f in p["files"]))
                    self.assertEqual(p["fits_here"], verdict(Shop.needs(p), 9000))
                if gb >= 8 or not gb:
                    self.assertEqual((found[0]["kind"], verdict(Shop.needs(found[0]), room)), ("all", "good"))
            sizes = [Shop.starters(gb)["picks"][0]["mb"] for gb in Shop.starters()["cards"] if gb >= 8]
            self.assertEqual(sizes, sorted(sizes))               # more memory never gives a smaller one

    def test_who_gets_what(self):
        """The list has the best first. Shared memory is slow to read, so there a model that uses a part of itself goes first, and a full disk gets a smaller one."""
        row = lambda name, kind, gb, **more: {"name": name, "kind": kind, "repo": "a/b", "files": [f"{name}.gguf"], "bytes": gb * 2**30, **more}
        models = [row("huge", "all", 30), row("dense", "all", 9), row("parts", "all", 8, experts=True), row("tiny", "all", 2), row("table", "code", 40, card=5000), row("whale", "big", 25, experts=True), row("wall", "big", 60, experts=True)]
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "s.json"
            file.write_text(json.dumps({"checked": "", "models": models}), "utf-8")
            with mock.patch.object(shop, "STARTERS", file), mock.patch.object(monitor, "own_card", lambda: 16000), mock.patch.object(monitor, "reading", lambda: {"ram_total": 32000}):
                for room, own, free, names in ((16000, True, 500, ["dense", "table", "whale"]), (16000, False, 500, ["parts", "table"]), (16000, True, 20, ["dense"]), (16000, True, 8, ["tiny"]), (4000, True, 500, ["tiny", "whale"])):
                    with mock.patch.object(shop.shutil, "disk_usage", return_value=mock.Mock(free=free * 10**9)), mock.patch.object(monitor, "model_room", return_value=(room, own)):
                        seen = Shop.starters()
                        self.assertEqual([m["name"] for m in seen["picks"]], names, (room, own, free))
                        self.assertEqual(len(seen["picks"]) + len(seen["rest"]), len(models))

    def test_good_answers_go_before_speed(self):
        """On a large card the quick one is not the smallest. A good coder may have a part of itself outside the card, but only on a card, and not on a tiny one."""
        row = lambda name, kind, gb, **more: {"name": name, "kind": kind, "repo": "a/b", "files": [f"{name}.gguf"], "bytes": int(gb * 2**30), **more}
        models = [row("wise", "all", 20), row("swift", "all", 10, experts=True, also=["small"]), row("fine", "all", 5), row("coder", "code", 16, experts=True), row("coder2", "code", 11.7, experts=True), row("weak", "code", 6),
                  row("tiny", "small", 3), row("handy", "small", 2.9, also=["all"])]
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "s.json"
            file.write_text(json.dumps({"checked": "", "models": models}), "utf-8")
            with mock.patch.object(shop, "STARTERS", file):
                for gb, names in ((4, ["handy"]), (6, ["handy", "coder2", "tiny"]), (8, ["fine", "coder2", "tiny"]), (12, ["fine", "coder2", "swift"]), (16, ["swift", "coder2", "tiny"]), (32, ["wise", "coder", "swift"])):
                    picks = Shop.starters(gb)["picks"]
                    self.assertEqual([m["name"] for m in picks], names, gb)
                    self.assertEqual([bool(m.get("shared")) for m in picks if m["kind"] == "code"], [gb < 16] * (gb > 4), gb)
                with mock.patch.object(monitor, "model_room", return_value=(9000, False)), mock.patch.object(shop.shutil, "disk_usage", return_value=mock.Mock(free=10**12)):
                    self.assertEqual([m["name"] for m in Shop.starters()["picks"]], ["fine", "weak", "tiny"], "memory that is shared already has nothing to share out")

    def test_a_very_small_computer_still_gets_the_smallest(self):
        with mock.patch.object(monitor, "model_room", return_value=(1500, False)):
            found = Shop.starters()["picks"]
        self.assertEqual((len(found), found[0]["fits_here"]), (1, "big"))


class FirstView(unittest.TestCase):
    def test_only_somebody_new_starts_simple(self):
        from harness.store import Store
        from main import Harness
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            for number, (saved, no_models, simple) in enumerate([({}, True, True), ({"toured": True}, True, False), ({}, False, False), ({"simple": True, "toured": True}, False, True)]):
                asks = not saved and no_models
                store = Store(Path(folder) / f"{number}.db")
                store.set_settings(saved)
                with mock.patch.object(config, "NO_MODELS", no_models), mock.patch.object(config, "TALKS_DIR", Path(folder) / "none"):
                    Harness.first_view(mock.Mock(store=store))
                    Harness.first_view(mock.Mock(store=store))   # decided once
                self.assertEqual((store.settings()["simple"], store.settings()["picked"]), (simple, not asks), saved)
                store.close()


class FirstStart(unittest.TestCase):
    def test_from_nothing_to_the_first_chat(self):
        if not config.EDGE.exists():
            self.skipTest("needs Edge")
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            (Path(folder) / "machine.toml").write_text(f"[folders]\nhome = '{folder}'\n", "utf-8")
            environment = {**os.environ, "CURLICUE_MACHINE": str(Path(folder) / "machine.toml"), "CURLICUE_DATA": str(Path(folder) / "data"), "PYTHONPATH": str(config.PROJECT_DIR), "PYTHONIOENCODING": "utf-8"}
            environment.pop("CURLICUE_MODELS", None)
            (Path(folder) / "data").mkdir()
            done = subprocess.run([sys.executable, "-c", FIRST, folder], cwd=config.PROJECT_DIR, env=environment, capture_output=True, text=True, encoding="utf-8", timeout=150)
        self.assertIn("SAID", done.stdout, done.stderr[-2000:])
        said = json.loads(done.stdout.split("SAID")[1])
        self.assertTrue(said["unlinked"] and said["cards"])
        self.assertEqual((said["ways"], said["goals"]), (["Simple", "Advanced"], 4))
        self.assertIn("This one suits your computer", said["short"][0])
        self.assertRegex(said["short"][0], r"takes about [^.]+(min|h)")
        self.assertEqual(said["short"][1:], [0, ["Set it up"]])
        self.assertRegex(said["setting"], r"(?s)Getting your model ready.*About .* left.*goes on when you open it again")
        self.assertRegex(said["paused"], r"(?s)Paused.*What is done is kept.*Go on")
        self.assertIn("Getting your model ready", said["back"])
        for text in (said["short"][0], said["setting"], said["paused"]):
            self.assertEqual([line for line in text.split("\n") if HARD.search(line)], [])
        self.assertEqual((said["usable"], said["result"]), ("You can start. The rest happens by itself", ["This is best on your computer", "2.6 times as fast as when it arrived."]))
        self.assertEqual(len(said["asked"]), 1)
        self.assertIn(len(said["asked"][0][1]), (2, 3))          # the model, its eyes, and its predictor if there is room
        self.assertEqual(said["page"], "Just ask")
        self.assertEqual(said["simple"], [["Chat", "Image", "Other", "Toys", "Models"], 0, False, True])
        self.assertEqual((said["full"][0], said["full"][2:]), (["Chat", "Image", "Other", "Agent", "Toys", "Models"], [True, False]))
        self.assertGreater(said["full"][1], 0)                   # how full the memory is
        self.assertEqual(said["left"], "Chat")                   # Agent is gone, so it cannot stay open
        self.assertIn("A: 27 tokens a second, 2.6x as fast as when it arrived, 8 of 8 right", said["copied"])
        self.assertEqual((said["waits"], said["again"], said["toured"], said["errors"]), (True, [1], True, []))


if __name__ == "__main__":
    unittest.main()
