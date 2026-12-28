"""The window while several pictures are made: one toy for all of them and a bar for the whole, and memory bars that hold long names. In a hidden browser, with made-up pictures."""
import base64
import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
import main
from harness import claw_test, monitor
from harness.files import CommandError
from harness.pages import PageResult, _Browser, _Tab

NAME = "Some-Very-Long-Model-Name-27B-Instruct-Extra-UD-Q4_K_XL-v2-final"

PICTURE = base64.b64decode(claw_test.picture().split(",")[1])
# The board of the Image section by itself, and a plain picture in one colour
STARTER = """(async () => { const { starter } = await import('/js/alter.js'); const s = starter({ changed: () => s.show(true, 1, true), shaped: () => {} }), node = s.node;
  node.style.cssText = 'position:fixed;inset:0;z-index:99;width:600px'; document.body.append(node); s.show(true, 1, true);
  const plate = (colour) => { const c = document.createElement('canvas'); c.width = c.height = 300; const pen = c.getContext('2d'); pen.fillStyle = colour; pen.fillRect(0, 0, 300, 300); return c.toDataURL(); };
  return await """


@unittest.skipUnless(config.EDGE.exists(), "needs Edge")
class Waiting(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        reading = {**monitor.reading(), "gpu_own": True, "gpu_used": 14000, "gpu_total": 16000, "ram_total": 32000, "ram_free": 9000}
        users = {"gpu": [["The model", 13000], ["Other", 300]], "ram": [["The model", 6000], ["Another program with quite a long name as well", 5000], ["Other", 900]]}
        for change in (mock.patch.object(config, "PICTURES_DIR", Path(box.name)), mock.patch.object(config, "TALKS_DIR", Path(box.name) / "talks"), mock.patch.object(config.PictureModel, "ready", lambda _: True), mock.patch.object(monitor, "reading", lambda: reading)):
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

    # ------------------------------------------------------------ gradual changes
    def test_the_toy_shrinks_and_the_picture_grows(self):
        room, go = self.centre.easel, threading.Event()

        def paint(prompt, output, *_, stop=None, **__):
            go.wait(10)
            output.write_bytes(PICTURE)
            return {"seconds": 1}
        room.models.make_image = paint
        self.js("document.querySelectorAll('.link')[1].click()")
        self.tab.pump(0.4)
        room.make("a fox in snow", next(iter(config.PICTURE_MODELS)))
        self.tab.pump(0.8)
        full = self.js("document.querySelector('.easel-now .wait').offsetHeight")
        self.assertGreater(full, 200)
        self.js("window.sizes = []; (function look() { const h = (s) => Math.round(document.querySelector(s)?.getBoundingClientRect().height ?? -1); sizes.push([h('.easel-now .wait'), h('.easel-shown')]); requestAnimationFrame(look); })()")
        go.set()
        room.thread.join(10)
        self.tab.pump(1.6)
        sizes = json.loads(self.js("JSON.stringify(sizes)"))
        self.assertTrue(any(20 < toy < full - 20 for toy, _ in sizes), "the toy got smaller bit by bit")
        final = sizes[-1][1]
        self.assertEqual(sizes[-1][0], -1)
        self.assertGreater(final, 200)
        self.assertTrue(any(20 < shown < final - 20 for _, shown in sizes), "the picture grew bit by bit")
        # and again: the toy is used a second time, whole
        go.clear()
        room.make("a fox in snow", next(iter(config.PICTURE_MODELS)))
        self.tab.pump(1)
        self.assertEqual(self.js("document.querySelector('.easel-now .wait').offsetHeight"), full)
        go.set()

    def test_a_deleted_chat_shrinks_away_where_it_was(self):
        for n in range(4):
            self.centre.talk._save({"id": f"{n:016x}", "title": f"Chat {n}", "created": n + 1, "updated": 2e9 - n, "entries": [{"who": "you", "text": "x"}]})
        self.centre.store.broadcast({"type": "talk", "changed": True})
        self.tab.pump(0.6)
        titles = "JSON.stringify([...document.querySelectorAll('.talk')].map((e) => [e.innerText.trim(), Math.round(e.getBoundingClientRect().height)]))"
        before = json.loads(self.js(titles))
        self.assertEqual([t for t, _ in before], [f"Chat {n}" for n in range(4)])
        self.js("window.sizes = []; (function look() { sizes.push([...document.querySelectorAll('.talk')].map((e) => [e.innerText.trim(), Math.round(e.getBoundingClientRect().height)])); requestAnimationFrame(look); })(); document.querySelector('[aria-label=\"Delete Chat 1\"]').click()")
        self.tab.pump(1.2)
        sizes = json.loads(self.js("JSON.stringify(sizes)"))
        self.assertEqual([t for t, _ in sizes[-1]], ["Chat 0", "Chat 2", "Chat 3"])
        between = [row for row in sizes if len(row) == 4 and 2 < row[1][1] < before[1][1] - 2]
        self.assertTrue(between)
        self.assertTrue(all([t for t, _ in row] == [f"Chat {n}" for n in range(4)] for row in between))

    def test_the_models_section_says_that_it_is_checking(self):
        go, view = threading.Event(), self.centre.shop.view
        broken = [True]

        def slow(results):
            go.wait(10)
            if broken:
                broken.clear()
                raise CommandError("The folder is gone.")
            with mock.patch.dict(config.PICTURE_MODELS, clear=True):
                return view(results)
        self.centre.shop.view = slow
        look = "JSON.stringify([Boolean(document.querySelector('.shop-part .checking')?.offsetWidth), document.querySelectorAll('.card-soon').length])"
        self.js("document.querySelectorAll('.link')[4].click()")
        self.tab.pump(0.5)
        self.assertEqual(json.loads(self.js(look)), [True, 2])
        go.set()
        self.tab.pump(0.6)
        self.assertEqual(json.loads(self.js(look)), [False, 0])  # it did not work: that is said, with a way to try again
        self.assertIn("The folder is gone.", self.js("document.querySelector('.shop-inner').innerText"))
        go.clear()
        self.js("[...document.querySelectorAll('.shop-part button')].find((b) => b.textContent === 'Try again').click()")
        self.tab.pump(0.3)
        self.assertEqual(json.loads(self.js(look)), [True, 2])
        go.set()
        until = time.monotonic() + 15                            # reading the files of real models takes a moment the first time
        while json.loads(self.js(look)) != [False, 0] and time.monotonic() < until:
            self.tab.pump(0.2)
        self.assertEqual(json.loads(self.js(look)), [False, 0])

    def test_the_other_agent_pages_scroll(self):
        self.js("document.querySelectorAll('.link')[2].click()")
        for name in ("Tasks", "OpenClaw"):
            with self.subTest(name):
                self.js(f"[...document.querySelectorAll('.sides button')].find((b) => b.textContent === '{name}').click()")
                self.tab.pump(0.6)
                self.assertGreater(self.js("(() => { const page = document.querySelector('.claw'), more = document.createElement('div'); more.style.height = '3000px'; page.append(more); page.scrollTop = 9999; return page.scrollTop; })()"), 1500)

    # ------------------------------------------------------------ a picture to change
    def test_another_picture_of_the_same_shape_takes_its_place(self):
        found = json.loads(self.js(STARTER + """(async () => { const one = plate('#c00'), two = plate('#00c'), look = () => [...node.querySelector('canvas').getContext('2d').getImageData(20, 20, 1, 1).data];
            await s.use(one); const first = look(); await s.use(two); return JSON.stringify([first, look()]); })(); })()"""))
        self.assertEqual(found, [[204, 0, 0, 255], [0, 0, 204, 255]])

    def test_what_the_model_sees_of_it(self):
        found = json.loads(self.js(STARTER + """(async () => { await s.use(plate('#0a0')); const board = node.querySelector('.mask'), r = board.getBoundingClientRect(), at = (kind, x, y) => board.dispatchEvent(new PointerEvent(kind, { clientX: r.x + r.width * x, clientY: r.y + r.height * y, pointerId: 1, bubbles: true }));
            board.setPointerCapture = () => {}; const nothing = Object.keys(s.seen([512, 512])); at('pointerdown', .5, .5); at('pointermove', .55, .5); at('pointerup', .55, .5);
            const seen = s.seen([512, 512]), image = new Image(); image.src = seen.marked; await image.decode(); const c = document.createElement('canvas'); c.width = c.height = 512; const pen = c.getContext('2d'); pen.drawImage(image, 0, 0);
            const row = [...Array(512).keys()].map((x) => [...pen.getImageData(x, 256, 1, 1).data].slice(0, 3)); return JSON.stringify([nothing, row[256], row[10], row.some(([r, g]) => r > 200 && g < 60)]); })(); })()"""))
        self.assertEqual(found[:2], [["photo"], [0, 170, 0]])    # what may change keeps its colour
        self.assertTrue(80 < found[2][0] < 160 and found[2][1] > found[2][0] + 50, found[2])      # the rest is paler, and still green
        self.assertTrue(found[3])                                # with a red line between


if __name__ == "__main__":
    unittest.main()
