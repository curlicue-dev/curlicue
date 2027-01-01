"""Finding picture and video models on Hugging Face: which kinds Curlicue can put together, one press for all their files, and the list that comes by itself."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import config
from harness import shop
from harness.commands import CommandError
from harness.shop import Shop
from tests.test_shop import PictureModels as Parts

# The Models section in a hidden browser, with a made-up Hugging Face
PAGE = r'''
import json, sys
from pathlib import Path
from main import Harness
from harness.pages import PageResult, _Browser, _Tab
box = Path(sys.argv[1])
harness = Harness(box / "h.db", port=0)
shop, asked, got = harness.centre.shop, [], []
row = lambda repo, works: {"repo": repo, "downloads": 5, "likes": 1, "gated": False, "created": "", "context": 0, "sees": False, "licence": "mit", "about": "Draws" if works else "", "works": works}
def search(words="", kind="chat", order="trendingScore"):
    asked.append([words, kind])
    return {"found": [row(f"maker/{kind}-one", True), row(f"maker/{kind}-two", False)]}
shop.search = search
size = lambda n, best: {"name": f"paint-Q{n}.gguf", "files": [f"paint-Q{n}.gguf"], "bytes": n * 10**9, "quant": f"Q{n}", "fits": "good", "id": f"fam|maker/pictures-one|paint-Q{n}.gguf", "about": "Draws well", "more": 2 * 10**9, **({"best": True} if best else {})}
shop.painter_files = lambda repo: {"repo": repo, "models": [size(4, False), size(8, True)], "why": "", "gated": False, "video": False, "free": 10**11}
shop.download_picture = got.append
harness.start()
class Site:
    origin = f"http://{harness.centre.address}"
result = PageResult()
browser = _Browser(Site.origin, (1200, 900))
tab = _Tab(browser, result, Site)
js = lambda code: tab.evaluate(code, 20)
def press(text, where="document"):
    assert js("(() => { const b = [...%s.querySelectorAll('button')].find((b) => b.textContent.trim().startsWith(%s) && !b.disabled); if (b) b.click(); return Boolean(b); })()" % (where, json.dumps(text))), text
    tab.pump(0.6)
said = {}
try:
    tab.open(harness.centre.launch_address())
    tab.pump(1.2)
    js("document.querySelector('#sheet .sheet-close, #sheet [aria-label=Close]')?.click()")
    tab.pump(0.5)
    press("Models", "document.querySelector('nav')")
    said["opened"] = [list(asked), js("document.querySelectorAll('.found-row').length")]
    press("For pictures")
    said["pictures"] = [asked[-1], js("document.querySelectorAll('.found-row.off').length")]
    if len(sys.argv) > 2:
        js("document.querySelector('.found').scrollIntoView({ block: 'end' })")
        tab.pump(0.6); tab.screenshot(Path(sys.argv[2] + "-list.png"))
    press("pictures-one")
    if len(sys.argv) > 2:
        tab.pump(0.6); tab.screenshot(Path(sys.argv[2] + "-size.png"))
    press("Download", "document.querySelector('#sheet')")
    said["got"] = got
    press("For videos")
    said["videos"] = asked[-1]
    press("To talk to")
    said["back"] = asked[-1]
    said["errors"] = [str(e) for e in result.errors]
finally:
    browser.close()
    harness.stop()
print("SAID" + json.dumps(said))
'''


class Kinds(unittest.TestCase):
    """The real list of kinds in profiles/starters.json."""
    def test_every_kind_can_be_linked(self):
        kinds = json.loads(shop.STARTERS.read_text("utf-8"))["families"]
        self.assertEqual(len({f["id"] for f in kinds}), len(kinds))
        for f in kinds:
            with self.subTest(f["id"]):
                config._build(config.PictureModel, "x", {"name": "x", "about": f["about"], "steps": f["steps"], "flags": f["flags"], "edit": f["edit"], "needs_free_mb": 1, "files": [], **{k: f[k] for k in ("makes", "fps", "frame_step", "begins") if k in f}})
                for p in f["parts"]:
                    self.assertTrue(p["flag"].startswith("--") and shop.REPO.fullmatch(p["repo"]) and Shop._safe(p["file"]) and p["bytes"] > 10**8, p)

    def test_the_first_kind_that_fits_decides(self):
        kinds = [{"id": "fast", "match": "paint.*fast", "no": "odd"}, {"id": "slow", "match": "paint"}]
        with tempfile.TemporaryDirectory() as place, mock.patch.object(shop, "STARTERS", Path(place) / "s.json"):
            shop.STARTERS.write_text(json.dumps({"families": kinds}))
            of = lambda *a: (Shop.family(*a) or {}).get("id")
            self.assertEqual((of("a/Paint-Fast-GGUF"), of("a/Paint-GGUF"), of("a/odd-paint-fast"), of("a/other"), of("a/other", ["base_model:quantized:b/Paint"])), ("fast", "slow", None, None, "slow"))


class Found(Parts):
    """One that was found by searching: one press fetches it with all its parts and links it."""
    def setUp(self):
        super().setUp()
        parts = self.list["pictures"][0]["parts"][1:]
        self.list["families"] = [{"id": "film", "match": "film", "about": "Short videos", "steps": 5, "flags": [], "edit": "", "makes": "video", "fps": 16, "frame_step": 4, "begins": "words", "parts": parts},
                                 {"id": "paint", "match": "paint", "no": "broken", "about": "Draws", "steps": 8, "flags": ["--cfg-scale", "1.0"], "edit": "start", "parts": parts}]
        self.list["paints"] = "wan|flux"
        (self.home / "starters.json").write_text(json.dumps(self.list))

    def test_only_files_that_draw_are_offered(self):
        tree = [{"type": "file", "path": p, "size": n} for p, n in (("paint-Q4_K_M.gguf", 4 * 10**9), ("paint-Q8_0.gguf", 6 * 10**9), ("paint-F16.gguf", 7 * 10**9), ("paint-broken-Q4_K_M.gguf", 4 * 10**9), ("film-Q4_K_M.gguf", 5 * 10**9),
                                                                    ("mmproj-paint.gguf", 10**9), ("paint_vae.gguf", 10**9), ("read.me", 9), ("../paint.gguf", 10**9))]
        with mock.patch.object(Shop, "_ask", side_effect=lambda path, **_: tree if path.endswith("/tree/main") else {"tags": [], "gated": False}):
            told = self.shop.painter_files("x/Paint-GGUF")
            self.assertEqual([m["name"] for m in told["models"]], ["paint-Q4_K_M.gguf", "film-Q4_K_M.gguf", "paint-Q8_0.gguf", "paint-F16.gguf"])
            self.assertEqual([m["name"] for m in told["models"] if m.get("best")], ["paint-Q8_0.gguf"])
            self.assertEqual({m["id"].split("|")[0] for m in told["models"]}, {"paint", "film"})
            tree[:] = [{"type": "file", "path": "other-Q4_K_M.gguf", "size": 10**9}]
            self.assertIn("does not know", self.shop.painter_files("x/Other-GGUF")["why"])

    def test_one_press_for_a_found_one(self):
        which = "film|a/Paint-GGUF|paint-small.gguf"
        self.assertEqual(self.fetch(which)["state"], "done")
        made = config.PICTURE_MODELS["paint-small"]
        self.assertEqual((made.makes, made.fps, made.begins, [flag for flag, _ in made.files]), ("video", 16, "words", ["--diffusion-model", "--vae", "--llm"]))
        self.assertTrue(made.ready())
        self.assertEqual(config.PICTURES, "")                    # a model for videos is not the one that draws pictures
        with self.assertRaisesRegex(CommandError, "already"):
            self.shop.download_picture(which)

    def test_one_that_was_looked_for_among_those_to_talk_to(self):
        """A pasted name opens the right sheet, whatever kind was being searched for."""
        for about, draws in (({"pipeline_tag": "text-to-video"}, True), ({"pipeline_tag": None, "tags": ["base_model:b/Film"]}, True), ({"gguf": {"architecture": "wan"}}, True),
                             ({"pipeline_tag": "text-generation", "tags": ["base_model:b/Film"]}, False), ({"gguf": {"architecture": "llama"}}, False), ({}, False)):
            with self.subTest(about), mock.patch.object(Shop, "_ask", side_effect=lambda path, **_: [] if path.endswith("/tree/main") else about):
                self.assertEqual(bool(self.shop.files("x/Some-GGUF").get("draws")), draws)

    def test_one_that_came_alone_is_finished(self):
        """It was fetched like a model to talk to: here, but without its other files and not linked."""
        folder = config.MODELS_DIR / "film-gguf"
        folder.mkdir(parents=True)
        (folder / "some-Q4.gguf").write_bytes(b"d" * 1000)
        (config.MODELS_DIR / "odd").mkdir()
        (config.MODELS_DIR / "odd" / "strange.gguf").write_bytes(b"d" * 10)
        kinds = {"some-Q4.gguf": "wan", "strange.gguf": "flux"}
        with mock.patch.object(shop, "_facts", lambda path, *_: {"kind": kinds.get(Path(path).name, "llama")}):
            half, odd = sorted(self.shop.halves(), key=lambda r: not r["id"])
            self.assertEqual((half["id"], half["video"], half["more"] > 0), ("film||film-gguf/some-Q4.gguf", True, True))
            self.assertEqual((odd["name"], odd["id"]), ("strange.gguf", ""))
            load = self.fetch(half["id"])
            self.assertEqual((load["state"], load.get("problem")), ("done", None))
            self.assertNotIn("some-Q4.gguf", self.asked)         # it is not fetched a second time
            made = config.PICTURE_MODELS["some-q4"]
            self.assertEqual((made.makes, made.ready(), made.files[0][1]), ("video", True, folder / "some-Q4.gguf"))
            self.assertEqual([r["name"] for r in self.shop.halves()], ["strange.gguf"])
        for which in ("film||../x.gguf", "film||film-gguf/none.gguf", "nobody||film-gguf/some-Q4.gguf"):
            with self.subTest(which), self.assertRaises(CommandError):
                self.shop.download_picture(which)

    def test_makers_who_do_not_say_what_it_is_for(self):
        rows = lambda path, **q: [] if "pipeline_tag" in q else [{"id": "a/film-one", "tags": []}, {"id": "a/paint-one", "tags": []}, {"id": "a/unknown", "tags": []}, {"id": "a/film-talk", "pipeline_tag": "text-generation"}]
        with mock.patch.object(Shop, "_ask", side_effect=rows):
            self.assertEqual([r["repo"] for r in self.shop.search("one", "videos")["found"]], ["a/film-one"])

    def test_made_up_names_are_refused(self):
        for which in ("nobody|a/b|x.gguf", "film|a/b|../x.gguf", "film|nowhere|x.gguf", "film|a/b|x.exe"):
            with self.subTest(which), self.assertRaises(CommandError):
                self.shop.download_picture(which)

    def test_what_nobody_asked_for_stays_out(self):
        rows = [{"id": "a/paint-one", "tags": [], "trendingScore": 1}, {"id": "a/unknown", "tags": [], "trendingScore": 9}, {"id": "a/paint-nsfw", "tags": []}, {"id": "a/paint-x", "tags": ["not-for-all-audiences"]}, {"id": "a/paint-text-encoder", "tags": []}]
        with mock.patch.object(Shop, "_ask", return_value=rows):
            self.assertEqual([(r["repo"], r["works"]) for r in self.shop.search("", "pictures")["found"]], [("a/paint-one", True), ("a/unknown", False)])
            self.assertFalse(any(r["works"] for r in self.shop.search("", "videos")["found"]))


class Page(unittest.TestCase):
    def test_the_list_comes_by_itself(self):
        if not config.EDGE.exists():
            self.skipTest("needs Edge")
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as place:
            (Path(place) / "machine.toml").write_text(f"[folders]\nhome = '{place}'\n", "utf-8")
            (Path(place) / "data").mkdir()
            env = {**os.environ, "PYTHONPATH": str(config.PROJECT_DIR), "PYTHONIOENCODING": "utf-8", "CURLICUE_DATA": str(Path(place) / "data"), "CURLICUE_MACHINE": str(Path(place) / "machine.toml"), "CURLICUE_NO_WINDOW": "1"}
            env.pop("CURLICUE_MODELS", None)
            ran = subprocess.run([sys.executable, "-c", PAGE, place, *filter(None, [os.environ.get("SHOTS")])], cwd=config.PROJECT_DIR, env=env, capture_output=True, text=True, encoding="utf-8", timeout=90)
        line = next((x for x in ran.stdout.splitlines() if x.startswith("SAID")), None)
        self.assertTrue(line, ran.stdout + ran.stderr)
        said = json.loads(line[4:])
        self.assertEqual(said["opened"], [[["", "chat"]], 2])
        self.assertEqual(said["pictures"], [["", "pictures"], 1])
        self.assertEqual(said["got"], ["fam|maker/pictures-one|paint-Q8.gguf"])
        self.assertEqual((said["videos"], said["back"], said["errors"]), (["", "videos"], ["", "chat"], []))


del Parts                                                        # or its own tests would run here again

if __name__ == "__main__":
    unittest.main()
