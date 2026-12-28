"""What the user's computers tell each other about themselves."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import config
from harness import devices
from harness.shop import verdict
from tests.test_sync import Pair

PAGE = r'''
import json, sys
from pathlib import Path
from main import Harness
from harness.pages import PageResult, _Browser, _Tab
harness = Harness(Path(sys.argv[1]) / "h.db", port=0)
harness.store.set_settings({"toured": True})
harness.start()
class Site:
    origin = f"http://{harness.centre.address}"
model = lambda file, mb, **more: {"name": file, "file": file, "mb": mb, **more}
mine = {"id": "a" * 16, "name": "Laptop", "chip": "Small chip", "card": 0, "ram": 16, "room": 9000, "own": False, "models": [model("small", 2600, writes=20, right=8, of=8)]}
other = {"id": "b" * 16, "name": "Desktop", "chip": "Big card", "card": 16, "ram": 32, "room": 15000, "own": True, "models": [model("large", 12000, writes=40, right=8, of=8)]}
sync = harness.centre.sync
sync.address, sync.report, sync.others = lambda: "https://example.org/a/b", lambda: mine, lambda: [other]
result = PageResult()
browser = _Browser(Site.origin, (1200, 850))
tab = _Tab(browser, result, Site)
try:
    tab.open(harness.centre.launch_address())
    tab.pump(1.5)
    tab.evaluate("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Models').click()", 20)
    for _ in range(40):
        if tab.evaluate("Boolean(document.querySelector('.devices'))", 20):
            break
        tab.pump(0.25)
    said = {"rows": tab.evaluate("[...document.querySelectorAll('.devices tbody tr')].map((r) => [...r.children].map((c) => c.firstChild.textContent))", 20), "errors": [str(e) for e in result.errors]}
finally:
    browser.close()
    harness.stop()
print("SAID" + json.dumps(said))
'''

CARD = {"chip": "Big card", "card": 16, "ram": 32, "room": 15000, "own": True}
CHIP = {"chip": "Small chip", "card": 0, "ram": 16, "room": 9000, "own": False}


def model(file, mb, **more):
    return {"name": file.split(".")[0], "file": file, "mb": mb, "context": 8192, **more}


class Devices(unittest.TestCase):
    def test_beside_each_other(self):
        mine = {"id": "a" * 16, "name": "Laptop", **CHIP, "models": [model("small.gguf", 2600, writes=20, right=8, of=8)]}
        other = {"id": "b" * 16, "name": "Desktop", **CARD, "models": [model("Small.gguf", 2600, writes=110, right=7, of=8), model("large.gguf", 12000, writes=40, right=8, of=8)]}
        found = devices.compare(mine, [other], verdict)
        self.assertEqual([c["name"] for c in found["computers"]], ["Laptop", "Desktop"])
        large, small = found["rows"]
        self.assertEqual([c["writes"] for c in small["cells"]], [20, 110])      # the same file, whatever its letters
        self.assertEqual([(c["has"], c["fits"]) for c in large["cells"]], [(False, "big"), (True, "good")])

    def test_nothing_right_is_a_result_too(self):
        row = devices.row("A", "a.gguf", 1, 1, {"quiz": {"rows": [{"right": False}]}, "quick": {"right": 0, "of": 8}})
        self.assertEqual((row["knows"], row["right"], "solved" in row), (0, 0, False))

    def test_what_is_written_down(self):
        had = {"quick": {"right": 7, "of": 8, "writing": 21.456, "reading": 300}, "tuned": {"better": None, "gain": 1.4}, "code": {"rows": [{"passed_on": 1}, {"passed_on": 0}]}}
        self.assertEqual(devices.row("A", "a.gguf", 2600.4, 4096, had), {"name": "A", "file": "a.gguf", "mb": 2600, "context": 4096, "reads": 300, "writes": 21.46, "right": 7, "of": 8, "solved": 0.5})

    def test_strange_files_are_left_out(self):
        good = {"id": "c" * 16, "name": "<b>x</b>" * 20, "room": "9000", "own": 1, "models": [{"name": 5, "file": "f", "mb": -4, "writes": True, "evil": "x"}, "no"]}
        read = devices.read(json.dumps(good).encode())
        self.assertEqual((len(read["name"]), read["room"], read["own"], read["models"]), (30, 0, False, [{"name": "", "file": "f"}]))
        for bad in (b"", b"[]", b"null", b'{"id": "../x", "models": []}', json.dumps({"id": "c" * 16}).encode(), b" " * 300_000):
            self.assertIsNone(devices.read(bad), bad[:30])


class InTheWindow(unittest.TestCase):
    def test_the_table(self):
        if not config.EDGE.exists():
            self.skipTest("needs Edge")
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            (Path(folder) / "machine.toml").write_text(f"[folders]\nhome = '{folder}'\n", "utf-8")
            (Path(folder) / "data").mkdir()
            environment = {**os.environ, "CURLICUE_MACHINE": str(Path(folder) / "machine.toml"), "CURLICUE_DATA": str(Path(folder) / "data"), "PYTHONPATH": str(config.PROJECT_DIR), "PYTHONIOENCODING": "utf-8"}
            environment.pop("CURLICUE_MODELS", None)
            done = subprocess.run([sys.executable, "-c", PAGE, folder], cwd=config.PROJECT_DIR, env=environment, capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertIn("SAID", done.stdout, done.stderr[-2000:])
        said = json.loads(done.stdout.split("SAID")[1])
        self.assertEqual(said, {"rows": [["large", "Too big", "40 tokens a second"], ["small", "20 tokens a second", "Should fit"]], "errors": []})


class ThroughTheCloud(Pair):
    def setUp(self):
        super().setUp()
        for computer, about, models in ((self.a, CHIP, [model("small.gguf", 2600)]), (self.b, CARD, [])):
            with mock.patch.object(devices, "hardware", return_value=about), mock.patch.object(config, "NO_MODELS", True):
                said = {**devices.report(computer.sync.name, {}, None, computer.home / "device.json"), "models": models}
            computer.said, computer.sync.report = said, lambda said=said: said

    def names(self, computer):
        with computer:
            return [(o["name"], o["chip"], len(o["models"])) for o in computer.sync.others()]

    def test_each_sees_the_other(self):
        self.a.go(), self.b.go(), self.a.go()
        self.assertEqual((self.names(self.a), self.names(self.b)), ([(self.b.sync.name, "Big card", 0)], [(self.a.sync.name, "Small chip", 1)]))
        self.b.said["models"].append(model("large.gguf", 12000, writes=40))      # a new result goes along
        self.b.go(), self.a.go()
        self.assertEqual(self.names(self.a)[0][2], 1)
        self.assertEqual(len({self.a.said["id"], self.b.said["id"]}), 2)

    def test_a_computer_that_is_gone(self):
        self.a.go(), self.b.go(), self.a.go()
        with self.a:
            self.a.sync.forget_device(self.b.said["id"])
        self.assertEqual(self.names(self.a), [])
        self.b.go(), self.a.go()                                 # it is not gone after all
        self.assertEqual(len(self.names(self.a)), 1)

    def test_the_full_answers_go_only_when_asked(self):
        sent = lambda: list((self.b.sync.mirror / "answers").glob("*")) if (self.b.sync.mirror / "answers").exists() else []
        self.a.go(), self.b.go()
        self.assertEqual(sent(), [])
        key, m = next(iter(config.MODELS.items()))
        self.a.sync.answers = devices.answers({key: {"quiz": {"rows": [{"question": "Why?", "answer": "Därum"}]}, "limit": {"most": 1}}, "private one": {"quiz": {}}}, self.a.home / "device.json")
        self.a.go(), self.b.go()
        self.assertEqual([f.stem for f in sent()], [self.a.said["id"]])
        self.assertEqual(json.loads(sent()[0].read_text("utf-8"))["models"], [{"name": m.name, "file": m.path.name, "quiz": {"rows": [{"question": "Why?", "answer": "Därum"}]}}])
        self.assertIsNone(self.a.sync.answers)                   # once
        self.assertEqual(len(self.names(self.b)), 1)             # and it is no computer

    def test_no_result_is_no_reason_to_stop(self):
        def broken():
            raise OSError
        self.a.sync.report = broken
        self.a.chat("a", "One")
        self.a.go(), self.b.go()
        self.assertEqual(self.b.texts("a"), ["One"])


if __name__ == "__main__":
    unittest.main()
