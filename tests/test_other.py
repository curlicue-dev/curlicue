"""The Other section: music and 3D models. A small Python script stands in for the programs, so nothing is fetched and no model runs."""
import base64
import hashlib
import io
import json
import os
import struct
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
import main
from harness import makers, models, monitor, other
from harness.files import CommandError
from harness.pages import PageResult, _Browser, _Tab

PNG = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 40).decode()
FAKE = """import sys, time, pathlib
args = sys.argv[1:]; out = args[args.index('--out') + 1]; words = args[args.index('--words') + 1]
print('step 1 begins', flush=True); time.sleep(0.05)
if 'fail' in words: print('error: something broke', flush=True); sys.exit(3)
if 'lost' in words and 'GGML_VK_MAX_NODES_PER_SUBMIT' not in __import__('os').environ: print('error: vk::DeviceLostError', flush=True); sys.exit(3)
while 'forever' in words: time.sleep(0.05)
print('step 2 begins', flush=True); print('step 1 begins', flush=True)
pathlib.Path(out).write_bytes(pathlib.Path(%r).read_bytes() if out.endswith('.glb') else b'RIFF' + '|'.join(args).encode())
"""


def cube():
    """A small .glb: two triangles and a picture of one colour."""
    place = struct.pack("<12f", -1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0)
    spots = struct.pack("<8f", 0, 0, 1, 0, 1, 1, 0, 1)
    index = struct.pack("<6H", 0, 1, 2, 0, 2, 3)
    import zlib
    piece = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    paint = b"\x89PNG\r\n\x1a\n" + piece(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)) + piece(b"IDAT", zlib.compress(b"\0\xe0\x20\x20")) + piece(b"IEND", b"")
    views, data = [], b""
    for part in (place, spots, index, paint):
        views.append({"buffer": 0, "byteOffset": len(data), "byteLength": len(part)})
        data += part + b"\0" * (-len(part) % 4)
    text = json.dumps({"asset": {"version": "2.0"}, "buffers": [{"byteLength": len(data)}], "bufferViews": views, "images": [{"bufferView": 3, "mimeType": "image/png"}], "textures": [{"source": 0}],
                       "accessors": [{"bufferView": 0, "componentType": 5126, "count": 4, "type": "VEC3"}, {"bufferView": 1, "componentType": 5126, "count": 4, "type": "VEC2"}, {"bufferView": 2, "componentType": 5123, "count": 6, "type": "SCALAR"}],
                       "materials": [{"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}}], "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "TEXCOORD_0": 1}, "indices": 2, "material": 0}]}]}).encode()
    text += b" " * (-len(text) % 4)
    return struct.pack("<4sII", b"glTF", 2, 20 + len(text) + 8 + len(data)) + struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(data), b"BIN\0") + data


class Home(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        self.home = Path(box.name)
        (self.home / "cube.glb").write_bytes(cube())
        (self.home / "fake.py").write_text(FAKE % str(self.home / "cube.glb"), "utf-8")
        (self.home / "logs").mkdir()
        stages = [["step 1", "Composing", 0.2], ["step 2", "Playing it", 0.7]]
        engine = {"folder": "fake", "program": "fake.exe", "name": "fake.zip", "size": 1, "sha256": "", "address": "https://github.com/x"}
        file = {"name": "one.bin", "size": 5, "sha256": hashlib.sha256(b"model").hexdigest(), "address": "https://huggingface.co/x"}
        command = [str(self.home / "fake.py"), "--out", "{out}", "--words", "{words}", "--seed", "{seed}", "--seconds", "{seconds}", "--start", "{start}"]
        row = lambda key, noun, ending, **more: makers.Maker(key, noun, self.home / f"made-{key}", ending, dict(engine), [dict(file)], command, 10, 6000, 60, stages=stages, **more)
        self.makers = {"music": row("music", "music", ".wav", lengths=(30, 60)), "solid": row("solid", "3D model", ".glb", levels=("quick", "fine"))}
        for change in (mock.patch.object(config, "APPS_DIR", self.home / "apps"), mock.patch.object(config, "MODELS_DIR", self.home / "models"), mock.patch.object(config, "DATA_DIR", self.home), mock.patch.object(config, "LOGS_DIR", self.home / "logs"),
                       mock.patch.dict(makers.MAKERS, self.makers, clear=True), mock.patch.object(monitor, "model_programs", lambda ours=(): []), mock.patch.object(monitor, "free_mb", lambda: 9000), mock.patch.object(models.time, "sleep", lambda s, real=time.sleep: real(min(s, 0.05)))):
            change.start()
            self.addCleanup(change.stop)

    def here(self):
        """As if everything was fetched: Python plays the program."""
        for m in self.makers.values():
            m.folder.mkdir(parents=True, exist_ok=True)
            (m.folder / "one.bin").write_bytes(b"model")
            m.engine["program"] = sys.executable                 # an absolute path wins over the folder


def until(ready, seconds=20):
    end = time.monotonic() + seconds
    while not ready() and time.monotonic() < end:
        time.sleep(0.02)
    return ready()


class Making(Home):
    def setUp(self):
        super().setUp()
        self.here()
        self.said = []
        self.room = other.OtherRoom(self.said.append)
        self.addCleanup(self.room.close)

    def done(self):
        self.assertTrue(until(lambda: not self.room.working and not self.room.queue))
        return self.room.view()

    def test_a_song_with_words(self):
        self.room.make("music", "calm  piano", "[verse]\nHello \"you\" & me", 50, seed=7)
        view = self.done()
        self.assertEqual((view["problem"], len(view["things"])), ("", 1))
        song = view["things"][0]
        self.assertEqual((song["prompt"], song["lyrics"], song["seconds_long"], song["seed"], song["kind"]), ("calm piano", "[verse]\nHello \"you\" & me", 60, 7, "music"))
        heard = self.room.data(song["name"]).decode()
        self.assertIn("--words|calm piano|--seed|7|--seconds|60", heard)
        self.assertTrue(heard.endswith("--lyrics|[verse]\nHello \"you\" & me"), heard)      # one argument, as it was typed
        told = [(m["status"], m["meter"]["part"]) for m in self.said if "meter" in m]
        self.assertEqual(told, [("Loading the model", 0), ("Composing", 0.2), ("Playing it", 0.7)])      # never back to an earlier step
        self.room.make("music", "drums only")
        self.assertIn("--lyrics|[Instrumental]", self.room.data(self.done()["things"][0]["name"]).decode())

    def test_a_3d_model_keeps_its_picture(self):
        self.room.make("solid", picture=PNG, level="fine")
        thing = self.done()["things"][0]
        self.assertEqual((thing["kind"], thing["level"], thing["picture"]), ("solid", "fine", True))
        self.assertEqual(self.room.data(thing["name"]), cube())
        self.assertTrue(self.room.picture(thing["name"]).startswith(b"\x89PNG"))

    def test_what_cannot_be_made_says_why(self):
        for wish, words in ((("music", "x"), "what the music is like"), (("solid",), "Choose a picture"), (("solid", "", "", 0, "data:image/png;base64,AAAA"), "cannot be used"), (("dance", "hello"), "Pick what"), (("music", "a" * 1001), "at most 1,000"), (("music", "piano", "a" * 4001), "at most 4,000")):
            with self.assertRaises(CommandError) as said:
                self.room.make(*wish)
            self.assertIn(words, str(said.exception))
        self.room.make("music", "please fail")
        view = self.done()
        self.assertIn("could not be made", view["problem"])
        self.assertIn("something broke", view["trouble"]["detail"])
        self.assertEqual((view["things"], list(self.makers["music"].made.iterdir())), ([], []))      # nothing half is left
        (self.makers["music"].folder / "one.bin").unlink()
        with self.assertRaises(CommandError):
            self.room.make("music", "calm piano")

    def test_half_a_file_is_never_shown_as_a_whole_one(self):
        """The drive is full just when the finished thing is put in its place."""
        def half(file, place):
            Path(place).write_bytes(Path(file).read_bytes()[:10])
            raise OSError(28, "No space left on device")
        for kind, more in (("music", {"prompt": "calm piano"}), ("solid", {"picture": PNG})):
            with self.subTest(kind), mock.patch.object(other.shutil, "move", half):
                self.room.make(kind, **more)
                view = self.done()
                self.assertEqual((view["things"], list(self.makers[kind].made.iterdir())), ([], []))
                self.assertIn("drive is full", view["problem"])

    def test_the_processor_helps_out_when_the_chip_has_too_little_memory(self):
        music = self.makers["music"]
        music.chip, music.slow, music.needs_mb = ["--on", "chip"], {"command": ["--on", "processor", "--threads", "{threads}"], "needs_mb": 50}, 8000
        self.room.make("music", "calm piano")                    # 9000 MB are free
        self.assertIn("--on|chip", self.room.data(self.done()["things"][0]["name"]).decode())
        music.needs_mb = 9500
        self.room.make("music", "calm piano")
        self.assertRegex(self.room.data(self.done()["things"][0]["name"]).decode(), r"--on\|processor\|--threads\|\d+")
        self.assertEqual([music.on_processor(card, 20_000) for card in (0, 4096, 8192)], [False, True, False])
        self.assertIn("takes minutes", music.fits(4096))
        self.assertEqual(music.fits(8192), "")
        music.room_mb = 7000
        self.assertFalse(music.crowded(100), "a chip without memory of its own")
        with mock.patch.object(makers.monitor, "own_card", lambda: 8192):
            self.assertEqual([music.crowded(free) for free in (6000, 7500)], [True, False])

    def test_a_lost_graphics_card_gets_small_portions(self):
        self.room.make("music", "lost and found")
        self.assertEqual(len(self.done()["things"]), 1)
        self.assertIn("music", models._gentle())

    def test_the_next_one_waits_and_can_be_taken_out(self):
        self.room.make("music", "forever one")
        with self.assertRaises(CommandError):
            self.room.make("music", "two")
        key = self.room.make("music", "number two", wait=True)["queued"]
        third = self.room.make("solid", picture=PNG, wait=True)["queued"]
        self.assertEqual([q["key"] for q in self.room.view()["queued"]], [key, third])
        at, gone = self.room.unqueue(key)
        self.assertEqual((at, gone["prompt"]), (0, "number two"))
        self.room.halt()
        view = self.done()
        self.assertEqual(([t["kind"] for t in view["things"]], view["problem"]), (["solid"], ""))

    def test_deleted_for_thirty_days(self):
        self.room.make("solid", picture=PNG)
        name = self.done()["things"][0]["name"]
        for bad in ("../cube.glb", "deleted/" + name, "C:\\Windows\\win.ini", "", "x.txt"):
            with self.assertRaises(CommandError):
                self.room.data(bad)
            with self.assertRaises(CommandError):
                self.room.restore([bad])
        self.room.delete([name])
        self.assertEqual(self.room.things(), [])
        self.room.restore([name])
        self.assertEqual([(t["name"], t["picture"]) for t in self.room.things()], [(name, True)])
        self.room.delete([name])
        old = self.makers["solid"].made / "deleted" / name
        os.utime(old, (1, 1))
        self.room.tidy()
        self.assertFalse(old.exists())


class Fetching(Home):
    def setUp(self):
        super().setUp()
        box = io.BytesIO()
        with zipfile.ZipFile(box, "w") as z:
            z.writestr("fake.exe", b"program")
            z.writestr("part.dll", b"x")
        self.packed, self.asked, self.code = box.getvalue(), [], b"how to use this" * 30
        for m in self.makers.values():
            m.engine.update(size=len(self.packed), sha256=hashlib.sha256(self.packed).hexdigest())
        for change in (mock.patch.object(other.OtherStore, "_open", lambda _, address, start=0: self.answer(address, start)), mock.patch.object(other.subprocess, "run", lambda *_, **__: mock.Mock(stdout=self.code, stderr=b"", returncode=1))):
            change.start()
            self.addCleanup(change.stop)
        self.store = other.OtherStore(lambda message: None)

    def answer(self, address, start):
        self.asked.append(address)
        reply = io.BytesIO((self.packed if "github" in address else b"model")[start:])
        reply.status = 206 if start else 200
        return reply

    def get(self, kind):
        self.store.install(kind)
        self.assertTrue(until(lambda: not self.store.doing))
        return self.store.problem

    def test_each_kind_by_itself(self):
        self.assertEqual(self.get("music"), "")
        self.assertEqual((self.store.ready("music"), self.store.ready("solid"), self.store.ready()), (True, False, False))
        self.assertEqual([p.name for p in (self.home / "apps").iterdir()], ["fake"])
        self.assertEqual(self.makers["solid"].size(), 5)         # here both have the same program
        self.assertEqual(self.get("solid"), "")
        self.assertEqual(len(self.asked), 3)
        for kind in ("music", "dance", ""):
            with self.assertRaises(CommandError):
                self.store.install(kind)

    def test_no_half_things(self):
        self.code = b""
        self.assertIn("does not start", self.get("music"))
        self.assertFalse((self.home / "apps" / "fake").exists())
        self.code = b"how to use this" * 30
        with mock.patch.object(other.shutil, "disk_usage", lambda _: mock.Mock(free=10**6)):
            self.assertIn("too little room", self.get("music"))
        self.assertEqual(self.get("music"), "")


class TheSameSecond(Home):
    def test_the_newer_one_comes_first(self):
        for first, second in (("music", "solid"), ("solid", "music")):
            for when, kind in enumerate((first, second)):
                maker = makers.MAKERS[kind]
                maker.made.mkdir(parents=True, exist_ok=True)
                file = maker.made / f"2027-01-02 09.12.35{maker.ending}"
                file.write_bytes(b"x")
                os.utime(file, ns=(0, 10**18 + when * 10**6))
            self.assertEqual([t["kind"] for t in other.OtherRoom.things()], [second, first])


class TheList(unittest.TestCase):
    def test_what_stands_in_the_profile(self):
        rows = json.loads((config.PROJECT_DIR / "profiles" / "starters.json").read_text("utf-8"))["makers"]
        self.assertEqual([r["key"] for r in rows], ["music", "solid"])
        for r in rows:
            for f in (r["engine"], *r["files"]):
                self.assertRegex(f["sha256"], r"^[0-9a-f]{64}$")
                self.assertRegex(f["address"], r"^https://(github\.com|huggingface\.co)/")
                self.assertGreater(f["size"], 10**6)
            parts = [s[2] for s in r["stages"]]
            self.assertEqual(parts, sorted(parts))
            self.assertTrue(r["licence"])

    def test_the_bar_moves_with_every_counted_step(self):
        solid, far, seen = makers.MAKERS["solid"], 0.0, []
        for line in ("[1/6] preprocess a.png", "[3/6] sparse", "[flow] [....]  0/12  starting", "[flow] [##..]  6/12   9.0s", "[4/7] shape", "[flow] [....]  0/12", "[flow] [####]  12/12", "nothing of that"):
            if found := solid.stage(line, far):
                self.assertGreaterEqual(found[1], far)
                far = found[1]
                seen.append(found[0])
        self.assertEqual(seen, ["Looking at the picture", *["Finding the shape"] * 3, *["Working out the details"] * 3])
        self.assertLess(far, solid.stages[3][2])


class InTheWindow(Home):
    def setUp(self):
        super().setUp()
        for change in (mock.patch.object(config, "TALKS_DIR", self.home / "talks"), mock.patch.object(config, "PICTURES_DIR", self.home / "pictures")):
            change.start()
            self.addCleanup(change.stop)
        harness = main.Harness(self.home / "w.db", port=0)
        self.addCleanup(harness.stop)
        self.centre = harness.centre
        harness.start()
        harness.store.set_settings({"toured": True})
        site = type("Site", (), {"origin": f"http://{self.centre.address}"})
        browser = _Browser(site.origin, (1300, 1000))
        self.addCleanup(browser.close)
        self.tab = _Tab(browser, PageResult(), site)
        self.tab.open(self.centre.launch_address())
        self.tab.pump(1)

    def js(self, code, seconds=20):
        return self.tab.evaluate(code, seconds)

    def until(self, code, seconds=30):
        end = time.monotonic() + seconds
        while not (said := self.js(code)) and time.monotonic() < end:
            self.tab.pump(0.1)
        return said

    def test_from_the_first_look_to_a_song_and_a_3d_model(self):
        self.js("[...document.querySelectorAll('button.link')].find((b) => b.textContent === 'Other').click()")
        self.assertTrue(self.until("document.querySelector('.other-get button.main')?.textContent.startsWith('Get it')"))
        self.here()
        self.js("import('/js/state.js').then((s) => s.tell('other', { changed: true }))")
        self.assertTrue(self.until("Boolean(document.querySelector('.other-room textarea'))"))
        self.js("const t = document.querySelector('.other-room textarea'); t.value = 'Calm piano'; t.dispatchEvent(new Event('input')); document.querySelector('.other-room .make-row .main').click()")
        self.assertTrue(self.until("document.querySelector('.other-front audio')?.src.includes('.wav')"))
        self.assertEqual(self.js("document.querySelector('.other-front a[download]').download"), "Calm piano.wav")
        self.js("[...document.querySelectorAll('.modes button')].find((b) => b.textContent === '3D model').click()")
        self.js("import('/js/other.js').then((o) => { const c = document.createElement('canvas'); c.width = 2000; c.height = 500; c.getContext('2d').fillRect(0, 0, 9, 9); o.shape(c.toDataURL()); })")
        self.assertEqual(self.until("((i) => i?.naturalWidth ? [i.naturalWidth, i.naturalHeight] : null)(document.querySelector('.other-room .start-canvas img'))"), [1024, 256])
        self.assertTrue(self.until("document.querySelector('.other-room .make-row .main')?.disabled === false"))
        self.js("document.querySelector('.other-room .make-row .main').click()")
        self.assertTrue(self.until("document.querySelector('.solid-note')?.hidden", 60), f"{self.centre.other.status}: " + str(self.js("document.querySelector('.other-room')?.innerText.slice(0, 600)")))
        red = "(() => { const c = document.querySelector('.solid-view'), s = document.createElement('canvas'); s.width = s.height = 40; const p = s.getContext('2d'); p.drawImage(c, 0, 0, 40, 40); const d = p.getImageData(0, 0, 40, 40).data; let n = 0; for (let k = 0; k < d.length; k += 4) if (d[k] > 90 && d[k] > d[k + 1] * 1.6) n++; return n; })()"
        self.assertGreater(self.until(f"{red} || 0"), 60)        # it is drawn, in its own colour
        self.js("[...document.querySelectorAll('.other-front button')].find((b) => b.textContent === 'Delete').click()")
        self.assertTrue(self.until("!document.querySelector('.solid-view') && !document.querySelector('.other-one')"))
        self.assertEqual(len(self.centre.other.things()), 1)     # the song is still there


if __name__ == "__main__":
    unittest.main()
