"""The window while several pictures are made: one toy for all of them and a bar for the whole, and memory bars that hold long names. In a hidden browser, with made-up pictures."""
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
import main
from harness import monitor
from harness.pages import PageResult, _Browser, _Tab

NAME = "Some-Very-Long-Model-Name-27B-Instruct-Extra-UD-Q4_K_XL-v2-final"


@unittest.skipUnless(config.EDGE.exists(), "needs Edge")
class Waiting(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        reading = {**monitor.reading(), "gpu_own": True, "gpu_used": 14000, "gpu_total": 16000, "ram_total": 32000, "ram_free": 9000}
        users = {"gpu": [["The model", 13000], ["Other", 300]], "ram": [["The model", 6000], ["Another program with quite a long name as well", 5000], ["Other", 900]]}
        for change in (mock.patch.object(config, "PICTURES_DIR", Path(box.name)), mock.patch.object(config.PictureModel, "ready", lambda _: True), mock.patch.object(monitor, "reading", lambda: reading)):
            change.start()
            self.addCleanup(change.stop)
        harness = main.Harness(Path(box.name) / "w.db", port=0)
        self.addCleanup(harness.stop)
        self.centre = harness.centre
        self.centre.loaded = lambda: NAME
        harness.start()
        harness.store.set_settings({"toured": True})
        result, site = PageResult(), type("Site", (), {"origin": f"http://{self.centre.address}"})
        browser = _Browser(site.origin, (1300, 1000))
        self.addCleanup(browser.close)
        self.tab = _Tab(browser, result, site)
        self.tab.open(self.centre.launch_address())
        self.users, self.reading = users, reading
        self.tab.pump(1)

    def js(self, code):
        return self.tab.evaluate(code, 20)

    def test_long_names_stay_inside_the_memory_bars(self):
        self.centre.store.broadcast({"type": "gauges", **self.reading, "users": self.users, "loaded": NAME})
        self.centre.users = self.users
        for size in ("262px", "220px"):
            self.js(f"document.querySelector('#nav').style.width = '{size}'")
            self.tab.pump(0.2)
            found = json.loads(self.js("""(() => { const edge = document.querySelector('#nav').getBoundingClientRect().right - 10, all = [...document.querySelectorAll('.memory, .memory *')];
              return JSON.stringify({ names: document.querySelector('.nav-about').innerText.includes('Some-Very'), bars: document.querySelectorAll('.memory').length, out: all.filter((e) => e.getBoundingClientRect().right > edge).length }); })()"""))
            self.assertEqual(found, {"names": True, "bars": 2, "out": 0})
        if os.environ.get("SHOT"):
            self.tab.screenshot(Path(os.environ["SHOT"]))

    def test_four_pictures_have_one_toy_and_a_bar_for_all(self):
        room, go = self.centre.easel, threading.Semaphore(0)

        def paint(prompt, output, *_, stop=None, **__):
            room._from_model("model", {"state": "loading"})
            for step in (1, 2):
                go.acquire(timeout=10)
                room._from_model("model", {"state": "drawing", "step": step, "steps": 2})
            go.acquire(timeout=10)
            output.write_bytes(b"\x89PNG\r\n\x1a\n")
            return {"seconds": 1}
        room.models.make_image = paint
        self.js("document.querySelectorAll('.link')[1].click()")
        self.tab.pump(0.4)
        room.make("a fox in snow", next(iter(config.PICTURE_MODELS)), count=4)
        seen = []
        for _ in range(12):
            self.tab.pump(0.35)
            seen.append(json.loads(self.js("""(() => { const all = document.querySelector('.wait-all'); return JSON.stringify([+all.firstChild.style.getPropertyValue('--part'), all.innerText.split('\\n')[0], document.querySelector('.wait').dataset.run, all.hidden]); })()""")))
            go.release()
        room.thread.join(10)
        parts = [part for part, *_ in seen]
        self.assertEqual(parts, sorted(parts))                   # the bar never goes back
        self.assertGreater(parts[-1], 0.85)
        self.assertEqual(len({run for *_, run, _ in seen}), 1)   # a new run would be a new toy
        self.assertEqual(list(dict.fromkeys(words for _, words, *_ in seen)), [f"{n} of 4 done" for n in range(4)])
        self.assertFalse(any(hidden for *_, hidden in seen))


if __name__ == "__main__":
    unittest.main()
