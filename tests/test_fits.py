"""What fits a graphics card: Windows keeps a part of it, and some files hold tables that never go there. Nothing here looks at this computer's own card."""
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import config
from harness import gguf, models, monitor, shop
from harness.shop import FEW_AT_ONCE, Shop, name_of, shares_well, verdict


def model_file(path, tensors, experts=0):
    """A model file with these tensors, [(name, bytes)]. Only its first part is real, the rest is a hole."""
    text = lambda s: struct.pack("<Q", len(s)) + s.encode()
    facts = [("general.architecture", 8, text("tiny")), ("tiny.expert_count", 4, struct.pack("<I", experts)), ("general.alignment", 4, struct.pack("<I", 64))]
    head = b"GGUF" + struct.pack("<IQQ", 3, len(tensors), len(facts)) + b"".join(text(k) + struct.pack("<I", kind) + v for k, kind, v in facts)
    at = 0
    for name, size in tensors:
        head += text(name) + struct.pack("<IQIQ", 1, 8, 0, at)
        at += size
    whole = -(-len(head) // 64) * 64 + at
    with open(path, "wb") as file:
        file.write(head)
        file.truncate(whole)


class Room(unittest.TestCase):
    def setUp(self):
        self.held = mock.patch.dict(monitor._held, {"least": 0, "again": 0.0})
        self.held.start()
        self.addCleanup(self.held.stop)

    def test_windows_keeps_a_part_of_the_card(self):
        self.assertEqual(monitor.card_room(16304, 700), 15404)                    # never more than can be used at all
        for card, held, fits, not_any_more in ((16304, 1700, 11800, 14200), (12288, 1300, 7500, 11000), (8192, 1000, 4400, 6500)):
            room = monitor.card_room(card, held)
            self.assertEqual((verdict(fits, room), verdict(not_any_more, room)), ("good", "big"), card)
            self.assertLessEqual(fits * 1.03 + 1000, card - 900 - held, "what fits well leaves Windows its part")

    def look(self, used, model):
        with (mock.patch.object(monitor, "own_card", lambda: 16304), mock.patch.object(monitor, "_card_used", lambda: used), mock.patch.object(monitor, "processes", lambda: [(7, 1, "llama-server.exe"), (8, 1, "game.exe")]),
              mock.patch.object(monitor, "_per_program", lambda counter: [(7, model * 2**20), (8, 300 * 2**20)])):
            monitor._held["again"] = 0.0
            return monitor.held_mb(), monitor.model_use()

    def test_a_running_model_or_a_game_does_not_change_what_is_suggested(self):
        self.assertEqual(self.look(13700, 12000), (1700, (12000, 12000)))         # only the model itself is taken off
        self.assertEqual(self.look(9700, 0)[0], 1700)                             # a game started: the least that was seen counts
        self.assertEqual(self.look(1600, 0)[0], 1600)

    def test_without_an_answer_from_windows(self):
        with mock.patch.object(monitor, "own_card", lambda: 16304), mock.patch.object(monitor, "_card_used", lambda: None), mock.patch.object(monitor, "_per_program", lambda counter: []), mock.patch.object(monitor, "processes", lambda: []):
            self.assertEqual(monitor.held_mb(), monitor.HELD_MB)
        with mock.patch.object(monitor, "own_card", lambda: 0):
            self.assertIsNone(monitor.model_use())


class Tables(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.home = Path(holder.name)
        self.small = mock.patch.object(gguf, "_ON_DISK", 2**20)                   # so that the files of this test can be small
        self.small.start()
        self.addCleanup(self.small.stop)

    def test_a_table_that_stays_on_the_disk_is_not_counted(self):
        file = self.home / "one.gguf"
        model_file(file, [("blk.0.attn.weight", 3 * 2**20), ("per_layer_token_embd.weight", 5 * 2**20), ("output.weight", 2**20)])
        self.assertEqual(gguf.table_bytes(file), 5 * 2**20)
        self.assertAlmostEqual(Shop.card_size(file), 4, delta=0.01)
        self.assertAlmostEqual(Shop.size_of(file), 9, delta=0.01)
        plain = self.home / "plain.gguf"
        model_file(plain, [("token_embd.weight", 5 * 2**20), ("per_layer_token_embd.weight", 2**19)])      # too small to be left there
        self.assertEqual(gguf.table_bytes(plain), 0)

    def test_it_may_be_a_file_of_its_own(self):
        model_file(self.home / "two-00001-of-00002.gguf", [("blk.0.attn.weight", 3 * 2**20)])
        model_file(self.home / "two-00002-of-00002.gguf", [("per_layer_token_embd.weight", 7 * 2**20)])
        self.assertAlmostEqual(Shop.card_size(self.home / "two-00001-of-00002.gguf"), 3, delta=0.01)

    def test_a_broken_file_counts_whole(self):
        (self.home / "broken.gguf").write_bytes(b"x" * 2**20)
        self.assertEqual(Shop.card_size(self.home / "broken.gguf"), 1)


class FirstSettings(unittest.TestCase):
    def test_what_a_new_model_starts_with(self):
        from harness import workshop
        with mock.patch.object(workshop, "knows", lambda program, flag: True):
            self.assertEqual(Shop._first_flags("good", 8), shop.PLAIN)
            self.assertEqual(Shop._first_flags("tight", 0), shop.PLAIN)
            self.assertEqual(Shop._first_flags("big", 8), [*shop.PLAIN[2:], "--fit-target", "2048"])
            self.assertNotIn("-ngl", Shop._first_flags("tight", 8))
            self.assertNotIn("--fit-target", Shop._first_flags("big", 0))
        with mock.patch.object(workshop, "knows", lambda program, flag: False):   # an older llama-server would not start with it
            self.assertEqual(Shop._first_flags("big", 8), shop.PLAIN[2:])

    def test_a_card_too_small_to_count_on_never_gets_a_whole_model(self):
        """A laptop with 2 GB of NVIDIA beside the chip in its processor: the model programs choose the 2 GB."""
        from harness import monitor
        for cards, small in (([("NVIDIA GeForce MX450", 2048), ("Intel(R) Iris(R) Xe Graphics", 128)], True), ([("NVIDIA GeForce RTX 4060 Laptop GPU", 8188), ("Intel(R) UHD Graphics", 128)], False),
                             ([("AMD Radeon 780M Graphics", 2048)], False), ([("Intel(R) Arc(TM) Graphics", 2048)], False), ([("NVIDIA GeForce GT 1030", 2048), ("NVIDIA GeForce RTX 3060", 12288)], False)):
            monitor.own_card.cache_clear()
            self.addCleanup(monitor.own_card.cache_clear)
            with mock.patch.object(monitor, "graphics", return_value=cards):
                self.assertEqual(monitor.small_card(), small, cards)
                self.assertEqual("-ngl" in Shop._first_flags("good", 0), not small, cards)

    def test_a_card_that_was_taken_out_does_not_count(self):
        """Windows keeps every card that was ever in the computer in its registry."""
        from harness import monitor, report
        keys = {"0000": ("NVIDIA GeForce RTX 3090", 24576), "0001": ("NVIDIA GeForce RTX 4060", 8188)}
        class Key:
            def __init__(self, place, name):
                if name[-4:] not in keys:
                    raise OSError
                self.row = keys[name[-4:]]
            __enter__, __exit__ = lambda self: self, lambda self, *_: None
        def value(key, what):
            return {"DriverDesc": key.row[0], "HardwareInformation.qwMemorySize": key.row[1] * 2**20}.get(what, "1"), 0
        fake = mock.Mock(OpenKey=Key, QueryValueEx=value, HKEY_LOCAL_MACHINE="")
        with mock.patch.object(monitor, "winreg", fake), mock.patch.object(report, "winreg", fake):
            for there, names in (({1}, ["NVIDIA GeForce RTX 4060"]), (None, [name for name, _ in keys.values()])):      # None: Windows did not say, so all of them as before
                with mock.patch.object(monitor, "working", lambda: there):
                    self.assertEqual([name for name, _ in monitor.graphics()], names)
                    self.assertEqual([row[0] for row in report.drivers()], names)

    def test_windows_says_which_chips_are_there(self):
        from harness import monitor
        there = monitor.working()
        self.assertTrue(there is None or there and all(type(number) is int for number in there), there)

    def test_who_can_be_shared_between_card_and_memory(self):
        with mock.patch.object(monitor, "own_card", lambda: 16304), mock.patch.object(monitor, "reading", lambda: {"ram_total": 32000}):
            self.assertTrue(shares_well(27000, 8, True))
            self.assertFalse(shares_well(27000, 0, True) or shares_well(40000, 8, True) or shares_well(27000, 8, False))
        for name, few in (("Some-35B-A3B-GGUF", True), ("big_8x7B", True), ("Name-E4B-it", False), ("Name-27B", False)):
            self.assertEqual(bool(FEW_AT_ONCE.search(name_of("model-Q4_K_M.gguf", f"somebody/{name}"))), few, name)

    def test_overlays_of_games_stay_out_of_the_model(self):
        self.assertEqual(models.CLEAR, {"VK_LOADER_LAYERS_DISABLE": "~implicit~"})


PAGE = r'''
import json, sys
from pathlib import Path
from main import Harness
from harness import monitor, share
from harness.pages import PageResult, _Browser, _Tab
from harness.shop import Shop
monitor.own_card, monitor.model_room, monitor.reading = lambda: 16304, lambda: (15226, True), (lambda real: lambda: {**real(), "ram_total": 32000})(monitor.reading)
share.blind = lambda: {"maker": "NVIDIA", "page": "https://www.nvidia.com/en-us/drivers/"}
GB = 2**30
Shop._ask = lambda self, path, **more: [{"type": "file", "path": name, "size": size} for name, size in (("Some-35B-A3B-Q2.gguf", 10 * GB), ("Some-35B-A3B-Q3.gguf", int(11.2 * GB)), ("Some-35B-A3B-Q6.gguf", 24 * GB), ("Some-35B-A3B-BF16.gguf", 65 * GB), ("mtp-Some-35B-A3B.gguf", GB))]
harness = Harness(Path(sys.argv[1]) / "h.db", port=0)
harness.store.set_settings({"toured": True, "simple": False})
harness.start()
centre = harness.centre
class Site:
    origin = f"http://{centre.address}"
result = PageResult()
browser = _Browser(Site.origin, (1200, 900))
tab = _Tab(browser, result, Site)
js = lambda code: tab.evaluate(code, 20)
def look(name):
    tab.pump(0.6)
    if sys.argv[2:]: tab.screenshot(Path(sys.argv[2]) / f"fits-{name}.png")
said = {}
try:
    tab.open(centre.launch_address())
    tab.pump(1)
    centre.workshop.now = {"key": "big", "name": "Big One", "mode": "tune", "length": "medium", "begun": 0, "rows": [], "problem": "", "better": {}, "advice": "A smaller size of it will be several times as fast.",
                           "trials": [{"name": "As it is now", "seconds": 20, "reading": 100, "writing": 20, "editing": 20, "free": 5000, "state": "done"}, {"name": "Plain llama.cpp, nothing set", "seconds": 62, "reading": 40, "writing": 7, "editing": 6, "free": 5200, "state": "done"}],
                           "plain": {"gain": 3.1, "writing": 2.86, "reading": 2.5, "editing": 3.33}}
    js("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Models').click()")
    tab.pump(1.2)
    look("advice")
    said["advice"] = js("document.querySelector('.shop-now')?.innerText || ''")
    said["blind"] = js("import('/js/share.js').then(async (m) => { await m.lookForChip(); const b = m.blindBanner(); return [b.textContent, b.querySelector('a').href]; })")
    js("(() => { const row = document.querySelector('.shop-search'), box = row.querySelector('input'); box.value = 'somebody/Some-35B-A3B-GGUF'; box.dispatchEvent(new Event('input', { bubbles: true })); row.querySelector('button').click(); })()")
    for _ in range(40):
        if js("document.querySelectorAll('#sheet .size-row').length"): break
        tab.pump(0.25)
    js("document.querySelectorAll('#sheet details').forEach((d) => { d.open = true; })")
    look("sizes")
    said["sizes"] = js("[...document.querySelectorAll('#sheet .sizes .size-row')].map((r) => [r.querySelector('b').textContent + (r.querySelector('.faint')?.textContent || ''), r.querySelector('.pill')?.textContent])")
finally:
    browser.close()
    harness.stop()
print("SAID" + json.dumps({**said, "errors": [str(e) for e in result.errors]}))
'''


@unittest.skipUnless(config.EDGE.exists(), "needs Edge")
class InTheWindow(unittest.TestCase):
    def test_the_advice_and_the_sizes(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            (Path(folder) / "data").mkdir()
            (Path(folder) / "machine.toml").write_text(f"[folders]\nhome = '{folder}'\n", "utf-8")
            world = {**os.environ, "CURLICUE_MACHINE": str(Path(folder) / "machine.toml"), "CURLICUE_DATA": str(Path(folder) / "data"), "PYTHONPATH": str(config.PROJECT_DIR), "PYTHONIOENCODING": "utf-8"}
            world.pop("CURLICUE_MODELS", None)
            done = subprocess.run([sys.executable, "-c", PAGE, folder, *([os.environ["SHOT"]] if os.environ.get("SHOT") else [])], cwd=config.PROJECT_DIR, env=world, capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertIn("SAID", done.stdout, done.stderr[-2000:])
        said = json.loads(done.stdout.split("SAID")[1])
        self.assertEqual(said["errors"], [])
        self.assertIn("several times as fast", said["advice"])
        self.assertIn("Mostly a new driver from NVIDIA helps.", said["blind"][0])
        self.assertEqual(said["blind"][1], "https://www.nvidia.com/en-us/drivers/")
        self.assertIn("3.1× as fast as plain llama.cpp with nothing set, for the same work. Writes 2.86×, reads 2.5×, edits 3.33×.", said["advice"])
        self.assertEqual([pill for _, pill in said["sizes"]].count("Shared with memory"), 1, said["sizes"])
        self.assertIn("The best one for this computer", said["sizes"][0][0])
        self.assertIn("Q2", said["sizes"][0][0], "with its predictor the smaller file fits well, and the two together are faster")


if __name__ == "__main__":
    unittest.main()
